"""xAI Grok 영상 생성 + 이미지 캐릭터 분석"""
import base64
import os
import re
import time
import requests
from pathlib import Path

OUTPUT_DIR = Path("output/video")

# 캐릭터 설명 캐시 (세션 내 재사용)
_char_description_cache: dict[str, str] = {}


def analyze_character_image(img_path: Path) -> str:
    """
    Grok 비전 API로 레퍼런스 이미지의 캐릭터를 상세 분석.
    결과를 캐시해서 매 장면마다 API 재호출 방지.
    """
    cache_key = str(img_path)
    if cache_key in _char_description_cache:
        return _char_description_cache[cache_key]

    api_key = os.environ["GROK_API_KEY"]
    img_bytes = img_path.read_bytes()
    b64 = base64.b64encode(img_bytes).decode()
    suffix = img_path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if suffix in ("jpg", "jpeg") else f"image/{suffix}"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "grok-4-0709",
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"},
                    },
                    {
                        "type": "text",
                        "text": (
                            "Describe this character/subject in precise visual detail for use as a video generation prompt. "
                            "Include: exact appearance, colors, shape, texture, distinctive features, style (realistic/cartoon/skeleton/etc). "
                            "Be specific and concrete. Output ONE sentence, max 60 words, starting with 'A character that is'."
                        ),
                    },
                ],
            }
        ],
        "max_tokens": 120,
    }

    r = requests.post(
        "https://api.x.ai/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=120,
    )
    if not r.ok:
        print(f"  [vision] 이미지 분석 실패 ({r.status_code}): {r.text[:200]}, 기본 프롬프트 사용")
        return ""

    description = r.json()["choices"][0]["message"]["content"].strip()
    print(f"  [vision] {description[:100]}")
    _char_description_cache[cache_key] = description
    return description


def _inject_character(prompt: str, char_desc: str) -> str:
    """비디오 프롬프트에 캐릭터 묘사를 앞에 삽입하고 기존 캐릭터 묘사 제거."""
    # 기존 generic 캐릭터 묘사 제거 (orange-haired boy 등)
    cleaned = re.sub(
        r'\b(?:an?\s+)?(?:[\w\-]+\s+){0,4}(?:boy|girl|man|woman|child|kid|person|figure|character)\b',
        '', prompt, flags=re.IGNORECASE
    )
    cleaned = re.sub(r',\s*,', ',', cleaned)
    cleaned = cleaned.strip().strip(',').strip()
    return f"{char_desc}, {cleaned}"


def generate_video(prompt: str, character_img_path: str, scene_idx: int, style_type: str,
                   duration_sec: float = 0) -> str:
    """
    xAI grok-imagine-video API 사용.
    character_img_path: 레퍼런스 이미지 경로 — 비전 API로 분석 후 프롬프트에 주입
    duration_sec: 오디오 길이 맞춤 (0=기본)
    Returns mp4_path
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    api_key = os.environ["GROK_API_KEY"]
    auth_headers = {"Authorization": f"Bearer {api_key}"}
    post_headers = {**auth_headers, "Content-Type": "application/json"}

    # 레퍼런스 이미지가 있으면 비전 분석 후 프롬프트에 캐릭터 묘사 주입
    final_prompt = prompt
    img_path = Path(character_img_path) if character_img_path else None
    if img_path and img_path.exists():
        char_desc = analyze_character_image(img_path)
        if char_desc:
            final_prompt = _inject_character(prompt, char_desc)
            print(f"  [prompt] {final_prompt[:100]}")

    payload = {
        "model": "grok-imagine-video",
        "prompt": final_prompt,
        "n": 1,
        "resolution": "720p",         # xAI API 허용값: 480p / 720p (ffmpeg에서 9:16 크롭)
    }

    if duration_sec > 0:
        payload["duration"] = max(1, min(15, round(duration_sec)))

    resp = requests.post(
        "https://api.x.ai/v1/videos/generations",
        headers=post_headers,
        json=payload,
        timeout=180,
    )
    if not resp.ok:
        raise RuntimeError(f"Grok 영상 요청 실패 {resp.status_code}: {resp.text[:400]}")

    request_id = resp.json()["request_id"]
    print(f"  scene_{scene_idx:02d} 생성 요청됨 (request_id: {request_id})")

    mp4_path = str(OUTPUT_DIR / f"scene_{scene_idx:02d}.mp4")
    _poll_and_download(request_id, mp4_path, auth_headers)

    # API가 비율을 무시하고 가로 영상을 줄 경우 ffmpeg으로 강제 변환
    _ensure_portrait(mp4_path)
    return mp4_path


def _poll_and_download(request_id: str, save_path: str, headers: dict, timeout_sec: int = 600):
    """생성 완료될 때까지 폴링 후 다운로드"""
    elapsed = 0
    interval = 10

    time.sleep(5)  # 생성 직후 즉시 폴링 방지

    while elapsed < timeout_sec:
        r = requests.get(
            f"https://api.x.ai/v1/videos/{request_id}",
            headers=headers,
            timeout=10,
        )
        if not r.ok:
            raise RuntimeError(f"폴링 오류 {r.status_code}: {r.text[:400]}")

        data = r.json()
        status = data.get("status", "")
        progress = data.get("progress", "")
        prog_str = f" {progress}%" if progress else ""
        print(f"  생성 중... ({elapsed}s){prog_str}")

        if status == "done":
            video_url = data["video"]["url"]
            dl = requests.get(video_url, timeout=120)
            if not dl.ok:
                raise RuntimeError(f"영상 다운로드 실패 {dl.status_code}")
            with open(save_path, "wb") as f:
                f.write(dl.content)
            print(f"  ✅ {save_path} 다운로드 완료")
            return

        if status in ("failed", "expired"):
            raise RuntimeError(f"Grok 영상 생성 실패: status={status}, detail={data}")

        time.sleep(interval)
        elapsed += interval

    raise TimeoutError(f"Grok 영상 생성 타임아웃 ({timeout_sec}s 초과)")


def _ensure_portrait(mp4_path: str, target_w: int = 1080, target_h: int = 1920):
    """
    무조건 1080x1920 세로 포맷으로 변환 (ffprobe 없이 ffmpeg만 사용).
    - scale: 높이를 1920에 맞추되 비율 유지 → 가로가 1920보다 커질 수 있음
    - crop: 중앙 1080x1920 크롭
    가로(16:9) 영상도, 이미 세로인 영상도 모두 정확히 1080x1920으로 출력.
    """
    import subprocess, imageio_ffmpeg, shutil

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    tmp = mp4_path + ".portrait_tmp.mp4"

    # scale=높이 맞춤(비율 유지) → crop 중앙 1080x1920
    vf = (
        f"scale=-2:{target_h},"          # 높이를 1920으로, 너비는 짝수 자동
        f"crop={target_w}:{target_h}"    # 중앙 1080 크롭
    )
    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-i", mp4_path,
        "-vf", vf,
        "-r", "30",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-an",                  # Grok 내장 음악/음성 제거
        "-pix_fmt", "yuv420p",
        tmp,
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if result.returncode == 0:
        shutil.move(tmp, mp4_path)
        print(f"  [portrait] → {target_w}x{target_h} 완료")
    else:
        err = result.stderr.decode("utf-8", errors="replace")[-300:]
        print(f"  [portrait] 변환 실패: {err}")
        if Path(tmp).exists():
            Path(tmp).unlink()

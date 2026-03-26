"""
ffmpeg으로 장면별 영상+음성 합치기 → 최종 MP4 출력
"""
import os
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from mutagen.mp3 import MP3

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUTPUT_DIR = Path("output")

FADE_OUT_SEC = 0.35   # 장면 끝 오디오 페이드 아웃 길이
FADE_IN_SEC  = 0.15   # 장면 시작 오디오 페이드 인 길이
VIDEO_PAD    = 1.5    # 비디오 끝 마지막프레임 유지 여유 (초) — 음성 끊김 방지


def _run_ffmpeg(cmd: list, timeout: int = 180):
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    if result.returncode != 0:
        err = result.stderr.decode("utf-8", errors="replace")[-800:]
        raise RuntimeError(f"ffmpeg 오류:\n{err}")
    return result


def _audio_duration(path: str) -> float:
    return MP3(path).info.length


def merge_scene(video_path: str, audio_path: str, out_path: str,
                audio_offset: float = 0.0) -> str:
    """
    영상 + 음성 합치기.
    - 음성이 영상보다 길어도 잘리지 않음 (tpad로 마지막 프레임 유지)
    - 페이드인/아웃으로 장면 경계 부드럽게 처리
    - audio_offset: 양수=딜레이, 음수=앞당김
    """
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)

    aud_dur = _audio_duration(audio_path)
    # 출력 길이 = 오디오 길이 + 오프셋 여유
    output_duration = aud_dur + max(0.0, audio_offset) + 0.1

    # ── 오디오 필터 ──────────────────────────────
    fade_out_start = max(0.0, aud_dur - FADE_OUT_SEC)
    if audio_offset > 0:
        delay_ms = int(audio_offset * 1000)
        aud_f = (
            f"[1:a]adelay={delay_ms}|{delay_ms},"
            f"afade=t=in:st=0:d={FADE_IN_SEC},"
            f"afade=t=out:st={fade_out_start:.3f}:d={FADE_OUT_SEC},"
            f"apad[a]"
        )
    elif audio_offset < 0:
        trim_sec = -audio_offset
        aud_f = (
            f"[1:a]atrim=start={trim_sec:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={FADE_IN_SEC},"
            f"afade=t=out:st={fade_out_start:.3f}:d={FADE_OUT_SEC},"
            f"apad[a]"
        )
    else:
        aud_f = (
            f"[1:a]afade=t=in:st=0:d={FADE_IN_SEC},"
            f"afade=t=out:st={fade_out_start:.3f}:d={FADE_OUT_SEC},"
            f"apad[a]"
        )

    # ── 비디오 필터: 1080x1920 강제 + 30fps + 마지막 프레임 유지 ──
    # tpad를 output_duration 기준으로 충분히 크게 설정 → 음성보다 영상이 짧아도 검은화면 없음
    # 실제 출력 길이는 -t output_duration이 정확히 제한함
    vid_pad = output_duration + 2.0
    vid_f = (
        f"[0:v]"
        f"scale=-2:1920,"
        f"crop=1080:1920,"
        f"fps=30,"
        f"tpad=stop_mode=clone:stop_duration={vid_pad:.1f}"
        f"[v]"
    )

    cmd = [
        FFMPEG, "-y",
        "-loglevel", "error",
        "-i", video_path,
        "-i", audio_path,
        "-filter_complex", f"{vid_f};{aud_f}",
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-t", f"{output_duration:.3f}",
        "-movflags", "+faststart",
        "-pix_fmt", "yuv420p",
        out_path,
    ]
    _run_ffmpeg(cmd)
    return out_path


def concatenate_scenes(scene_paths: list, output_path: str):
    """여러 MP4를 하나로 이어붙이기 (오디오 정규화 포함)."""
    OUTPUT_DIR.mkdir(exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, encoding="utf-8"
    ) as f:
        for p in scene_paths:
            safe = str(Path(p).resolve()).replace("\\", "/")
            f.write(f"file '{safe}'\n")
        list_path = f.name

    cmd = [
        FFMPEG, "-y",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", list_path,
        "-c", "copy",               # 재인코딩 없이 스트림 복사 → 끊김·싱크 문제 방지
        "-movflags", "+faststart",
        output_path,
    ]
    try:
        _run_ffmpeg(cmd, timeout=300)
    finally:
        os.unlink(list_path)
    return output_path


def build_final_mp4(scenes: list, output_path: str = "output/shorts_final.mp4",
                    progress_callback=None) -> str:
    """장면별 합치기 → 전체 이어붙여 최종 MP4 반환."""
    merged_dir = Path("output/merged")
    merged_dir.mkdir(parents=True, exist_ok=True)

    merged_paths = []
    for i, scene in enumerate(scenes):
        if progress_callback:
            progress_callback(f"  장면 {i+1}/{len(scenes)} 합치는 중...")
        merged_path = str(merged_dir / f"merged_{i:02d}.mp4")
        merge_scene(
            scene["video"], scene["audio"], merged_path,
            audio_offset=scene.get("audio_offset", 0.0),
        )
        merged_paths.append(merged_path)

    if progress_callback:
        progress_callback("  전체 장면 이어붙이는 중...")
    concatenate_scenes(merged_paths, output_path)

    if progress_callback:
        progress_callback(f"  완료: {output_path}")
    return output_path

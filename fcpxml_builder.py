"""
CapCut / Final Cut Pro 호환 FCPXML 생성
세로형 1080x1920, 30fps 타임라인
각 장면: 비디오 클립 위에 오디오 클립 동기화
"""
from pathlib import Path
from lxml import etree


# FCPXML 시간 포맷: rational time (분자/분모s)
# 30fps 기준으로 프레임 정밀도 사용
FRAME_RATE = 30  # fps
FRAME_DURATION = "1/30s"


def _to_time(seconds: float) -> str:
    """초 → FCPXML rational time 문자열 (예: 195/30s)"""
    frames = round(seconds * FRAME_RATE)
    return f"{frames}/{FRAME_RATE}s"


def build_fcpxml(scenes: list[dict], output_path: str = "output/shorts_project.fcpxml"):
    """
    scenes: [{"video": path, "audio": path, "duration": float}, ...]
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    total_duration = sum(s["duration"] for s in scenes)

    # ── 루트 ──────────────────────────────────────────────────
    root = etree.Element("fcpxml", version="1.9")

    # ── resources ─────────────────────────────────────────────
    resources = etree.SubElement(root, "resources")

    # 시퀀스 포맷 (세로형 1080x1920 30fps)
    fmt = etree.SubElement(
        resources,
        "format",
        id="r0",
        name="FFVideoFormat1080x1920at30i",
        frameDuration=FRAME_DURATION,
        width="1080",
        height="1920",
        colorSpace="1-1-1 (Rec. 709)",
    )

    # 각 클립 에셋 등록
    for i, scene in enumerate(scenes):
        # Path.as_uri() → file:///C:/Users/... (CapCut/FCP 호환 올바른 URI 형식)
        vid_uri = Path(scene["video"]).resolve().as_uri()
        aud_uri = Path(scene["audio"]).resolve().as_uri()
        dur_str = _to_time(scene["duration"])

        etree.SubElement(
            resources,
            "asset",
            id=f"rv{i}",
            name=f"scene_{i:02d}_video",
            src=vid_uri,
            duration=dur_str,
            hasVideo="1",
            hasAudio="0",
            format="r0",
        )
        etree.SubElement(
            resources,
            "asset",
            id=f"ra{i}",
            name=f"scene_{i:02d}_audio",
            src=aud_uri,
            duration=dur_str,
            hasVideo="0",
            hasAudio="1",
        )

    # ── library / event / project ──────────────────────────────
    library = etree.SubElement(root, "library")
    event = etree.SubElement(library, "event", name="Shorts Pipeline")
    project = etree.SubElement(event, "project", name="shorts_project")

    sequence = etree.SubElement(
        project,
        "sequence",
        format="r0",
        duration=_to_time(total_duration),
        tcStart="0s",
        tcFormat="NDF",
        audioLayout="stereo",
        audioRate="48k",
    )

    spine = etree.SubElement(sequence, "spine")

    # ── 타임라인 배치 ──────────────────────────────────────────
    current_offset = 0.0

    for i, scene in enumerate(scenes):
        dur = scene["duration"]
        # 장면별 오디오 오프셋 (양수=오디오 늦게, 음수=오디오 빠르게)
        audio_offset_sec = float(scene.get("audio_offset", 0.0))

        offset_str = _to_time(current_offset)
        dur_str = _to_time(dur)

        # 비디오 클립
        video_clip = etree.SubElement(
            spine,
            "asset-clip",
            ref=f"rv{i}",
            name=f"scene_{i:02d}_video",
            offset=offset_str,
            duration=dur_str,
            format="r0",
            tcFormat="NDF",
        )

        # 오디오 클립 — audio_offset_sec 만큼 딜레이/앞당김
        audio_lane_offset = max(0.0, audio_offset_sec)   # lane 내 오프셋 (음수 불가 → 0 클램프)
        audio_start = max(0.0, -audio_offset_sec)        # 오디오 시작점 (빠르게 할 때 앞 부분 자름)
        etree.SubElement(
            video_clip,
            "asset-clip",
            ref=f"ra{i}",
            name=f"scene_{i:02d}_audio",
            lane="1",
            offset=_to_time(audio_lane_offset),
            start=_to_time(audio_start),
            duration=dur_str,
            role="dialogue",
        )

        current_offset += dur

    # ── 파일 저장 ──────────────────────────────────────────────
    tree = etree.ElementTree(root)
    etree.indent(tree, space="  ")

    with open(output_path, "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write(b'<!DOCTYPE fcpxml>\n')
        tree.write(f, encoding="utf-8", xml_declaration=False)

    print(f"\n✅ FCPXML 생성 완료: {output_path}")
    print(f"   총 {len(scenes)}장면 / {total_duration:.1f}초")
    print(f"   CapCut에서 '가져오기 → FCPXML'로 불러오세요.")
    return output_path

"""
YouTube Shorts 자동 생성 파이프라인
Claude → ElevenLabs → Grok Aurora → FCPXML (CapCut)

사용법:
  python main.py --topic "미래 도시에서 길을 잃은 소년" --style 2D_ANIME
  python main.py --topic "우주를 여행하는 소녀" --style 3D_PIXAR
"""
import argparse
import json
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from claude_script import generate_script
from elevenlabs_voice import generate_voice
from grok_video import generate_video
from fcpxml_builder import build_fcpxml

CHARACTER_IMAGE_PATH = "hero.jpg"  # 주인공 레퍼런스 이미지 (없어도 동작)


def run_pipeline(topic: str, style: str):
    print(f"\n{'='*50}")
    print(f"🎬 쇼츠 제작 시작")
    print(f"   주제: {topic}")
    print(f"   스타일: {style}")
    print(f"{'='*50}\n")

    # 1. Claude 대본 생성
    print("📝 [1/4] Claude 대본 생성 중...")
    scenes = generate_script(topic, style)

    # 대본 저장 (참고용)
    Path("output").mkdir(exist_ok=True)
    with open("output/script.json", "w", encoding="utf-8") as f:
        json.dump(scenes, f, ensure_ascii=False, indent=2)
    print(f"   대본 저장: output/script.json\n")

    # 2 & 3. 각 장면별 음성 + 영상 생성
    final_assets = []

    for i, scene in enumerate(scenes):
        scene_num = scene.get("scene", i + 1)
        narration = scene["narration"]
        video_prompt = scene["grok_video_prompt"]

        print(f"🎬 [장면 {scene_num}/{len(scenes)}] '{narration[:30]}...'")

        # ElevenLabs 음성
        print("  🎙️ [2/4] 음성 생성 중...")
        audio_path, actual_duration = generate_voice(narration, i)

        # Grok 영상
        print("  🎞️ [3/4] Grok 영상 생성 중...")
        video_path = generate_video(video_prompt, CHARACTER_IMAGE_PATH, i, style)

        final_assets.append({
            "video": video_path,
            "audio": audio_path,
            "duration": actual_duration,
            "narration": narration,
        })
        print()

    # 4. FCPXML 생성
    print("📁 [4/4] CapCut 프로젝트 파일 생성 중...")
    output_xml = build_fcpxml(final_assets, "output/shorts_project.fcpxml")

    print(f"\n{'='*50}")
    print("🚀 완료! 다음 단계:")
    print("  1. CapCut 실행")
    print("  2. 새 프로젝트 → 가져오기 → FCPXML")
    print(f"  3. output/shorts_project.fcpxml 선택")
    print("  4. 자막/효과 추가 후 내보내기 (9:16 / 1080x1920 / 60fps)")
    print(f"{'='*50}\n")

    return output_xml


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YouTube Shorts 자동 생성 파이프라인")
    parser.add_argument("--topic", required=True, help="쇼츠 주제 (예: '미래 도시에서 길을 잃은 소년')")
    parser.add_argument(
        "--style",
        choices=["2D_ANIME", "3D_PIXAR"],
        default="2D_ANIME",
        help="영상 스타일 (기본값: 2D_ANIME)",
    )
    args = parser.parse_args()

    run_pipeline(args.topic, args.style)

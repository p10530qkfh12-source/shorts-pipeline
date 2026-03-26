"""ElevenLabs TTS로 나레이션 MP3 생성"""
import os
import requests
from pathlib import Path
from mutagen.mp3 import MP3

OUTPUT_DIR = Path("output/audio")

def generate_voice(text: str, scene_idx: int) -> tuple[str, float]:
    """
    Returns (mp3_path, duration_seconds)
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    api_key = os.environ["ELEVENLABS_API_KEY"]
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.85,       # 높을수록 발음 또렷하고 일관됨
            "similarity_boost": 0.75, # 목소리 개성 유지
            "style": 0.15,           # 낮을수록 발음 뭉개짐 방지
            "use_speaker_boost": True,
        },
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()

    mp3_path = str(OUTPUT_DIR / f"scene_{scene_idx:02d}.mp3")
    with open(mp3_path, "wb") as f:
        f.write(resp.content)

    # 실제 오디오 길이 측정
    audio = MP3(mp3_path)
    duration = audio.info.length

    print(f"  🎙️ scene_{scene_idx:02d}.mp3 생성 ({duration:.1f}초)")
    return mp3_path, duration

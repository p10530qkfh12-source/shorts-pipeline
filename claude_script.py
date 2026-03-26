"""Claude API로 쇼츠 대본 생성"""
import json
import re
import anthropic
import os

def generate_script(topic: str, style_type: str) -> list[dict]:
    """
    Returns list of scenes:
    [{"scene": 1, "narration": "...", "grok_video_prompt": "..."}, ...]
    style_type: "2D_ANIME" | "3D_PIXAR"
    """
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    system = (
        "너는 유튜브 쇼츠 전문 대본 작가야. "
        "요청한 JSON 형식만 반환해. 추가 설명 없이 코드 블록도 없이 순수 JSON만."
    )

    user = f"""
주제: '{topic}'
스타일: {style_type}

60초 쇼츠 대본을 JSON 배열로 작성해줘.
규칙:
- 총 8장면 (각 5~8초)
- 각 장면은 아래 키를 포함:
  "scene": 장면 번호 (1~8)
  "narration": 한국어 나레이션 (TTS용). 아래 대본 작성 기준을 반드시 지킬 것:
    1) 반드시 존댓말(격식체/합쇼체)로 작성. 예: "~입니다", "~했습니다", "~하세요".
    2) 한 문장은 10단어 이내로 짧게.
    3) 문장 사이에 쉼표(,)나 마침표(.)를 적극 활용해 호흡을 조절할 것.
    4) 장면 1~2(도입부): 호기심을 자극하는 높은 톤. 의문형이나 감탄 표현 활용.
       장면 7~8(마무리): 신뢰감을 주는 안정적이고 확신에 찬 표현. 단정형 존댓말로 마무리.
       중간 장면: 정보 전달 위주, 자연스럽게 연결.
  "duration_sec": 예상 음성 길이 (초, 5~8 사이 숫자)
  "grok_video_prompt": 영어로 작성한 영상 생성 프롬프트 (주인공: orange-haired boy, 9:16 vertical, {style_type.lower()} style, cinematic lighting 포함)

출력 예시:
[
  {{
    "scene": 1,
    "narration": "정말... 이게 가능할까요? 믿기 힘든 이야기입니다.",
    "duration_sec": 6,
    "grok_video_prompt": "A boy with orange hair flying over a neon-lit futuristic city, 9:16 vertical, 2d anime style, dynamic camera angle, cinematic lighting"
  }},
  {{
    "scene": 8,
    "narration": "결국, 그는 해냈습니다. 당신도 할 수 있어요.",
    "duration_sec": 6,
    "grok_video_prompt": "A boy with orange hair standing tall on a rooftop at sunrise, 9:16 vertical, 2d anime style, warm golden lighting, cinematic shot"
  }}
]
"""

    resp = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2000,
        system=system,
        messages=[{"role": "user", "content": user}],
    )

    raw = resp.content[0].text.strip()
    # 혹시 코드블록이 있으면 제거
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    scenes = json.loads(raw)
    print(f"✅ Claude 대본 생성 완료: {len(scenes)}장면")
    return scenes

"""
YouTube Shorts 파이프라인 대시보드
실행: streamlit run dashboard.py
"""
import json
import os
import queue
import threading
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv, set_key

load_dotenv()

ENV_PATH = Path(__file__).parent / ".env"
OUTPUT_DIR = Path(__file__).parent / "output"

# ElevenLabs 보이스 목록 (이름 → Voice ID)
ELEVENLABS_VOICES = {
    "아담 (Adam)":       "pNInz6obpgDQGcFmaJgB",
    "마커스 (Marcus)":   "AZnzlk1XvdvUeBnXmlld",
    "안토니 (Antoni)":   "ErXwobaYiN019PkySvjV",
    "혁":                "",   # ElevenLabs 보이스 라이브러리에서 ID 복사 후 입력
    "현빈":              "",   # ElevenLabs 보이스 라이브러리에서 ID 복사 후 입력
    "빈":                "",   # ElevenLabs 보이스 라이브러리에서 ID 복사 후 입력
    "안나김 (Anna Kim)": "",   # ElevenLabs 보이스 라이브러리에서 ID 복사 후 입력
    "설리한":            "",   # ElevenLabs 보이스 라이브러리에서 ID 복사 후 입력
    "벨라 (Bella)":      "EXAVITQu4vr4xnSDxMaL",
    "나타샤 (Natasha)":  "",   # ElevenLabs 보이스 라이브러리에서 ID 복사 후 입력
    "직접 입력":         "__custom__",
}

st.set_page_config(
    page_title="Shorts Pipeline 대시보드",
    page_icon="🎬",
    layout="wide",
)

st.title("🎬 YouTube Shorts 자동 생성 파이프라인")

# 9:16 쇼츠 비율 CSS
st.markdown("""
<style>
/* 영상 미리보기 — 폰 화면처럼 9:16 세로 표시 */
[data-testid="stVideo"] {
    display: flex;
    justify-content: center;
    align-items: flex-start;
}
[data-testid="stVideo"] video {
    width: 200px !important;
    height: 356px !important;   /* 200 × 16/9 = 355.5 */
    object-fit: cover;
    border-radius: 12px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.4);
    background: #000;
}
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────
# 사이드바 - API 키 & 설정
# ──────────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ API 설정")

    anthropic_key = st.text_input(
        "Anthropic API Key",
        value=os.environ.get("ANTHROPIC_API_KEY", ""),
        type="password",
    )
    grok_key = st.text_input(
        "Grok API Key (xAI)",
        value=os.environ.get("GROK_API_KEY", ""),
        type="password",
    )
    elevenlabs_key = st.text_input(
        "ElevenLabs API Key",
        value=os.environ.get("ELEVENLABS_API_KEY", ""),
        type="password",
    )
    # 현재 저장된 voice_id로 드롭다운 초기값 결정
    _saved_voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")
    _id_to_name = {v: k for k, v in ELEVENLABS_VOICES.items() if v not in ("", "__custom__")}
    _default_voice_name = _id_to_name.get(_saved_voice_id, "직접 입력")
    _voice_names = list(ELEVENLABS_VOICES.keys())

    selected_voice_name = st.selectbox(
        "목소리 선택",
        options=_voice_names,
        index=_voice_names.index(_default_voice_name),
    )
    _selected_id = ELEVENLABS_VOICES[selected_voice_name]

    if selected_voice_name == "직접 입력" or _selected_id == "":
        voice_id = st.text_input(
            "Voice ID 직접 입력" if selected_voice_name == "직접 입력" else f"{selected_voice_name} — Voice ID",
            value=_saved_voice_id if selected_voice_name == "직접 입력" else "",
            help="elevenlabs.io → Voices → 해당 보이스 → ID 복사",
        )
        if _selected_id == "" and selected_voice_name != "직접 입력":
            st.warning(f"'{selected_voice_name}' ID를 elevenlabs.io/app/voice-library에서 복사해서 입력해주세요.")
    else:
        voice_id = _selected_id
        st.caption(f"Voice ID: `{voice_id}`")

    if st.button("💾 API 키 저장", use_container_width=True):
        set_key(str(ENV_PATH), "ANTHROPIC_API_KEY", anthropic_key)
        set_key(str(ENV_PATH), "GROK_API_KEY", grok_key)
        set_key(str(ENV_PATH), "ELEVENLABS_API_KEY", elevenlabs_key)
        set_key(str(ENV_PATH), "ELEVENLABS_VOICE_ID", voice_id)
        os.environ["ANTHROPIC_API_KEY"] = anthropic_key
        os.environ["GROK_API_KEY"] = grok_key
        os.environ["ELEVENLABS_API_KEY"] = elevenlabs_key
        os.environ["ELEVENLABS_VOICE_ID"] = voice_id
        st.success("저장됨!")

    st.divider()
    st.caption("📂 출력 경로: `output/`")

# ──────────────────────────────────────────────────────────
# 공통 헬퍼
# ──────────────────────────────────────────────────────────
def _rebuild_capcut(scenes, offsets, draft_name, add_subs, sub_color, sub_size, sub_y):
    """현재 video/audio 파일로 CapCut 드래프트를 재빌드하고 설치한다."""
    import capcut_builder as _cb_r, importlib
    importlib.reload(_cb_r)
    from mutagen.mp3 import MP3 as _MP3r
    assets = []
    for i, sc in enumerate(scenes):
        vp = OUTPUT_DIR / "video" / f"scene_{i:02d}.mp4"
        ap = OUTPUT_DIR / "audio" / f"scene_{i:02d}.mp3"
        if vp.exists() and ap.exists():
            assets.append({
                "video": str(vp), "audio": str(ap),
                "duration": _MP3r(str(ap)).info.length,
                "narration": sc.get("narration", ""),
                "audio_offset": offsets.get(i, 0.0),
            })
    if not assets:
        raise RuntimeError("영상/음성 파일이 없습니다.")
    if add_subs:
        _cb_r.generate_srt(assets, str(OUTPUT_DIR / "subtitles.srt"))
    draft = _cb_r.build_capcut_draft(
        assets, draft_name=draft_name[:30],
        output_dir=str(OUTPUT_DIR / "capcut_draft"),
        add_subtitles=add_subs,
        subtitle_color=sub_color,
        subtitle_size=sub_size,
        subtitle_y=sub_y,
    )
    installed, exe = _cb_r.install_to_capcut(draft)
    if exe:
        import subprocess as _sp_r
        _sp_r.Popen([exe])
    return installed


# ──────────────────────────────────────────────────────────
# 탭 구성
# ──────────────────────────────────────────────────────────
tab_pipeline, tab_voice, tab_sync, tab_results, tab_regen = st.tabs(["🎬 파이프라인", "🎙️ 음성 설정", "⏱️ 싱크 조정", "📁 결과물", "🔁 장면 재생성"])

# ──────────────────────────────────────────────────────────
# 탭1: 파이프라인 설정
# ──────────────────────────────────────────────────────────
with tab_pipeline:
    col1, col2 = st.columns([2, 1])

    with col1:
        topic = st.text_area(
            "📌 쇼츠 주제",
            value="미래 도시에서 길을 잃은 소년",
            height=80,
            help="유튜브 쇼츠 주제를 입력하세요.",
        )

    with col2:
        narration_lang = st.selectbox(
            "🌐 나레이션 언어",
            options=["한국어", "English", "日本語"],
            index=0,
        )
        style = st.selectbox(
            "🎨 영상 스타일",
            options=["2D_ANIME", "3D_PIXAR", "CINEMATIC", "REALISTIC"],
            index=0,
        )
        scene_count = st.slider("🎞️ 장면 수", min_value=3, max_value=10, value=5)
        st.caption(f"⚡ Grok 영상 API {scene_count}회 호출 (CTA 켜면 +1)")

    col3, col4 = st.columns(2)
    with col3:
        char_image = st.file_uploader(
            "🧑 주인공 레퍼런스 이미지 (선택)",
            type=["jpg", "jpeg", "png"],
            help="업로드하면 Image-to-Video로 주인공 일관성을 유지합니다.",
        )
        if char_image:
            st.image(char_image, width=200)
            hero_path = Path(__file__).parent / "hero.jpg"
            hero_path.write_bytes(char_image.read())
            st.caption(f"hero.jpg 저장됨")

    with col4:
        st.markdown("**🔧 파이프라인 단계 선택**")
        run_claude = st.checkbox("1. Claude 대본 생성", value=True)
        run_tts = st.checkbox("2. ElevenLabs 음성 생성", value=True)
        run_video = st.checkbox("3. Grok 영상 생성", value=True)
        output_format = st.radio(
            "4. 출력 형식",
            options=["📂 CapCut 프로젝트 (자동 설치)", "🎬 MP4 단일 파일", "📋 FCPXML (Final Cut Pro)"],
            index=0,
        )
        run_fcpxml = output_format.startswith("📋")

    st.divider()

    st.markdown("**📣 구독/좋아요 유도 멘트 (CTA)**")
    cta_col1, cta_col2 = st.columns([1, 3])
    with cta_col1:
        use_cta = st.toggle("마지막 장면에 CTA 추가", value=True,
                            help="영상 마지막에 구독·좋아요 유도 나레이션 장면을 자동으로 덧붙입니다")
    with cta_col2:
        cta_text = st.text_input(
            "CTA 멘트",
            value="구독과 좋아요는 저에게 큰 힘이 됩니다. 알림 설정도 꼭 눌러주세요!",
            help="마지막 장면 나레이션으로 사용됩니다",
            disabled=not use_cta,
        )

    st.divider()

    st.markdown("**💬 자막 설정**")
    sub_col1, sub_col2, sub_col3 = st.columns(3)
    with sub_col1:
        auto_subtitle = st.toggle("자막 자동 생성", value=True,
                                  help="CapCut 드래프트에 자막 텍스트 트랙 추가 + SRT 파일 생성")
    with sub_col2:
        subtitle_color = st.color_picker("자막 색상", value="#FFFFFF")
    with sub_col3:
        subtitle_size = st.slider("자막 크기", min_value=4.0, max_value=16.0, value=10.0, step=0.5)
    subtitle_y = st.slider("자막 세로 위치 (0=중앙, 양수=아래)",
                           min_value=0.0, max_value=1.5, value=0.78, step=0.01,
                           help="0.78 권장 (화면 하단 80%). 잘릴 경우 낮춰주세요.")

    st.divider()

    run_btn = st.button("🚀 파이프라인 실행", type="primary", use_container_width=True)

    log_area = st.empty()
    progress_bar = st.empty()

# ──────────────────────────────────────────────────────────
# 탭2: 음성 세부 설정
# ──────────────────────────────────────────────────────────

# Edge-TTS 언어별 기본 보이스
EDGE_VOICES = {
    "한국어": [
        "ko-KR-SunHiNeural (여성, 기본)",
        "ko-KR-InJoonNeural (남성)",
        "ko-KR-BongJinNeural (남성)",
        "ko-KR-GookMinNeural (남성)",
        "ko-KR-YuJinNeural (여성)",
    ],
    "English": [
        "en-US-JennyNeural (여성, 기본)",
        "en-US-GuyNeural (남성)",
        "en-US-AriaNeural (여성)",
        "en-GB-SoniaNeural (영국 여성)",
        "en-AU-NatashaNeural (호주 여성)",
    ],
    "日本語": [
        "ja-JP-NanamiNeural (여성, 기본)",
        "ja-JP-KeitaNeural (남성)",
        "ja-JP-AoiNeural (여성)",
        "ja-JP-DaichiNeural (남성)",
    ],
}

with tab_voice:
    st.subheader("🎙️ TTS 설정")

    tts_provider = "💎 ElevenLabs (유료, 고품질)"
    st.markdown("**ElevenLabs — 고품질 감정 표현 보이스**")
    col_v1, col_v2 = st.columns(2)

    with col_v1:
        stability = st.slider(
            "Stability (안정성)",
            min_value=0.0, max_value=1.0, value=0.85, step=0.05,
            help="높을수록 발음 또렷하고 일관됨",
        )
        similarity_boost = st.slider(
            "Similarity Boost (유사도)",
            min_value=0.0, max_value=1.0, value=0.75, step=0.05,
        )
    with col_v2:
        voice_style = st.slider(
            "Style (스타일 강도)",
            min_value=0.0, max_value=1.0, value=0.15, step=0.05,
        )
        speaker_boost = st.checkbox("Speaker Boost", value=True)

    tts_model = st.selectbox(
        "TTS 모델",
        options=[
            "eleven_multilingual_v2",
            "eleven_turbo_v2_5",
            "eleven_flash_v2_5",
        ],
        index=0,
    )
    st.info(
        f"현재 설정: stability={stability}, similarity_boost={similarity_boost}, "
        f"style={voice_style}, speaker_boost={speaker_boost}, model={tts_model}"
    )

    # Edge TTS 미사용 기본값
    edge_voice = "ko-KR-SunHiNeural"
    edge_rate = 0
    edge_pitch = 0

# ──────────────────────────────────────────────────────────
# 탭3: 싱크 조정
# ──────────────────────────────────────────────────────────
with tab_sync:
    st.subheader("⏱️ 오디오 / 영상 싱크 조정")

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        auto_sync = st.toggle("🔄 자동 싱크 (영상 길이 = 오디오 길이)", value=True,
                              help="ON: 영상 생성 시 duration을 오디오 길이에 맞춤 (1~15초 범위)")
    with col_s2:
        global_audio_offset = st.slider(
            "전체 오디오 오프셋 (초)",
            min_value=-3.0, max_value=3.0, value=0.0, step=0.1,
            help="양수: 오디오를 영상보다 늦게 시작 / 음수: 오디오를 먼저 시작",
        )

    st.divider()
    st.markdown("**장면별 오디오 오프셋 (수동 세부 조정)**")
    st.caption("대본이 생성된 후 장면별로 세밀하게 조정할 수 있습니다. 🔄 새로고침 후 슬라이더가 나타납니다.")

    # script.json이 있으면 장면별 슬라이더 표시
    script_path_sync = OUTPUT_DIR / "script.json"
    scene_offsets = {}

    if script_path_sync.exists():
        with open(script_path_sync, encoding="utf-8") as _f:
            _scenes = json.load(_f)

        for _sc in _scenes:
            _idx = _sc.get("scene", 0) - 1
            _narr = _sc.get("narration", "")[:30]
            scene_offsets[_idx] = st.slider(
                f"장면 {_idx+1}: {_narr}",
                min_value=-3.0, max_value=3.0,
                value=global_audio_offset,
                step=0.1,
                key=f"offset_{_idx}",
            )
    else:
        st.info("먼저 파이프라인을 실행해 대본을 생성하세요.")
        for i in range(8):
            scene_offsets[i] = global_audio_offset

    # FCPXML 재생성 버튼 (영상/오디오는 유지하고 싱크만 바꿀 때)
    st.divider()
    if st.button("🔁 현재 오프셋으로 FCPXML 재생성", use_container_width=True):
        _sp = OUTPUT_DIR / "script.json"
        if _sp.exists():
            with open(_sp, encoding="utf-8") as _f:
                _sc_data = json.load(_f)

            _assets = []
            for _i, _sc in enumerate(_sc_data):
                _vp = str(OUTPUT_DIR / "video" / f"scene_{_i:02d}.mp4")
                _ap = str(OUTPUT_DIR / "audio" / f"scene_{_i:02d}.mp3")
                if not Path(_vp).exists() or not Path(_ap).exists():
                    st.error(f"scene_{_i:02d} 파일 없음. 먼저 파이프라인을 실행하세요.")
                    break
                from mutagen.mp3 import MP3
                _dur = MP3(_ap).info.length
                _assets.append({
                    "video": _vp, "audio": _ap, "duration": _dur,
                    "narration": _sc.get("narration", ""),
                    "audio_offset": scene_offsets.get(_i, global_audio_offset),
                })
            else:
                import fcpxml_builder, importlib
                importlib.reload(fcpxml_builder)
                fcpxml_builder.build_fcpxml(_assets, str(OUTPUT_DIR / "shorts_project.fcpxml"))
                st.success("✅ FCPXML 재생성 완료!")
        else:
            st.warning("대본 파일이 없습니다.")

# ──────────────────────────────────────────────────────────
# 탭4: 결과물
# ──────────────────────────────────────────────────────────
with tab_results:
    st.subheader("📁 생성된 결과물")

    refresh = st.button("🔄 새로고침")

    # 스크립트
    script_path = OUTPUT_DIR / "script.json"
    if script_path.exists():
        with st.expander("📝 대본 (script.json)", expanded=False):
            with open(script_path, encoding="utf-8") as f:
                script_data = json.load(f)
            st.json(script_data)

    # 영상 파일
    video_dir = OUTPUT_DIR / "video"
    if video_dir.exists():
        mp4_files = sorted(video_dir.glob("*.mp4"))
        if mp4_files:
            st.markdown(f"**🎞️ 영상 ({len(mp4_files)}개)**")
            cols = st.columns(min(len(mp4_files), 4))
            for i, mp4 in enumerate(mp4_files):
                with cols[i % 4]:
                    st.video(str(mp4))
                    st.caption(mp4.name)

    # 오디오 파일
    audio_dir = OUTPUT_DIR / "audio"
    if audio_dir.exists():
        mp3_files = sorted(audio_dir.glob("*.mp3"))
        if mp3_files:
            st.markdown(f"**🎙️ 음성 ({len(mp3_files)}개)**")
            for mp3 in mp3_files:
                st.audio(str(mp3))
                st.caption(mp3.name)

    st.divider()

    # CapCut 드래프트
    capcut_dir = OUTPUT_DIR / "capcut_draft"
    if capcut_dir.exists():
        st.markdown("**📂 CapCut 프로젝트**")
        import shutil, tempfile
        zip_buf = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
        zip_buf.close()
        shutil.make_archive(zip_buf.name.replace(".zip",""), "zip", str(capcut_dir.parent), capcut_dir.name)
        with open(zip_buf.name, "rb") as f:
            st.download_button(
                label="⬇️ CapCut 프로젝트 ZIP 다운로드",
                data=f,
                file_name="capcut_draft.zip",
                mime="application/zip",
                use_container_width=True,
                help="압축 해제 후 폴더를 CapCut 드래프트 경로에 복사하세요"
            )
        capcut_path = Path(os.environ.get("LOCALAPPDATA","")) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft"
        st.caption(f"CapCut 드래프트 경로: `{capcut_path}`")
        if st.button("🚀 CapCut에 자동 설치 & 열기", use_container_width=True):
            try:
                import capcut_builder, importlib, subprocess as sp
                importlib.reload(capcut_builder)
                installed, exe = capcut_builder.install_to_capcut(str(capcut_dir))
                st.success(f"✅ 설치 완료! 경로: `{installed}`")
                if exe:
                    sp.Popen([exe])
                    st.info("CapCut을 실행했습니다. 드래프트 탭에서 확인하세요.")
                else:
                    sp.Popen(["explorer", installed])
                    st.warning("CapCut 실행 파일을 찾지 못했습니다. 탐색기에서 폴더를 확인하고 CapCut을 직접 실행하세요.")
            except Exception as e:
                st.error(f"설치 실패: {e}")

    # 최종 MP4
    final_mp4 = OUTPUT_DIR / "shorts_final.mp4"
    if final_mp4.exists():
        st.markdown("**🎬 최종 MP4**")
        st.video(str(final_mp4))
        with open(final_mp4, "rb") as f:
            st.download_button(
                label="⬇️ MP4 다운로드",
                data=f, file_name="shorts_final.mp4", mime="video/mp4",
                use_container_width=True,
            )
        if st.button("▶️ 탐색기에서 열기", use_container_width=True):
            import subprocess
            subprocess.Popen(["explorer", "/select,", str(final_mp4.resolve())])

    # SRT 자막 다운로드
    srt_path = OUTPUT_DIR / "subtitles.srt"
    if srt_path.exists():
        st.markdown("**💬 자막 파일**")
        with open(srt_path, encoding="utf-8") as _f:
            srt_preview = _f.read()
        with st.expander("📄 자막 미리보기 (SRT)", expanded=False):
            st.text(srt_preview)
        with open(srt_path, "rb") as f:
            st.download_button(
                label="⬇️ SRT 자막 파일 다운로드",
                data=f, file_name="subtitles.srt", mime="text/plain",
                use_container_width=True,
                help="유튜브 업로드 시 자막으로 사용하거나 영상 편집 프로그램에 임포트하세요",
            )
        # MP4에 자막 굽기 (hardsub)
        final_mp4 = OUTPUT_DIR / "shorts_final.mp4"
        if final_mp4.exists():
            if st.button("🔥 MP4에 자막 굽기 (Hardsub)", use_container_width=True,
                         help="자막이 영상에 직접 삽입된 MP4를 생성합니다"):
                try:
                    import imageio_ffmpeg, subprocess as _sp_sub
                    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
                    _out_sub = str(OUTPUT_DIR / "shorts_subtitled.mp4")
                    _srt_win = str(srt_path).replace("\\", "/").replace(":", "\\:")
                    _cmd_sub = [
                        ffmpeg_exe, "-y",
                        "-i", str(final_mp4),
                        "-vf", f"subtitles='{_srt_win}':force_style='FontSize=18,PrimaryColour=&HFFFFFF,OutlineColour=&H000000,Outline=2,Alignment=2'",
                        "-c:a", "copy",
                        _out_sub,
                    ]
                    _r = _sp_sub.run(_cmd_sub, capture_output=True, timeout=300)
                    if _r.returncode == 0:
                        st.success(f"✅ 자막 굽기 완료! → `shorts_subtitled.mp4`")
                        with open(_out_sub, "rb") as _f2:
                            st.download_button(
                                "⬇️ 자막 포함 MP4 다운로드",
                                data=_f2,
                                file_name="shorts_subtitled.mp4",
                                mime="video/mp4",
                                use_container_width=True,
                            )
                    else:
                        st.error(f"자막 굽기 실패: {_r.stderr.decode()[:300]}")
                except Exception as _e_sub:
                    st.error(f"오류: {_e_sub}")

    # FCPXML 다운로드
    fcpxml_path = OUTPUT_DIR / "shorts_project.fcpxml"
    if fcpxml_path.exists():
        with open(fcpxml_path, "rb") as f:
            st.download_button(
                label="⬇️ FCPXML 다운로드 (Final Cut Pro)",
                data=f, file_name="shorts_project.fcpxml", mime="application/xml",
                use_container_width=True,
            )

# ──────────────────────────────────────────────────────────
# 탭5: 장면 재생성
# ──────────────────────────────────────────────────────────
with tab_regen:
    st.subheader("🔁 장면별 재생성")
    st.caption("영상·음성이 잘못 생성된 장면만 골라 다시 만듭니다. 나머지 장면은 유지됩니다.")

    _script_path = OUTPUT_DIR / "script.json"
    if not _script_path.exists():
        st.info("먼저 파이프라인을 실행해 대본을 생성하세요.")
    else:
        with open(_script_path, encoding="utf-8") as _f:
            _regen_scenes = json.load(_f)

        # ── 장면별 카드 ──────────────────────────────────────
        for _sc in _regen_scenes:
            _idx     = _sc.get("scene", 1) - 1
            _narr    = _sc.get("narration", "")
            _vprompt = _sc.get("grok_video_prompt", "")
            _vpath   = OUTPUT_DIR / "video" / f"scene_{_idx:02d}.mp4"
            _apath   = OUTPUT_DIR / "audio" / f"scene_{_idx:02d}.mp3"

            with st.expander(f"장면 {_idx+1}  |  {_narr[:45]}", expanded=False):

                # 미리보기 행
                _pc1, _pc2 = st.columns([1, 2])
                with _pc1:
                    st.caption("🎬 영상")
                    if _vpath.exists():
                        st.video(str(_vpath))
                    else:
                        st.warning("영상 없음")
                with _pc2:
                    st.caption("🎙️ 음성")
                    if _apath.exists():
                        st.audio(str(_apath))
                    else:
                        st.warning("음성 없음")
                    st.caption(f"나레이션: {_narr}")

                st.markdown("---")

                # ── 영상 재생성 ──────────────────────────────
                with st.container():
                    st.markdown("**🎬 영상 재생성**")
                    _new_prompt = st.text_area(
                        "Grok 프롬프트 수정",
                        value=_vprompt,
                        height=80,
                        key=f"prompt_{_idx}",
                    )
                    _rc1, _rc2 = st.columns(2)
                    with _rc1:
                        _do_video = st.button(
                            f"🎬 장면 {_idx+1} 영상 재생성",
                            key=f"regen_v_{_idx}",
                            use_container_width=True,
                            type="primary",
                        )
                    with _rc2:
                        _apply_after_v = st.checkbox(
                            "재생성 후 CapCut 재설치",
                            key=f"apply_v_{_idx}",
                            value=True,
                        )

                    if _do_video:
                        _vlog = st.empty()
                        _vlog.info(f"장면 {_idx+1} 영상 재생성 중...")
                        try:
                            import grok_video as _gv, importlib
                            importlib.reload(_gv)
                            _hero_img = str(Path(__file__).parent / "hero.jpg")
                            _req_dur = 0.0
                            if _apath.exists():
                                from mutagen.mp3 import MP3 as _MP3
                                _req_dur = _MP3(str(_apath)).info.length
                            if _new_prompt != _vprompt:
                                _regen_scenes[_idx]["grok_video_prompt"] = _new_prompt
                                with open(_script_path, "w", encoding="utf-8") as _wf:
                                    json.dump(_regen_scenes, _wf, ensure_ascii=False, indent=2)
                            _gv.generate_video(_new_prompt, _hero_img, _idx, style, duration_sec=_req_dur)
                            _vlog.success(f"✅ 장면 {_idx+1} 영상 재생성 완료!")
                            if _apply_after_v:
                                _rebuild_capcut(_regen_scenes, scene_offsets, topic, auto_subtitle,
                                                subtitle_color, subtitle_size, subtitle_y)
                        except Exception as _e:
                            _vlog.error(f"오류: {_e}")

                st.markdown("---")

                # ── 음성 재생성 ──────────────────────────────
                with st.container():
                    st.markdown("**🎙️ 음성 재생성**")
                    _new_narr = st.text_area(
                        "나레이션 텍스트 수정",
                        value=_narr,
                        height=80,
                        key=f"narr_{_idx}",
                    )
                    _ac1, _ac2 = st.columns(2)
                    with _ac1:
                        _do_audio = st.button(
                            f"🎙️ 장면 {_idx+1} 음성 재생성",
                            key=f"regen_a_{_idx}",
                            use_container_width=True,
                            type="primary",
                        )
                    with _ac2:
                        _apply_after_a = st.checkbox(
                            "재생성 후 CapCut 재설치",
                            key=f"apply_a_{_idx}",
                            value=True,
                        )

                    if _do_audio:
                        _alog = st.empty()
                        _alog.info(f"장면 {_idx+1} 음성 재생성 중...")
                        try:
                            import requests as _req_tts
                            _el_key  = os.environ.get("ELEVENLABS_API_KEY", "")
                            _el_vid  = voice_id
                            _el_url  = f"https://api.elevenlabs.io/v1/text-to-speech/{_el_vid}"
                            _el_hdrs = {"xi-api-key": _el_key, "Content-Type": "application/json"}
                            _el_body = {
                                "text": _new_narr,
                                "model_id": tts_model,
                                "voice_settings": {
                                    "stability": stability,
                                    "similarity_boost": similarity_boost,
                                    "style": voice_style,
                                    "use_speaker_boost": speaker_boost,
                                },
                            }
                            _el_r = _req_tts.post(_el_url, headers=_el_hdrs, json=_el_body, timeout=60)
                            _el_r.raise_for_status()
                            (OUTPUT_DIR / "audio").mkdir(parents=True, exist_ok=True)
                            _apath.write_bytes(_el_r.content)
                            # 나레이션 텍스트가 바뀌었으면 script.json에 반영
                            if _new_narr != _narr:
                                _regen_scenes[_idx]["narration"] = _new_narr
                                with open(_script_path, "w", encoding="utf-8") as _wf:
                                    json.dump(_regen_scenes, _wf, ensure_ascii=False, indent=2)
                            _alog.success(f"✅ 장면 {_idx+1} 음성 재생성 완료!")
                            if _apply_after_a:
                                _rebuild_capcut(_regen_scenes, scene_offsets, topic, auto_subtitle,
                                                subtitle_color, subtitle_size, subtitle_y)
                        except Exception as _e:
                            _alog.error(f"오류: {_e}")

        # ── 하단 공통 버튼 ───────────────────────────────────
        st.divider()
        _bot1, _bot2 = st.columns(2)

        with _bot1:
            st.markdown("**💬 자막만 재생성**")
            st.caption("음성·영상은 그대로, 자막(SRT + CapCut 텍스트)만 다시 만듭니다.")
            if st.button("💬 자막 재생성 & CapCut 재설치", use_container_width=True):
                try:
                    import capcut_builder as _cb_s, importlib
                    importlib.reload(_cb_s)
                    _sub_assets = []
                    for _i_s, _sc_s in enumerate(_regen_scenes):
                        _vp_s = OUTPUT_DIR / "video" / f"scene_{_i_s:02d}.mp4"
                        _ap_s = OUTPUT_DIR / "audio" / f"scene_{_i_s:02d}.mp3"
                        if _vp_s.exists() and _ap_s.exists():
                            from mutagen.mp3 import MP3 as _MP3s
                            _sub_assets.append({
                                "video": str(_vp_s), "audio": str(_ap_s),
                                "duration": _MP3s(str(_ap_s)).info.length,
                                "narration": _sc_s.get("narration", ""),
                                "audio_offset": scene_offsets.get(_i_s, 0.0),
                            })
                    if _sub_assets:
                        _cb_s.generate_srt(_sub_assets, str(OUTPUT_DIR / "subtitles.srt"))
                        _d_s = _cb_s.build_capcut_draft(
                            _sub_assets, draft_name=topic[:30],
                            output_dir=str(OUTPUT_DIR / "capcut_draft"),
                            add_subtitles=True,
                            subtitle_color=subtitle_color,
                            subtitle_size=subtitle_size,
                            subtitle_y=subtitle_y,
                        )
                        _cb_s.install_to_capcut(_d_s)
                        st.success("✅ 자막 재생성 & CapCut 재설치 완료!")
                    else:
                        st.warning("음성/영상 파일이 없습니다.")
                except Exception as _e_s:
                    st.error(f"오류: {_e_s}")

        with _bot2:
            st.markdown("**🔄 CapCut 드래프트 재빌드**")
            st.caption("현재 영상·음성 파일 그대로 CapCut 프로젝트만 다시 만듭니다.")
            if st.button("🔄 CapCut 드래프트 재빌드", use_container_width=True):
                try:
                    _rebuild_capcut(_regen_scenes, scene_offsets, topic, auto_subtitle,
                                    subtitle_color, subtitle_size, subtitle_y)
                    st.success("✅ CapCut 드래프트 재빌드 완료!")
                except Exception as _e2:
                    st.error(f"오류: {_e2}")


# ──────────────────────────────────────────────────────────
# 파이프라인 실행 로직
# ──────────────────────────────────────────────────────────
if run_btn:
    log_queue = queue.Queue()
    logs = []

    def log(msg):
        log_queue.put(msg)

    def run_thread():
        import sys

        # stdout 리디렉션으로 print 캡처
        class QueueWriter:
            def write(self, text):
                if text.strip():
                    log_queue.put(text.rstrip())
            def flush(self):
                pass

        old_stdout = sys.stdout
        sys.stdout = QueueWriter()
        # grok_video 캐릭터 분석 캐시 초기화 (새 이미지 반영)
        try:
            import grok_video as _gv
            _gv._char_description_cache.clear()
        except Exception:
            pass

        try:
            os.environ["ANTHROPIC_API_KEY"] = anthropic_key
            os.environ["GROK_API_KEY"] = grok_key
            os.environ["ELEVENLABS_API_KEY"] = elevenlabs_key
            os.environ["ELEVENLABS_VOICE_ID"] = voice_id

            OUTPUT_DIR.mkdir(exist_ok=True)
            (OUTPUT_DIR / "video").mkdir(exist_ok=True)
            (OUTPUT_DIR / "audio").mkdir(exist_ok=True)

            # 언어 설정
            lang_map = {
                "한국어": {"name": "Korean", "words": "5~15단어", "instruction": "한국어 나레이션"},
                "English": {"name": "English", "words": "5~15 words", "instruction": "English narration"},
                "日本語": {"name": "Japanese", "words": "5～15語", "instruction": "日本語のナレーション"},
            }
            lang_cfg = lang_map[narration_lang]

            # --- 대본 생성 ---
            if run_claude:
                log_queue.put(f"📝 [1/4] Claude 대본 생성 중... ({narration_lang})")
                import importlib
                import claude_script
                importlib.reload(claude_script)

                import anthropic as ant
                import re

                client = ant.Anthropic(api_key=anthropic_key)
                system = (
                    "You are a professional Korean YouTube Shorts narrator and scriptwriter. "
                    "Your scripts read like one smooth, natural monologue — not a list of disconnected facts. "
                    "Return ONLY a pure JSON array. No explanation, no markdown, no code blocks."
                )
                user = f"""
주제: '{topic}'
영상 스타일: {style}
나레이션 언어: {lang_cfg['name']}
총 장면 수: {scene_count}개 (합산 약 60초)

━━━━━━━━━━━━━━━━━━━━━━━━
[STEP 1 — 먼저 전체 이야기를 설계하세요]

JSON을 쓰기 전에 머릿속에서 이렇게 완성하세요:
"(훅). 왜냐하면 (이유). 구체적으로는 (설명). 그 결과 (결과). 결론은 (마무리)."

이 흐름이 완성된 뒤에만 장면으로 나누세요.

━━━━━━━━━━━━━━━━━━━━━━━━
[STEP 2 — 절대 금지: 예고 후 방치]

아래는 가장 흔한 문맥 단절 패턴입니다. 절대 하지 마세요.

❌ 잘못된 예:
  장면2: "이유가 있습니다."
  장면3: "코어 근육이 2주 만에 34% 강해집니다."
  → '이유'를 예고해 놓고 전혀 다른 내용으로 넘어감. 시청자가 배신감을 느낌.

✅ 올바른 예:
  장면2: "이유가 있습니다."
  장면3: "처음 1주는 몸이 가장 힘든 시기이기 때문입니다."
  → 예고한 '이유'를 바로 설명함.

규칙: 장면 N에서 "이유", "비밀", "사실", "문제", "방법"을 언급했다면
      장면 N+1은 반드시 그것을 직접 설명해야 합니다. 다른 내용으로 넘어가는 것은 금지.

━━━━━━━━━━━━━━━━━━━━━━━━
[STEP 3 — 장면 구성 원칙]

장면 1          : 훅. 시청자가 끝까지 볼 이유를 첫 문장에 심어라.
장면 2~3        : 앞 장면의 궁금증을 심화. 아직 답 주지 말 것.
장면 4~{scene_count-2}  : 핵심 전개. 매 장면은 앞 장면의 직접적인 결과 또는 이유여야 함.
장면 {scene_count-1}    : 클라이맥스 또는 반전.
장면 {scene_count}      : 여운 있는 마무리.

━━━━━━━━━━━━━━━━━━━━━━━━
[문장 규칙]

- 한 장면 = 1~2문장, 15단어 이내
- 존댓말(합쇼체): ~입니다, ~했습니다, ~하세요
- 수치는 구체적으로. "많이" → "3배나"
- 같은 단어 두 장면 연속 사용 금지

━━━━━━━━━━━━━━━━━━━━━━━━
[STEP 4 — 출력 전 최종 검토]

모든 narration을 이어 읽고 아래를 확인하세요:
✓ 한 사람이 막힘 없이 말하는 것처럼 들리는가?
✓ "이유", "비밀", "방법" 등을 예고한 뒤 반드시 그 내용이 이어지는가?
✓ 갑자기 주제가 바뀌는 장면이 없는가?
검토 후 문제가 있으면 고치고 나서 JSON을 출력하세요.

━━━━━━━━━━━━━━━━━━━━━━━━
각 장면 JSON 키:
  "scene"            : 장면 번호 (1~{scene_count})
  "narration"        : {lang_cfg['instruction']} ({lang_cfg['words']})
  "duration_sec"     : 4~7
  "grok_video_prompt": 영어 영상 프롬프트 (9:16 vertical, {style.lower()} style, cinematic lighting)

출력: 순수 JSON 배열만
"""
                resp = client.messages.create(
                    model="claude-opus-4-6",
                    max_tokens=3000,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                raw = resp.content[0].text.strip()
                raw = re.sub(r"^```[a-z]*\n?", "", raw)
                raw = re.sub(r"\n?```$", "", raw)
                scenes = json.loads(raw)

                # CTA 장면 추가
                if use_cta and cta_text.strip():
                    cta_scene_num = len(scenes) + 1
                    scenes.append({
                        "scene": cta_scene_num,
                        "narration": cta_text.strip(),
                        "duration_sec": 4,
                        "grok_video_prompt": (
                            f"YouTube Shorts CTA outro scene, "
                            f"subscribe button animation with thumbs up and bell icon, "
                            f"bright warm colors, 9:16 vertical, {style.lower()} style, "
                            f"motivational uplifting atmosphere, dynamic camera"
                        ),
                    })
                    log_queue.put(f"   📣 CTA 장면 추가 (장면 {cta_scene_num})")

                log_queue.put(f"   ✅ 대본 {len(scenes)}장면 생성 완료")

                with open(OUTPUT_DIR / "script.json", "w", encoding="utf-8") as f:
                    json.dump(scenes, f, ensure_ascii=False, indent=2)
            else:
                # 이전 대본 사용
                with open(OUTPUT_DIR / "script.json", encoding="utf-8") as f:
                    scenes = json.load(f)
                log_queue.put("📝 [1/4] 기존 대본 사용")

            final_assets = []
            hero_img = str(Path(__file__).parent / "hero.jpg")

            for i, scene in enumerate(scenes):
                scene_num = scene.get("scene", i + 1)
                narration = scene["narration"]
                video_prompt = scene["grok_video_prompt"]
                log_queue.put(f"\n🎬 [장면 {scene_num}/{len(scenes)}] {narration[:40]}")

                audio_path, actual_duration = None, scene.get("duration_sec", 6.0)

                # --- 음성 생성 ---
                mp3_path = str(OUTPUT_DIR / "audio" / f"scene_{i:02d}.mp3")
                if run_tts:
                    if tts_provider.startswith("🆓"):
                        # Edge TTS (무료)
                        log_queue.put(f"  🎙️ [2/4] Edge TTS 생성 중... ({edge_voice})")
                        import asyncio, edge_tts as etts
                        rate_str = f"{edge_rate:+d}%"
                        pitch_str = f"{edge_pitch:+d}Hz"
                        communicate = etts.Communicate(
                            narration, edge_voice,
                            rate=rate_str, pitch=pitch_str
                        )
                        asyncio.run(communicate.save(mp3_path))
                    else:
                        # ElevenLabs
                        log_queue.put(f"  🎙️ [2/4] ElevenLabs 음성 생성 중...")
                        import requests as req
                        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
                        headers_tts = {
                            "xi-api-key": elevenlabs_key,
                            "Content-Type": "application/json",
                        }
                        payload_tts = {
                            "text": narration,
                            "model_id": tts_model,
                            "voice_settings": {
                                "stability": stability,
                                "similarity_boost": similarity_boost,
                                "style": voice_style,
                                "use_speaker_boost": speaker_boost,
                            },
                        }
                        r = req.post(url, headers=headers_tts, json=payload_tts, timeout=60)
                        r.raise_for_status()
                        with open(mp3_path, "wb") as f:
                            f.write(r.content)

                    from mutagen.mp3 import MP3
                    actual_duration = MP3(mp3_path).info.length
                    audio_path = mp3_path
                    log_queue.put(f"  ✅ 음성 완료 ({actual_duration:.1f}초)")
                else:
                    if Path(mp3_path).exists():
                        audio_path = mp3_path
                        from mutagen.mp3 import MP3
                        actual_duration = MP3(mp3_path).info.length
                    log_queue.put("  🎙️ [2/4] 기존 음성 사용")

                # --- 영상 생성 ---
                if run_video:
                    req_duration = actual_duration if auto_sync else 0
                    sync_label = f"오디오 {actual_duration:.1f}s 맞춤" if auto_sync else "기본 길이"
                    log_queue.put(f"  🎞️ [3/4] Grok 영상 생성 중... ({sync_label})")
                    import grok_video
                    importlib.reload(grok_video)
                    video_path = grok_video.generate_video(video_prompt, hero_img, i, style,
                                                           duration_sec=req_duration)
                else:
                    video_path = str(OUTPUT_DIR / "video" / f"scene_{i:02d}.mp4")
                    log_queue.put("  🎞️ [3/4] 기존 영상 사용")

                final_assets.append({
                    "video": video_path,
                    "audio": audio_path or "",
                    "duration": actual_duration,
                    "narration": narration,
                    "audio_offset": scene_offsets.get(i, global_audio_offset),
                })

            # --- 출력 ---
            valid_assets = [a for a in final_assets if a["audio"] and Path(a["audio"]).exists() and Path(a["video"]).exists()]

            if run_fcpxml:
                if valid_assets:
                    log_queue.put("\n[4/4] FCPXML 생성 중...")
                    import fcpxml_builder
                    importlib.reload(fcpxml_builder)
                    fcpxml_builder.build_fcpxml(valid_assets, str(OUTPUT_DIR / "shorts_project.fcpxml"))
                    log_queue.put("FCPXML 완료")

            elif output_format.startswith("📂"):
                if valid_assets:
                    log_queue.put("\n[4/4] CapCut 프로젝트 생성 중...")
                    import capcut_builder
                    importlib.reload(capcut_builder)
                    # SRT 자막 파일 생성
                    if auto_subtitle:
                        capcut_builder.generate_srt(
                            valid_assets,
                            str(OUTPUT_DIR / "subtitles.srt"),
                        )
                        log_queue.put("  💬 SRT 자막 파일 생성 완료")
                    draft_dir = capcut_builder.build_capcut_draft(
                        valid_assets, draft_name=topic[:30],
                        output_dir=str(OUTPUT_DIR / "capcut_draft"),
                        add_subtitles=auto_subtitle,
                        subtitle_color=subtitle_color,
                        subtitle_size=subtitle_size,
                        subtitle_y=subtitle_y,
                    )
                    # CapCut 설치 경로로 자동 복사 시도
                    try:
                        installed, exe = capcut_builder.install_to_capcut(draft_dir)
                        log_queue.put(f"CapCut 자동 설치 완료! 경로: {installed}")
                        if exe:
                            import subprocess as _sp
                            _sp.Popen([exe])
                            log_queue.put("CapCut 실행 완료. 드래프트 탭에서 확인하세요.")
                        else:
                            log_queue.put("CapCut 실행 파일 미발견 — CapCut을 직접 실행 후 드래프트에서 확인하세요.")
                    except Exception as _e:
                        log_queue.put(f"CapCut 설치 실패: {_e} — 결과물 탭에서 수동 복사하세요.")
                else:
                    log_queue.put("⚠️ 영상/음성 파일이 없어 출력 건너뜀")

            else:  # MP4 단일 파일
                if valid_assets:
                    # SRT 자막 파일 생성
                    if auto_subtitle:
                        import capcut_builder as _cb_srt
                        importlib.reload(_cb_srt)
                        _cb_srt.generate_srt(
                            valid_assets,
                            str(OUTPUT_DIR / "subtitles.srt"),
                        )
                        log_queue.put("  💬 SRT 자막 파일 생성 완료")
                    log_queue.put("\n[4/4] MP4 합치는 중...")
                    import merge_output
                    importlib.reload(merge_output)
                    merge_output.build_final_mp4(
                        valid_assets,
                        str(OUTPUT_DIR / "shorts_final.mp4"),
                        progress_callback=log_queue.put,
                    )
                else:
                    log_queue.put("⚠️ 영상/음성 파일이 없어 출력 건너뜀")

            log_queue.put("\n🎉 파이프라인 완료!")

        except Exception as e:
            log_queue.put(f"\n❌ 오류: {e}")
        finally:
            sys.stdout = old_stdout
            log_queue.put("__DONE__")

    t = threading.Thread(target=run_thread, daemon=True)
    t.start()

    log_text = []
    total_steps = scene_count * (int(run_tts) + int(run_video)) + int(run_claude) + int(run_fcpxml)
    step = 0

    while True:
        try:
            msg = log_queue.get(timeout=0.5)
            if msg == "__DONE__":
                break
            log_text.append(msg)
            log_area.code("\n".join(log_text), language=None)
            if any(kw in msg for kw in ["완료", "✅", "🎉"]):
                step += 1
                progress_bar.progress(min(step / max(total_steps, 1), 1.0))
        except queue.Empty:
            continue

    progress_bar.progress(1.0)
    st.success("✅ 파이프라인 완료! '결과물' 탭에서 확인하세요.")
    st.balloons()

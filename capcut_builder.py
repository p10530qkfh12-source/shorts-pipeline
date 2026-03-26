"""
CapCut 드래프트 폴더 생성기 (v8.3.0 호환)
CapCut 드래프트 경로: %LOCALAPPDATA%\\CapCut\\User Data\\Projects\\com.lveditor.draft\\
"""
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path


# ── 상수 ─────────────────────────────────────────────────────
CAPCUT_VERSION      = 360000          # CapCut 8.3.0 내부 버전
CAPCUT_NEW_VERSION  = "163.0.0"
CAPCUT_APP_VERSION  = "8.3.0"
CAPCUT_APP_ID       = 359289


# ── 유틸 ─────────────────────────────────────────────────────
def _uid() -> str:
    return str(uuid.uuid4()).upper()

def _us(seconds: float) -> int:
    """초 → 마이크로초"""
    return int(seconds * 1_000_000)

def _get_video_duration(video_path: str) -> float | None:
    """ffprobe로 영상 실제 길이(초) 측정."""
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        ffprobe = str(Path(ffmpeg_exe).parent / "ffprobe.exe")
        if not Path(ffprobe).exists():
            ffprobe = ffmpeg_exe.replace("ffmpeg.exe", "ffprobe.exe")
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", video_path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
        )
        val = result.stdout.decode().strip()
        return float(val) if val else None
    except Exception:
        return None


# ── 세그먼트 기본 필드 (CapCut 8.3.0 필수 필드 완전 호환) ─────
def _base_segment(seg_id: str, mat_id: str, src_dur: int, src_start: int,
                  tgt_dur: int, tgt_start: int, render_idx: int,
                  track_render_idx: int, track_attr: int) -> dict:
    return {
        "caption_info": None,
        "cartoon": False,
        "clip": {
            "alpha": 1.0,
            "flip": {"horizontal": False, "vertical": False},
            "rotation": 0.0,
            "scale": {"x": 1.0, "y": 1.0},
            "translation": {"x": 0.0, "y": 0.0},
        },
        "color_correct_alg_result": "",
        "common_keyframes": [],
        "desc": "",
        "digital_human_template_group_id": "",
        "enable_adjust": True,
        "enable_adjust_mask": False,
        "enable_color_adjust_pro": False,
        "enable_color_correct_adjust": False,
        "enable_color_curves": True,
        "enable_color_match_adjust": False,
        "enable_color_wheels": True,
        "enable_hsl": False,
        "enable_hsl_curves": False,
        "enable_lut": False,
        "enable_mask_shadow": False,
        "enable_mask_stroke": False,
        "enable_smart_color_adjust": False,
        "enable_video_mask": False,
        "extra_material_refs": [],
        "group_id": "",
        "hdr_settings": {"intensity": 1.0, "mode": 1, "nits": 1000},
        "id": seg_id,
        "intensifies_audio": False,
        "is_loop": False,
        "is_placeholder": False,
        "is_tone_modify": False,
        "keyframe_refs": [],
        "last_nonzero_volume": 1.0,
        "lyric_keyframes": None,
        "material_id": mat_id,
        "raw_segment_id": "",
        "render_index": render_idx,
        "render_timerange": {"duration": tgt_dur, "start": tgt_start},
        "responsive_layout": {
            "enable": False, "horizontal_pos_layout": 0,
            "size_layout": 0, "target_follow": "", "vertical_pos_layout": 0,
        },
        "reverse": False,
        "source": "material",
        "source_timerange": {"duration": src_dur, "start": src_start},
        "speed": 1.0,
        "state": 0,
        "target_timerange": {"duration": tgt_dur, "start": tgt_start},
        "template_id": "",
        "template_scene": "default",
        "track_attribute": track_attr,
        "track_render_index": track_render_idx,
        "uniform_scale": {"on": True, "value": 1.0},
        "visible": True,
        "volume": 1.0,
    }


# ── 비디오 머티리얼 ──────────────────────────────────────────
def _video_material(mat_id: str, path: str, name: str,
                    duration_us: int, now_us: int) -> dict:
    return {
        "aigc_history_id": "",
        "aigc_item_id": "",
        "aigc_type": "",
        "audio_fade": None,
        "beauty_body_auto_preset": None,
        "beauty_body_preset_id": "",
        "beauty_face_auto_preset": None,
        "beauty_face_auto_preset_infos": [],
        "beauty_face_preset_infos": [],
        "cartoon_path": "",
        "category_id": "",
        "category_name": "local",
        "check_flag": 63,
        "content_feature_info": None,
        "corner_pin": None,
        "crop": {
            "lower_left_x": 0.0, "lower_left_y": 1.0,
            "lower_right_x": 1.0, "lower_right_y": 1.0,
            "upper_left_x": 0.0, "upper_left_y": 0.0,
            "upper_right_x": 1.0, "upper_right_y": 0.0,
        },
        "crop_ratio": "free",
        "crop_scale": 1.0,
        "duration": duration_us,
        "extra_type_option": 0,
        "formula_id": "",
        "freeze": None,
        "has_audio": False,
        "has_sound_separated": False,
        "height": 1920,
        "id": mat_id,
        "intensifies_audio_path": "",
        "intensifies_path": "",
        "is_ai_generate_content": False,
        "is_copyright": False,
        "is_text_edit_overdub": False,
        "is_unified_beauty_mode": False,
        "live_photo_cover_path": "",
        "live_photo_timestamp": -1,
        "local_id": "",
        "local_material_from": "",
        "local_material_id": "",
        "material_id": "",
        "material_name": name,
        "material_url": "",
        "matting": {"flag": 0, "has_use_quick_brush": False,
                    "has_use_quick_eraser": False,
                    "interactiveTime": [], "path": "", "strokes": []},
        "media_path": "",
        "multi_camera_info": None,
        "object_locked": None,
        "origin_material_id": "",
        "path": path,
        "picture_from": "none",
        "picture_set_category_id": "",
        "picture_set_category_name": "",
        "request_id": "",
        "reverse_intensifies_path": "",
        "reverse_path": "",
        "smart_match_info": None,
        "smart_motion": None,
        "source": "none",
        "source_platform": 0,
        "stable": {"matrix_path": "", "stable_level": 0, "time_range": {"duration": 0, "start": 0}},
        "surface_trackings": [],
        "team_id": "",
        "type": "video",
        "unique_id": "",
        "video_algorithm": {"algorithms": [], "complement_frame_config": None,
                             "deflicker": None, "motion_blur_config": None,
                             "noise_reduction": None, "path": "",
                             "quality_enhance": None, "time_range": None},
        "video_mask_shadow": None,
        "video_mask_stroke": None,
        "width": 1080,
    }


# ── 오디오 머티리얼 ──────────────────────────────────────────
def _audio_material(mat_id: str, path: str, name: str,
                    duration_us: int, now_us: int) -> dict:
    return {
        "ai_music_enter_from": "",
        "ai_music_generate_scene": "",
        "ai_music_type": "",
        "aigc_history_id": "",
        "aigc_item_id": "",
        "app_id": 0,
        "category_id": "",
        "category_name": "local",
        "check_flag": 1,
        "cloned_model_type": "",
        "copyright_limit_type": "",
        "duration": duration_us,
        "effect_id": "",
        "formula_id": "",
        "id": mat_id,
        "intensifies_path": "",
        "is_ai_clone_tone": False,
        "is_ai_clone_tone_post": False,
        "is_text_edit_overdub": False,
        "is_ugc": False,
        "local_material_id": "",
        "lyric_type": 0,
        "mock_tone_speaker": "",
        "moyin_emotion": "",
        "music_id": "",
        "music_source": "",
        "name": name,
        "path": path,
        "pgc_id": "",
        "pgc_name": "",
        "query": "",
        "request_id": "",
        "resource_id": "",
        "search_id": "",
        "similiar_music_info": "",
        "sound_separate_type": 0,
        "source_from": "",
        "source_platform": 0,
        "team_id": "",
        "text_id": "",
        "third_resource_id": "",
        "tone_category_id": "",
        "tone_category_name": "",
        "tone_effect_id": "",
        "tone_effect_name": "",
        "tone_emotion_name_key": "",
        "tone_emotion_role": "",
        "tone_emotion_scale": 0,
        "tone_emotion_selection": 0,
        "tone_emotion_style": "",
        "tone_platform": "",
        "tone_second_category_id": "",
        "tone_second_category_name": "",
        "tone_speaker": "",
        "tone_type": 0,
        "tts_benefit_info": None,
        "tts_generate_scene": 0,
        "tts_task_id": "",
        "type": "extract_music",
        "unique_id": "",
        "video_id": "",
        "wave_points": [],
    }


# ── 자막(텍스트) 머티리얼 ─────────────────────────────────────
def _text_material(mat_id: str, text: str,
                   font_size: float = 8.0,
                   text_color: str = "#FFFFFF") -> dict:
    content = json.dumps({"styles": [], "text": text}, ensure_ascii=False)
    return {
        "add_type": 0,
        "alignment": 1,
        "background_alpha": 1.0,
        "background_color": "",
        "background_height": 0.14,
        "background_horizontal_offset": 0.0,
        "background_round_radius": 0,
        "background_style": 0,
        "background_vertical_offset": 0.0,
        "background_width": 0.82,
        "bold_width": 0.0,
        "border_alpha": 1.0,
        "border_color": "",
        "border_width": 0.08,
        "content": content,
        "fixed_height": -1.0,
        "fixed_width": -1.0,
        "font_category_id": "",
        "font_category_name": "",
        "font_id": "",
        "font_name": "",
        "font_path": "",
        "font_resource_id": "",
        "font_size": font_size,
        "font_source_platform": 0,
        "font_time_range": {"duration": 0, "start": 0},
        "font_title_infos": [],
        "group_id": "",
        "has_shadow": True,
        "id": mat_id,
        "inner_padding": -1.0,
        "is_rich_text": False,
        "italic_degree": 0,
        "ktv_color": "",
        "language": "",
        "layer_weight": 1,
        "letter_spacing": 0.0,
        "line_feed": 1,
        "line_max_width": 0.82,
        "line_spacing": 0.02,
        "multi_language_current": "none",
        "name": "",
        "original_size": [],
        "preset_category": "",
        "preset_category_id": "",
        "preset_has_set_alignment": False,
        "preset_id": "",
        "preset_index": 0,
        "preset_name": "",
        "recognize_task_id": "",
        "recognize_type": 0,
        "relevance_segment": [],
        "shadow_alpha": 0.9,
        "shadow_angle": -45.0,
        "shadow_color": "#000000",
        "shadow_point": {"x": 1.0, "y": -1.0},
        "shadow_smoothing": 0.0,
        "shape_clip_x": False,
        "shape_clip_y": False,
        "style_name": "",
        "sub_type": 0,
        "text_alpha": 1.0,
        "text_color": text_color,
        "text_curve": None,
        "text_preset_resource_id": "",
        "text_size": 30,
        "text_to_audio_ids": [],
        "tts_auto_update": False,
        "type": "text",
        "underline": False,
        "underline_offset": 0.22,
        "underline_width": 0.05,
        "use_effect_default_color": True,
        "words": {
            "end_time": 0,
            "start_time": 0,
            "use_default_content": True,
            "words": [],
        },
    }


def _text_segment(seg_id: str, mat_id: str, dur_us: int, start_us: int,
                  render_idx: int, track_render_idx: int,
                  position_y: float = 0.78) -> dict:
    seg = _base_segment(
        seg_id, mat_id,
        src_dur=dur_us, src_start=0,
        tgt_dur=dur_us, tgt_start=start_us,
        render_idx=render_idx, track_render_idx=track_render_idx, track_attr=0,
    )
    seg["clip"]["translation"]["y"] = position_y
    return seg


# ── 나레이션 → 한 줄씩 분리 ──────────────────────────────────
def _split_narration(text: str, max_chars: int = 12) -> list:
    """
    나레이션을 짧은 한 줄씩 분리 (빠른 자막 전환용).
    1단계: 구두점(.!?,)에서 분리
    2단계: 여전히 max_chars 초과 시 공백(어절) 기준으로 추가 분리
    """
    import re

    # 1단계: 구두점 뒤 분리
    parts = [c.strip() for c in re.split(r'(?<=[.!?,])\s*', text.strip())]

    result = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if len(part) <= max_chars:
            result.append(part)
        else:
            # 2단계: 어절(공백) 기준으로 max_chars 이하로 자르기
            words = part.split()
            line = ""
            for w in words:
                candidate = (line + " " + w).strip() if line else w
                if len(candidate) <= max_chars:
                    line = candidate
                else:
                    if line:
                        result.append(line)
                    line = w
            if line:
                result.append(line)

    return result or [text.strip()]


# ── SRT 자막 파일 생성 ────────────────────────────────────────
def _srt_timestamp(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds % 1) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def generate_srt(scenes: list, output_path: str) -> str:
    """
    scenes: [{"narration": str, "duration": float}, ...]
    구절 단위로 분리해 한 줄씩 SRT 생성.
    Returns: SRT 파일 경로
    """
    lines = []
    current = 0.0
    idx = 1
    for scene in scenes:
        dur = scene.get("duration", 5.0)
        narration = scene.get("narration", "")
        chunks = _split_narration(narration)
        total_chars = max(1, sum(len(c) for c in chunks))
        chunk_start = current

        for ci, chunk in enumerate(chunks):
            if ci < len(chunks) - 1:
                chunk_dur = dur * len(chunk) / total_chars
            else:
                chunk_dur = (current + dur) - chunk_start
            chunk_dur = max(chunk_dur, 0.3)

            lines.append(str(idx))
            lines.append(f"{_srt_timestamp(chunk_start)} --> {_srt_timestamp(chunk_start + chunk_dur)}")
            lines.append(chunk)
            lines.append("")
            idx += 1
            chunk_start += chunk_dur

        current += dur

    Path(output_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"SRT 자막 생성 완료: {output_path}")
    return output_path


# ── 메인 빌더 ────────────────────────────────────────────────
def build_capcut_draft(scenes: list, draft_name: str = "Shorts Pipeline",
                       output_dir: str = "output/capcut_draft",
                       add_subtitles: bool = True,
                       subtitle_color: str = "#FFFFFF",
                       subtitle_size: float = 8.0,
                       subtitle_y: float = 0.38) -> str:
    """
    scenes: [{"video": path, "audio": path, "duration": float,
               "narration": str, "audio_offset": float}, ...]
    add_subtitles: CapCut 텍스트 트랙으로 자막 자동 추가
    Returns: 드래프트 폴더 경로
    """
    draft_dir = Path(output_dir)
    if draft_dir.exists():
        shutil.rmtree(draft_dir)
    draft_dir.mkdir(parents=True)

    now_us   = int(time.time() * 1_000_000)
    draft_id = _uid()

    video_materials = []
    audio_materials = []
    text_materials  = []
    video_segments  = []
    audio_segments  = []
    text_segments   = []
    total_duration  = 0
    current_us      = 0

    for i, scene in enumerate(scenes):
        aud_dur = scene["duration"]
        vid_dur = _get_video_duration(scene["video"]) or aud_dur
        tl_dur  = aud_dur          # 타임라인 길이 = 오디오 기준

        aud_dur_us = _us(aud_dur)
        vid_dur_us = _us(vid_dur)
        tl_dur_us  = _us(tl_dur)
        offset_us  = _us(scene.get("audio_offset", 0.0))

        vid_path = str(Path(scene["video"]).resolve()).replace("\\", "/")
        aud_path = str(Path(scene["audio"]).resolve()).replace("\\", "/")

        vid_mat_id = _uid()
        aud_mat_id = _uid()
        vid_seg_id = _uid()
        aud_seg_id = _uid()

        video_materials.append(
            _video_material(vid_mat_id, vid_path,
                            f"scene_{i:02d}_video", vid_dur_us, now_us)
        )
        audio_materials.append(
            _audio_material(aud_mat_id, aud_path,
                            f"scene_{i:02d}_audio", aud_dur_us, now_us)
        )

        # 비디오 세그먼트 (attribute=1 필수)
        vseg = _base_segment(
            vid_seg_id, vid_mat_id,
            src_dur=vid_dur_us, src_start=0,
            tgt_dur=tl_dur_us,  tgt_start=current_us,
            render_idx=0, track_render_idx=i, track_attr=1,
        )
        video_segments.append(vseg)

        # 오디오 세그먼트
        aud_tgt_start = max(0, current_us + offset_us)
        aud_src_start = max(0, -offset_us)
        aseg = _base_segment(
            aud_seg_id, aud_mat_id,
            src_dur=aud_dur_us, src_start=aud_src_start,
            tgt_dur=aud_dur_us, tgt_start=aud_tgt_start,
            render_idx=0, track_render_idx=i, track_attr=0,
        )
        audio_segments.append(aseg)

        # 자막(텍스트) 세그먼트 — 구절 단위로 한 줄씩
        if add_subtitles:
            narration = scene.get("narration", "")
            if narration:
                chunks = _split_narration(narration)
                total_chars = max(1, sum(len(c) for c in chunks))
                chunk_start_us = current_us

                for ci, chunk in enumerate(chunks):
                    if ci < len(chunks) - 1:
                        chunk_dur_us = int(tl_dur_us * len(chunk) / total_chars)
                    else:
                        chunk_dur_us = (current_us + tl_dur_us) - chunk_start_us
                    chunk_dur_us = max(chunk_dur_us, _us(0.3))

                    txt_mat_id = _uid()
                    txt_seg_id = _uid()
                    text_materials.append(
                        _text_material(txt_mat_id, chunk,
                                       font_size=subtitle_size,
                                       text_color=subtitle_color)
                    )
                    text_segments.append(
                        _text_segment(txt_seg_id, txt_mat_id,
                                      dur_us=chunk_dur_us,
                                      start_us=chunk_start_us,
                                      render_idx=0,
                                      track_render_idx=len(text_segments),
                                      position_y=subtitle_y)
                    )
                    chunk_start_us += chunk_dur_us

        current_us    += tl_dur_us
        total_duration = current_us

    # ── draft_content.json ──────────────────────────────────
    draft_content = {
        "canvas_config": {
            "background": None,
            "height": 1920,
            "ratio": "portrait",
            "width": 1080,
        },
        "color_space": 0,
        "config": {
            "video_mute": False,
            "record_audio_last_index": 1,
            "extract_audio_last_index": 1,
            "original_sound_last_index": 1,
        },
        "cover": None,
        "create_time": 0,
        "draft_type": "video",
        "duration": total_duration,
        "extra_info": None,
        "fps": 30.0,
        "free_render_index_mode_on": False,
        "function_assistant_info": {
            "smart_rec_applied": False,
            "fixed_rec_applied": False,
            "auto_adjust": False,
            "auto_adjust_segid_list": [],
            "color_correct_applied": False,
        },
        "group_container": None,
        "id": draft_id,
        "is_drop_frame_timecode": False,
        "keyframe_graph_list": [],
        "keyframes": {
            "adjusts": [], "audios": [], "filters": [],
            "texts": [], "videos": [],
        },
        "last_modified_platform": {
            "app_id": CAPCUT_APP_ID,
            "app_source": "cc",
            "app_version": CAPCUT_APP_VERSION,
            "device_id": "",
            "hard_disk_id": "",
            "mac_address": "",
            "os": "windows",
            "os_version": "10.0.26200",
        },
        "lyrics_effects": [],
        "materials": {
            "ai_translates": [],
            "audio_balances": [],
            "audio_effects": [],
            "audio_fades": [],
            "audio_pannings": [],
            "audio_pitch_shifts": [],
            "audio_track_indexes": [],
            "audios": audio_materials,
            "beats": [],
            "canvases": [],
            "chromas": [],
            "color_curves": [],
            "common_mask": [],
            "digital_human_model_dressing": [],
            "digital_humans": [],
            "drafts": [],
            "effects": [],
            "filters": [],
            "flowers": [],
            "green_screens": [],
            "handwrites": [],
            "hsl": [],
            "hsl_curves": [],
            "images": [],
            "log_color_wheels": [],
            "loudnesses": [],
            "manual_beautys": [],
            "manual_deformations": [],
            "material_animations": [],
            "material_colors": [],
            "multi_language_refs": [],
            "placeholder_infos": [],
            "placeholders": [],
            "plugin_effects": [],
            "primary_color_wheels": [],
            "realtime_denoises": [],
            "shapes": [],
            "smart_crops": [],
            "smart_relights": [],
            "sound_channel_mappings": [],
            "speeds": [],
            "stickers": [],
            "tail_leaders": [],
            "text_templates": [],
            "texts": text_materials,
            "time_marks": [],
            "transitions": [],
            "video_effects": [],
            "video_radius": [],
            "video_shadows": [],
            "video_strokes": [],
            "video_trackings": [],
            "videos": video_materials,
            "vocal_beautifys": [],
            "vocal_separations": [],
        },
        "mutable_config": None,
        "name": draft_name,
        "new_version": CAPCUT_NEW_VERSION,
        "path": "",
        "platform": {
            "app_id": CAPCUT_APP_ID,
            "app_source": "cc",
            "app_version": CAPCUT_APP_VERSION,
            "device_id": "",
            "hard_disk_id": "",
            "mac_address": "",
            "os": "windows",
            "os_version": "10.0.26200",
        },
        "relationships": [],
        "render_index_track_mode_on": True,
        "retouch_cover": None,
        "smart_ads_info": {"page_from": "", "routine": "", "draft_url": ""},
        "source": "default",
        "static_cover_image_path": "",
        "time_marks": None,
        "tracks": [
            {
                "attribute": 1,        # 비디오 트랙은 반드시 1
                "flag": 0,
                "id": _uid(),
                "segments": video_segments,
                "type": "video",
            },
            {
                "attribute": 0,
                "flag": 0,
                "id": _uid(),
                "segments": audio_segments,
                "type": "audio",
            },
            *([{
                "attribute": 0,
                "flag": 0,
                "id": _uid(),
                "segments": text_segments,
                "type": "text",
            }] if add_subtitles and text_segments else []),
        ],
        "uneven_animation_template_info": {
            "composition": "", "content": "", "order": "",
            "sub_template_info_list": [],
        },
        "update_time": 0,
        "version": CAPCUT_VERSION,     # 정수 360000 (문자열 아님)
    }

    (draft_dir / "draft_content.json").write_text(
        json.dumps(draft_content, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (draft_dir / "draft_meta_info.json").write_text(
        json.dumps(
            _make_meta(draft_id, draft_name, draft_dir, draft_dir,
                       now_us, total_duration),
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )

    print(f"CapCut 드래프트 생성 완료: {draft_dir}")
    return str(draft_dir)


# ── draft_meta_info.json 생성 ────────────────────────────────
def _make_meta(draft_id: str, draft_name: str, draft_fold: Path,
               root_path: Path, now_us: int, total_duration: int) -> dict:
    return {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": "draft_cover.jpg",
        "draft_deeplink_url": "",
        "draft_enterprise_info": {
            "draft_enterprise_extra": "",
            "draft_enterprise_id": "",
            "draft_enterprise_name": "",
            "enterprise_material": [],
        },
        "draft_fold_path": str(draft_fold.resolve()).replace("\\", "/"),
        "draft_id": draft_id,
        "draft_is_ae_produce": False,
        "draft_is_ai_packaging_used": False,
        "draft_is_ai_shorts": False,
        "draft_is_ai_translate": False,
        "draft_is_article_video_draft": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_from_deeplink": "false",
        "draft_is_invisible": False,
        "draft_is_web_article_video": False,
        "draft_materials": [
            {"type": 0, "value": []}, {"type": 1, "value": []},
            {"type": 2, "value": []}, {"type": 3, "value": []},
            {"type": 6, "value": []}, {"type": 7, "value": []},
            {"type": 8, "value": []},
        ],
        "draft_materials_copied_info": [],
        "draft_name": draft_name,
        "draft_need_rename_folder": False,
        "draft_new_version": "",
        "draft_removable_storage_device": "",
        "draft_root_path": str(root_path.resolve()).replace("\\", "/"),
        "draft_segment_extra_info": [],
        "draft_timeline_materials_size_": 0,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": total_duration,
    }


# ── CapCut 경로 탐색 ─────────────────────────────────────────
def find_capcut_draft_dir() -> Path:
    local  = os.environ.get("LOCALAPPDATA", "")
    appdata = os.environ.get("APPDATA", "")
    candidates = [
        Path(local)  / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
        Path(local)  / "CapCut" / "user_data" / "projects" / "com.lveditor.draft",
        Path(appdata) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft",
    ]
    for p in candidates:
        if p.exists():
            return p
    default = candidates[0]
    default.mkdir(parents=True, exist_ok=True)
    return default


def find_capcut_exe() -> str | None:
    import glob
    local = os.environ.get("LOCALAPPDATA", "")
    patterns = [
        str(Path(local) / "CapCut" / "Apps" / "CapCut.exe"),
        str(Path(local) / "CapCut" / "Apps" / "**" / "CapCut.exe"),
        "C:\\Program Files\\CapCut\\CapCut.exe",
    ]
    for pattern in patterns:
        matches = glob.glob(pattern, recursive=True)
        if matches:
            return matches[0]
    return None


# ── root_meta_info.json 등록 ─────────────────────────────────
def _register_to_root_meta(capcut_drafts: Path, dst: Path,
                            draft_id: str, draft_name: str,
                            now_us: int, total_duration: int):
    root_meta_path = capcut_drafts / "root_meta_info.json"
    if root_meta_path.exists():
        try:
            root_meta = json.loads(root_meta_path.read_text(encoding="utf-8"))
        except Exception:
            root_meta = {"all_draft_store": []}
    else:
        root_meta = {"all_draft_store": []}

    dst_path_str = str(dst.resolve()).replace("\\", "/")
    root_meta["all_draft_store"] = [
        e for e in root_meta.get("all_draft_store", [])
        if e.get("draft_id") != draft_id
        and e.get("draft_fold_path") != dst_path_str
        and e.get("draft_name") != draft_name
    ]

    entry = {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": str(dst / "draft_cover.jpg").replace("\\", "/"),
        "draft_fold_path": str(dst.resolve()).replace("\\", "/"),
        "draft_id": draft_id,
        "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_invisible": False,
        "draft_is_web_article_video": False,
        "draft_json_file": str(dst / "draft_content.json").replace("\\", "/"),
        "draft_name": draft_name,
        "draft_new_version": "",
        "draft_root_path": str(capcut_drafts.resolve()).replace("\\", "/"),
        "draft_timeline_materials_size": 0,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "streaming_edit_draft_ready": True,
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": total_duration,
    }
    root_meta["all_draft_store"].insert(0, entry)
    root_meta_path.write_text(
        json.dumps(root_meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ── CapCut에 설치 ────────────────────────────────────────────
def install_to_capcut(draft_dir: str) -> tuple[str, str | None]:
    """
    드래프트를 CapCut 경로에 복사하고 root_meta_info.json 등록.
    Returns: (설치 경로, CapCut exe 경로 or None)
    """
    capcut_drafts = find_capcut_draft_dir()
    src = Path(draft_dir)
    dst = capcut_drafts / src.name

    if dst.exists():
        try:
            shutil.rmtree(dst)
        except PermissionError:
            raise PermissionError(
                "CapCut이 해당 드래프트를 열고 있습니다.\n"
                "CapCut을 완전히 닫은 뒤 다시 설치해주세요."
            )
    shutil.copytree(src, dst)

    # draft_meta_info.json 경로를 실제 설치 경로로 재작성
    meta_path = dst / "draft_meta_info.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        draft_id      = meta.get("draft_id", _uid())
        draft_name    = meta.get("draft_name", src.name)
        now_us        = meta.get("tm_draft_create", int(time.time() * 1_000_000))
        total_duration = meta.get("tm_duration", 0)
        meta["draft_fold_path"] = str(dst.resolve()).replace("\\", "/")
        meta["draft_root_path"] = str(capcut_drafts.resolve()).replace("\\", "/")
        meta_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        draft_id       = _uid()
        draft_name     = src.name
        now_us         = int(time.time() * 1_000_000)
        total_duration = 0

    # draft_content.json 내부 경로도 재작성
    content_path = dst / "draft_content.json"
    if content_path.exists():
        content = json.loads(content_path.read_text(encoding="utf-8"))
        content["path"] = str(dst.resolve()).replace("\\", "/")
        content_path.write_text(
            json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    _register_to_root_meta(
        capcut_drafts, dst, draft_id, draft_name, now_us, total_duration
    )

    exe = find_capcut_exe()
    return str(dst), exe

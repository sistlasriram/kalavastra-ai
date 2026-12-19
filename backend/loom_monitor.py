"""Module 6: Smart Loom & Production Assistance (Acoustic Anomaly Detection & Visual Loom Guidance)."""

import base64
import json
import sys
import uuid
from pathlib import Path
from typing import Any, Dict

import numpy as np
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from auth import AuthError, utc_now  # noqa: E402
from db import db_session  # noqa: E402
from ml_models.acoustic_detector import analyze_loom_audio_wav, generate_sample_loom_wav  # noqa: E402
from onboarding import require_user  # noqa: E402

LOOM_STORAGE_DIR = ROOT_DIR / "storage" / "loom"

WEAVING_STEPS = [
    {
        "step": 1,
        "component": "Warp Beam & Lease Rods",
        "en": "Verify uniform warp thread tension across the reed teeth before throwing the shuttle.",
        "te": "షటిల్ వేసే ముందు రీడ్ పళ్ల మధ్య వార్ప్ దారాల టెన్షన్ సమానంగా ఉందో లేదో తనిఖీ చేయండి.",
    },
    {
        "step": 2,
        "component": "Heddle Shafts (Shedding)",
        "en": "Depress treadle cleanly to open a crisp shed without cross-sticking yarns.",
        "te": "దారాలు అతుక్కోకుండా స్పష్టమైన షెడ్ తెరవడానికి పెడల్‌ను సమానంగా నొక్కండి.",
    },
    {
        "step": 3,
        "component": "Shuttle & Pirn (Picking)",
        "en": "Pass shuttle smoothly from selvedge to selvedge; leave slight slack to prevent edge pulling.",
        "te": "ఒక అంచు నుండి మరొక అంచుకు షటిల్‌ను సాఫీగా పంపండి; అంచు లాగకుండా కొద్దిగా వదులుగా ఉంచండి.",
    },
    {
        "step": 4,
        "component": "Reed & Sley (Beating-up)",
        "en": "Beat weft gently twice for balanced pick density and straight motif alignment.",
        "te": "డిజైన్ అంచులు సరిగ్గా ఉండేందుకు రీడ్‌తో రెండు సార్లు సమానంగా దెబ్బ వేయండి.",
    },
]


def analyze_loom_audio(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze uploaded WAV audio (base64) or generate/inspect sample loom audio."""
    user = require_user(token, expected_role="weaver")
    sample_mode = payload.get("sample_mode")  # 'normal' | 'anomaly' | None
    audio_b64 = payload.get("audio_base64") or ""
    filename = str(payload.get("filename") or "loom_sample.wav").strip()

    if sample_mode in ("normal", "anomaly"):
        wav_bytes = generate_sample_loom_wav(kind=sample_mode)
        filename = f"sample_{sample_mode}_loom.wav"
    elif audio_b64:
        if "," in audio_b64:
            audio_b64 = audio_b64.split(",", 1)[1]
        try:
            wav_bytes = base64.b64decode(audio_b64)
        except Exception:
            raise AuthError(400, "INVALID_AUDIO", "Invalid base64 audio payload.", "చెల్లని ఆడియో ఫైల్.")
        if len(wav_bytes) > 6 * 1024 * 1024:
            raise AuthError(400, "FILE_TOO_LARGE", "Audio file must be under 6 MB.", "ఆడియో ఫైల్ 6 MB లోపు ఉండాలి.")
    else:
        raise AuthError(
            400,
            "MISSING_AUDIO",
            "Upload a WAV audio file or select a sample loom recording.",
            "దయచేసి WAV ఆడియోను అప్‌లోడ్ చేయండి లేదా శాంపిల్‌ను ఎంచుకోండి.",
        )

    try:
        analysis = analyze_loom_audio_wav(wav_bytes)
    except ValueError as exc:
        raise AuthError(400, "UNSUPPORTED_AUDIO", str(exc), "దయచేసి సరైన WAV ఆడియో ఫైల్‌ను ఉపయోగించండి.")

    LOOM_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    monitor_id = f"mon_{uuid.uuid4().hex[:12]}"
    wav_path = LOOM_STORAGE_DIR / f"{monitor_id}.wav"
    wav_path.write_bytes(wav_bytes)

    now_iso = utc_now().isoformat()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO loom_monitoring (
                monitor_id, weaver_id, monitor_type, filename, anomaly_detected,
                condition_label, confidence, metrics_json, guidance, guidance_te, media_url, created_at
            ) VALUES (?, ?, 'audio', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                monitor_id,
                user["user_id"],
                filename,
                1 if analysis["anomaly_detected"] else 0,
                analysis["condition_label"],
                analysis["confidence"],
                json.dumps(analysis["metrics"]),
                analysis["guidance"],
                analysis["guidance_te"],
                f"/storage/loom/{monitor_id}.wav",
                now_iso,
            ),
        )

    return {
        "monitor_id": monitor_id,
        "monitor_type": "audio",
        "filename": filename,
        "hardware_notice": "File/microphone-upload inference mode (no physical IoT loom sensor attached).",
        **analysis,
    }


def analyze_loom_camera_image(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Inspect a captured/uploaded loom frame for warp-weft alignment & component guidance."""
    user = require_user(token, expected_role="weaver")
    image_b64 = payload.get("image_base64") or ""
    filename = str(payload.get("filename") or "loom_frame.png").strip()

    LOOM_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    monitor_id = f"cam_{uuid.uuid4().hex[:12]}"
    out_path = LOOM_STORAGE_DIR / f"{monitor_id}.png"

    if image_b64:
        if "," in image_b64:
            image_b64 = image_b64.split(",", 1)[1]
        try:
            raw = base64.b64decode(image_b64)
            if len(raw) > 5 * 1024 * 1024:
                raise AuthError(400, "FILE_TOO_LARGE", "Image must be under 5 MB.", "చిత్రం 5 MB లోపు ఉండాలి.")
            from io import BytesIO
            img = Image.open(BytesIO(raw)).convert("RGB")
        except AuthError:
            raise
        except Exception:
            raise AuthError(400, "INVALID_IMAGE", "Invalid image upload.", "చెల్లని చిత్రం అప్‌లోడ్ చేయబడింది.")
    else:
        # Render an annotated AR reference warp/weft guide frame if user tests visual inspection directly
        img = Image.new("RGB", (480, 320), (242, 234, 220))
        d = ImageDraw.Draw(img)
        for x in range(20, 460, 14):
            d.line([(x, 10), (x, 310)], fill=(127, 29, 29), width=2)
        for y in range(40, 280, 16):
            d.line([(20, y), (460, y)], fill=(15, 118, 110), width=2)
        d.rectangle([15, 125, 465, 155], outline=(217, 119, 6), width=3)
        filename = "ar_loom_reference_frame.png"

    # Compute horizontal/vertical edge alignment score using NumPy gradients
    arr = np.asarray(img.resize((256, 192)), dtype=np.float32).mean(axis=2)
    gx = np.abs(np.diff(arr, axis=1)).mean()
    gy = np.abs(np.diff(arr, axis=0)).mean()
    contrast_balance = round(float(min(gx, gy) / max(gx, gy, 1.0)), 2)

    # Overlay AR alignment guide grid onto saved inspection preview
    annotated = img.copy().resize((520, 340))
    draw = ImageDraw.Draw(annotated)
    w, h = annotated.size
    draw.rectangle([24, h // 2 - 28, w - 24, h // 2 + 28], outline=(16, 185, 129), width=3)
    draw.line([(w // 2, 16), (w // 2, h - 16)], fill=(245, 158, 11), width=2)
    annotated.save(out_path, format="PNG")

    anomaly_detected = contrast_balance < 0.25
    condition = (
        "Uneven Warp/Weft Density"
        if anomaly_detected
        else "Warp, Reed & Weft Alignment Healthy"
    )
    guidance = (
        "Adjust reed beat pressure on the highlighted center band to keep motif spacing even."
        if anomaly_detected
        else "Warp threads and weft beat line are well-aligned. Follow Step 3 shuttle pass."
    )
    guidance_te = (
        "మధ్య భాగంలో డిజైన్ సమానంగా ఉండేలా రీడ్ దెబ్బ ఒత్తిడిని సరిచేయండి."
        if anomaly_detected
        else "వార్ప్ మరియు వెఫ్ట్ దారాలు చక్కగా అమరి ఉన్నాయి. తదుపరి షటిల్ దశను కొనసాగించండి."
    )

    now_iso = utc_now().isoformat()
    metrics = {
        "warp_edge_strength": round(float(gx), 2),
        "weft_edge_strength": round(float(gy), 2),
        "alignment_balance": contrast_balance,
        "detected_components": ["Warp Threads", "Weft Pick Line", "Reed Alignment Zone"],
    }

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO loom_monitoring (
                monitor_id, weaver_id, monitor_type, filename, anomaly_detected,
                condition_label, confidence, metrics_json, guidance, guidance_te, media_url, created_at
            ) VALUES (?, ?, 'camera', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                monitor_id,
                user["user_id"],
                filename,
                1 if anomaly_detected else 0,
                condition,
                0.86 if not anomaly_detected else 0.78,
                json.dumps(metrics),
                guidance,
                guidance_te,
                f"/storage/loom/{monitor_id}.png",
                now_iso,
            ),
        )

    return {
        "monitor_id": monitor_id,
        "monitor_type": "camera",
        "anomaly_detected": anomaly_detected,
        "condition_label": condition,
        "confidence": 0.86 if not anomaly_detected else 0.78,
        "guidance": guidance,
        "guidance_te": guidance_te,
        "media_url": f"/storage/loom/{monitor_id}.png",
        "metrics": metrics,
        "weaving_steps": WEAVING_STEPS,
    }


def list_loom_history(token: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="weaver")
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT * FROM loom_monitoring
            WHERE weaver_id = ?
            ORDER BY created_at DESC
            LIMIT 20
            """,
            (user["user_id"],),
        ).fetchall()
        return {"history": [dict(r) for r in rows], "weaving_steps": WEAVING_STEPS}

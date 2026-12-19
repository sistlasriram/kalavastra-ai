"""Module 8: AI Virtual Fitting & Personalized Avatar Preview Generator."""

import json
import math
import uuid
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from auth import AuthError, utc_now
from db import db_session
from onboarding import require_user

BASE_DIR = Path(__file__).resolve().parent.parent
AVATAR_STORAGE_DIR = BASE_DIR / "storage" / "avatars"

LIMITATIONS_EN = (
    "Parametric virtual preview for visual colour/style exploration only; "
    "does not guarantee exact physical tailoring fit or fabric drape physics."
)
LIMITATIONS_TE = (
    "ఇది రంగు మరియు డిజైన్ అంచనా కోసం రూపొందించిన వర్చువల్ ప్రివ్యూ మాత్రమే; "
    "ఖచ్చితమైన శరీర ఫిట్ కోసం టైలర్ తుది కొలతలు అవసరం."
)


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    cleaned = (hex_color or "#0f766e").strip().lstrip("#")
    if len(cleaned) != 6:
        return (15, 118, 110)
    try:
        return tuple(int(cleaned[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (15, 118, 110)


def _validate_measurements(m: Dict[str, Any]) -> Dict[str, float]:
    try:
        height_cm = float(m.get("height_cm") or 165.0)
        chest_cm = float(m.get("chest_cm") or 92.0)
        waist_cm = float(m.get("waist_cm") or 78.0)
        hip_cm = float(m.get("hip_cm") or 98.0)
        shoulder_cm = float(m.get("shoulder_cm") or 40.0)
    except (TypeError, ValueError):
        raise AuthError(400, "INVALID_MEASUREMENTS", "Measurements must be numeric values in cm.", "కొలతలు సెంటీమీటర్ల సంఖ్యలలో ఉండాలి.")

    if not (110 <= height_cm <= 220 and 60 <= chest_cm <= 150 and 50 <= waist_cm <= 145 and 65 <= hip_cm <= 160):
        raise AuthError(
            400,
            "MEASUREMENTS_OUT_OF_RANGE",
            "Please enter realistic body measurements (Height 110-220cm, Chest 60-150cm).",
            "దయచేసి సరైన శరీర కొలతలు నమోదు చేయండి (ఎత్తు 110-220 సెం.మీ).",
        )

    return {
        "height_cm": height_cm,
        "chest_cm": chest_cm,
        "waist_cm": waist_cm,
        "hip_cm": hip_cm,
        "shoulder_cm": shoulder_cm,
    }


def _draw_pattern_onto_garment(
    tex: Image.Image,
    pattern_name: str,
    garment_rgb: Tuple[int, int, int],
    border_rgb: Tuple[int, int, int],
    zari_rgb: Tuple[int, int, int] = (242, 206, 120),
) -> None:
    """Paint authentic woven motifs across a fabric tile matching selected handloom pattern."""
    d = ImageDraw.Draw(tex)
    tw, th = tex.size
    pat = (pattern_name or "").lower()

    if "check" in pat or "mangalagiri" in pat:
        for x in range(0, tw, 24):
            d.line([(x, 0), (x, th)], fill=border_rgb if x % 48 == 0 else zari_rgb, width=2)
        for y in range(0, th, 24):
            d.line([(0, y), (tw, y)], fill=border_rgb if y % 48 == 0 else zari_rgb, width=1)
    elif "floral" in pat or "lotus" in pat or "kalamkari" in pat:
        for row_i, gy in enumerate(range(20, th, 44)):
            off = 22 if row_i % 2 else 0
            for gx in range(20 + off, tw, 44):
                for a in range(0, 360, 60):
                    rad = math.radians(a)
                    px, py = gx + int(8 * math.cos(rad)), gy + int(8 * math.sin(rad))
                    d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=zari_rgb)
                d.ellipse([gx - 3, gy - 3, gx + 3, gy + 3], fill=border_rgb)
    elif "peacock" in pat or "kanjeevaram" in pat:
        for row_i, gy in enumerate(range(22, th, 46)):
            off = 23 if row_i % 2 else 0
            for gx in range(22 + off, tw, 46):
                d.ellipse([gx - 8, gy - 6, gx + 8, gy + 7], fill=zari_rgb)
                d.ellipse([gx - 4, gy - 3, gx + 4, gy + 4], fill=border_rgb)
    elif "temple" in pat:
        for y in range(28, th, 56):
            d.line([(0, y), (tw, y)], fill=zari_rgb, width=1)
        for x in range(0, tw, 28):
            d.polygon([(x, th - 4), (x + 14, th - 26), (x + 28, th - 4)], fill=zari_rgb)
    else:
        # Pochampally Diamond Ikat
        for row_i, gy in enumerate(range(20, th, 40)):
            off = 20 if row_i % 2 else 0
            for gx in range(20 + off, tw, 40):
                d.polygon([(gx, gy - 10), (gx + 10, gy), (gx, gy + 10), (gx - 10, gy)], fill=zari_rgb)
                d.polygon([(gx, gy - 5), (gx + 5, gy), (gx, gy + 5), (gx - 5, gy)], fill=garment_rgb)


def _render_avatar_preview_png(
    avatar_id: str,
    measurements: Dict[str, float],
    garment_style: str,
    colour_hex: str,
    border_hex: str,
    pattern: str = "Pochampally Diamond Ikat",
) -> str:
    """Render a realistic 3D-lit cylindrical mannequin + patterned handloom drape PNG."""
    AVATAR_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = AVATAR_STORAGE_DIR / f"{avatar_id}.png"

    w, h = 480, 640
    # Warm atelier studio backdrop with subtle radial spotlight
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist2 = ((xx - w * 0.5) / (w * 0.68)) ** 2 + ((yy - h * 0.44) / (h * 0.62)) ** 2
    bg_lum = np.clip(1.0 - 0.24 * dist2, 0.70, 1.0)
    bg_arr = np.stack([244 * bg_lum, 238 * bg_lum, 228 * bg_lum], axis=-1).astype(np.uint8)
    bg_img = Image.fromarray(bg_arr, mode="RGB")

    cx = w // 2
    scale_h = measurements["height_cm"] / 165.0
    sh_w = int((measurements["shoulder_cm"] / 40.0) * 62)
    ch_w = int((measurements["chest_cm"] / 92.0) * 58)
    wa_w = int((measurements["waist_cm"] / 78.0) * 44)
    hp_w = int((measurements["hip_cm"] / 98.0) * 60)

    skin = (222, 174, 142)
    garment_rgb = _hex_to_rgb(colour_hex)
    border_rgb = _hex_to_rgb(border_hex)
    zari_rgb = (242, 206, 120)

    # Layer 1: Body silhouette mask & base colour
    fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(fg)

    top_y = max(42, int(74 - (scale_h - 1.0) * 34))
    shoulder_y = top_y + 78
    waist_y = shoulder_y + int(116 * scale_h)
    hip_y = waist_y + int(62 * scale_h)
    hem_y = min(h - 46, hip_y + int(190 * scale_h))

    # Ground shadow & dress-form pedestal reflection
    draw.ellipse([cx - 88, hem_y + 10, cx + 88, hem_y + 34], fill=(45, 30, 18, 42))

    # Sculpted Head, Neck, Arms & Legs
    draw.ellipse([cx - 25, top_y, cx + 25, top_y + 56], fill=skin + (255,))
    draw.rectangle([cx - 11, top_y + 52, cx + 11, top_y + 78], fill=skin + (255,))
    draw.line([(cx - sh_w, shoulder_y + 12), (cx - sh_w - 22, waist_y + 42)], fill=skin + (255,), width=18)
    draw.line([(cx + sh_w, shoulder_y + 12), (cx + sh_w + 22, waist_y + 42)], fill=skin + (255,), width=18)
    draw.rectangle([cx - 26, hip_y, cx - 8, hem_y + 16], fill=(42, 50, 64, 255))
    draw.rectangle([cx + 8, hip_y, cx + 26, hem_y + 16], fill=(42, 50, 64, 255))

    # Layer 2: Patterned Cloth Mask & Texture
    cloth = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c_draw = ImageDraw.Draw(cloth)
    tex_tile = Image.new("RGB", (w, h), garment_rgb)
    _draw_pattern_onto_garment(tex_tile, pattern, garment_rgb, border_rgb, zari_rgb)

    style_lower = garment_style.lower()
    if "saree" in style_lower or "lehenga" in style_lower:
        # Blouse + Draped Saree Skirt + Diagonal Pallu
        c_draw.polygon(
            [(cx - sh_w, shoulder_y), (cx + sh_w, shoulder_y), (cx + ch_w, shoulder_y + 52),
             (cx + wa_w, waist_y), (cx - wa_w, waist_y), (cx - ch_w, shoulder_y + 52)],
            fill=border_rgb + (255,),
        )
        skirt_poly = [(cx - wa_w, waist_y), (cx + wa_w, waist_y), (cx + hp_w + 34, hem_y), (cx - hp_w - 34, hem_y)]
        skirt_mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(skirt_mask).polygon(skirt_poly, fill=255)
        cloth.paste(tex_tile.convert("RGBA"), (0, 0), skirt_mask)
        # Contrast zari bottom & waist border
        c_draw.rectangle([cx - hp_w - 32, hem_y - 28, cx + hp_w + 32, hem_y], fill=border_rgb + (255,))
        c_draw.line([(cx - hp_w - 32, hem_y - 28), (cx + hp_w + 32, hem_y - 28)], fill=zari_rgb + (255,), width=3)
        # Diagonal pallu across torso
        pallu_poly = [(cx - sh_w + 4, shoulder_y), (cx - sh_w + 38, shoulder_y),
                      (cx + wa_w + 10, waist_y + 32), (cx + wa_w - 24, waist_y + 32)]
        pallu_mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(pallu_mask).polygon(pallu_poly, fill=255)
        cloth.paste(tex_tile.convert("RGBA"), (0, 0), pallu_mask)
        c_draw.line([(cx - sh_w + 4, shoulder_y), (cx + wa_w - 24, waist_y + 32)], fill=zari_rgb + (255,), width=3)
    else:
        # Tailored Kurta / Blouse / Gown
        if "blouse" in style_lower:
            bottom_y = waist_y + 12
            flare = 0
        elif "gown" in style_lower:
            bottom_y = hem_y - 12
            flare = 34
        else:
            bottom_y = hem_y - 44
            flare = 18

        garment_poly = [
            (cx - sh_w, shoulder_y),
            (cx + sh_w, shoulder_y),
            (cx + ch_w, shoulder_y + 52),
            (cx + wa_w, waist_y),
            (cx + hp_w + flare, bottom_y),
            (cx - hp_w - flare, bottom_y),
            (cx - wa_w, waist_y),
            (cx - ch_w, shoulder_y + 52),
        ]
        g_mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(g_mask).polygon(garment_poly, fill=255)
        cloth.paste(tex_tile.convert("RGBA"), (0, 0), g_mask)
        c_draw.rectangle([cx - 7, shoulder_y + 8, cx + 7, shoulder_y + 82], fill=border_rgb + (255,))
        c_draw.rectangle([cx - hp_w - flare + 2, bottom_y - 20, cx + hp_w + flare - 2, bottom_y], fill=border_rgb + (255,))
        c_draw.line([(cx - hp_w - flare + 2, bottom_y - 20), (cx + hp_w + flare - 2, bottom_y - 20)], fill=zari_rgb + (255,), width=2)

    combined = Image.alpha_composite(fg, cloth)

    # 3) Apply realistic 3D cylindrical volume + drape pleat shading onto figure alpha mask
    c_arr = np.asarray(combined, dtype=np.float32)
    alpha = c_arr[..., 3:4] / 255.0
    # Horizontal normalized coordinate relative to body radius gives 3D cylinder curvature
    norm_x = np.clip((xx - cx) / max(hp_w + 34.0, 50.0), -1.0, 1.0)
    cyl_z = np.sqrt(np.clip(1.0 - norm_x * norm_x * 0.85, 0.08, 1.0))
    # Subtle vertical pleat folds on lower garment
    pleats = np.where(yy > waist_y, 0.09 * np.sin((xx - cx) * 0.24), 0.0)
    # Key studio light from upper-left (-0.42, -0.2, 0.88)
    light = np.clip(0.54 + 0.52 * cyl_z - 0.22 * norm_x + pleats, 0.38, 1.18)
    spec = np.power(np.clip(cyl_z - 0.78, 0.0, 1.0) / 0.22, 2.0) * 20.0

    rgb = np.clip(c_arr[..., :3] * light[..., None] + spec[..., None], 0, 255)
    shaded_fg = Image.fromarray(np.concatenate([rgb.astype(np.uint8), c_arr[..., 3:4].astype(np.uint8)], axis=-1), mode="RGBA")
    shaded_fg = shaded_fg.filter(ImageFilter.SMOOTH_MORE)

    final_img = Image.alpha_composite(bg_img.convert("RGBA"), shaded_fg).convert("RGB")
    final_img.save(out_path, format="PNG", optimize=True)
    return f"/storage/avatars/{avatar_id}.png"


def generate_virtual_fitting(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Create a personalized avatar preview from customer measurements and garment selection."""
    user = require_user(token)
    measurements = _validate_measurements(payload.get("measurements") or payload)
    garment_style = str(payload.get("garment_style") or "Pochampally Silk Saree").strip()
    pattern = str(payload.get("pattern") or "Pochampally Diamond Ikat").strip()
    colour_hex = str(payload.get("colour_hex") or "#0f766e").strip()
    border_hex = str(payload.get("border_hex") or "#d97706").strip()

    avatar_id = f"avt_{uuid.uuid4().hex[:12]}"
    preview_url = _render_avatar_preview_png(
        avatar_id, measurements, garment_style, colour_hex, border_hex, pattern=pattern
    )
    now_iso = utc_now().isoformat()

    # Persist into customers measurements & avatars table (if user is customer)
    with db_session() as conn:
        if user["role"] == "customer":
            conn.execute(
                "UPDATE customers SET measurements = ? WHERE customer_id = ?",
                (json.dumps(measurements), user["user_id"]),
            )
            conn.execute(
                """
                INSERT INTO avatars (
                    avatar_id, customer_id, product_id, ai_design_id, garment_style,
                    colour_hex, measurements_json, preview_url, approved, limitations_note, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    avatar_id,
                    user["user_id"],
                    payload.get("product_id"),
                    payload.get("ai_design_id"),
                    garment_style,
                    colour_hex,
                    json.dumps(measurements),
                    preview_url,
                    LIMITATIONS_EN,
                    now_iso,
                ),
            )

    return {
        "avatar_id": avatar_id,
        "garment_style": garment_style,
        "pattern": pattern,
        "colour_hex": colour_hex,
        "border_hex": border_hex,
        "measurements": measurements,
        "preview_url": preview_url,
        "limitations_en": LIMITATIONS_EN,
        "limitations_te": LIMITATIONS_TE,
    }


def approve_avatar_preview(token: str, avatar_id: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM avatars WHERE avatar_id = ?", (avatar_id,)).fetchone()
        if not row or row["customer_id"] != user["user_id"]:
            raise AuthError(404, "AVATAR_NOT_FOUND", "Fitting preview not found.", "ఫిట్టింగ్ ప్రివ్యూ కనుగొనబడలేదు.")
        conn.execute("UPDATE avatars SET approved = 1 WHERE avatar_id = ?", (avatar_id,))
        return {
            "avatar_id": avatar_id,
            "approved": True,
            "message_en": "Virtual fitting design approved for order!",
            "message_te": "వర్చువల్ ఫిట్టింగ్ డిజైన్ ఆర్డర్ కోసం ఆమోదించబడింది!",
        }

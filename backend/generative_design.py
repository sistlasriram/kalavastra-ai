"""Module 4: AI Product & Textile Design Generation (Procedural Pillow Weaver + Optional External AI API)."""

import hashlib
import json
import math
import os
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from auth import AuthError, utc_now
from db import db_session
from onboarding import require_user

BASE_DIR = Path(__file__).resolve().parent.parent
DESIGN_STORAGE_DIR = BASE_DIR / "storage" / "designs"

COLOUR_HEX_MAP: Dict[str, Tuple[int, int, int]] = {
    "crimson": (169, 29, 58),
    "ruby": (155, 18, 52),
    "red": (185, 28, 28),
    "maroon": (127, 29, 29),
    "plum": (88, 28, 135),
    "purple": (107, 33, 168),
    "peacock teal": (15, 118, 110),
    "teal": (13, 148, 136),
    "sage": (62, 114, 96),
    "indigo": (49, 46, 129),
    "royal blue": (29, 78, 216),
    "sky blue": (56, 132, 196),
    "blue": (37, 99, 235),
    "emerald": (4, 120, 87),
    "green": (21, 128, 61),
    "olive": (77, 124, 15),
    "turmeric gold": (217, 119, 6),
    "gold": (212, 160, 23),
    "copper": (180, 83, 9),
    "silver": (196, 204, 214),
    "mustard": (202, 138, 4),
    "ivory": (245, 240, 225),
    "ecru": (234, 224, 200),
    "white": (248, 246, 240),
    "terracotta": (194, 65, 12),
    "orange": (217, 90, 22),
    "peach": (236, 150, 122),
    "rose": (190, 48, 92),
    "pink": (219, 39, 119),
    "magenta": (190, 24, 93),
    "charcoal": (55, 65, 81),
    "black": (31, 41, 55),
}


def _parse_design_attributes(prompt: str, overrides: Dict[str, Any]) -> Dict[str, str]:
    text = (prompt or "").lower()

    category = overrides.get("category") or "Saree"
    if not overrides.get("category"):
        if "dupatta" in text:
            category = "Dupatta"
        elif "stole" in text:
            category = "Stole"
        elif "kurta" in text or "fabric" in text or "shirt" in text:
            category = "Fabric"

    found_colours: List[str] = []
    if overrides.get("colour_palette"):
        found_colours = [c.strip() for c in str(overrides["colour_palette"]).split(",") if c.strip()]
    else:
        for name in COLOUR_HEX_MAP:
            if name in text and name.title() not in found_colours:
                found_colours.append(name.title())
        if not found_colours:
            found_colours = ["Crimson", "Turmeric Gold", "Peacock Teal"]

    motif = overrides.get("motif") or "Geometric Diamond Ikat"
    if not overrides.get("motif"):
        if "temple" in text:
            motif = "Temple Spire Motif"
        elif "floral" in text or "flower" in text or "lotus" in text:
            motif = "Floral Lotus Jaal"
        elif "peacock" in text:
            motif = "Peacock Feather Butti"
        elif "check" in text:
            motif = "Traditional Handloom Checks"
        elif "stripe" in text:
            motif = "Minimalist Woven Stripes"

    pattern = overrides.get("pattern") or ("Double Ikat Weave" if "ikat" in text else "Handloom Jacquard Weave")
    border_style = overrides.get("border_style") or ("Zari Temple Border" if "zari" in text or "gold" in text else "Contrast Woven Border")
    pallu_style = overrides.get("pallu_style") or "Rich Woven Stripe & Tassel Pallu"

    return {
        "category": category,
        "colour_palette": ", ".join(found_colours[:4]),
        "motif": motif,
        "pattern": pattern,
        "border_style": border_style,
        "pallu_style": pallu_style,
    }


def _hex_for_name(name: str, fallback: Tuple[int, int, int]) -> Tuple[int, int, int]:
    key = (name or "").strip().lower()
    for k, rgb in COLOUR_HEX_MAP.items():
        if k in key:
            return rgb
    return fallback


def _render_procedural_textile_png(design_id: str, prompt: str, attrs: Dict[str, str]) -> str:
    """
    Generate a realistic studio-lit draped handloom silk/cotton textile & tailored swatch PNG
    with fine warp/weft yarn slub grain, 3D pleated fabric fold shading, metallic zari sheen,
    and fold-conforming woven motifs.
    """
    DESIGN_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DESIGN_STORAGE_DIR / f"{design_id}.png"

    w, h = 880, 580
    colours = [c.strip() for c in attrs["colour_palette"].split(",") if c.strip()]
    body_rgb = _hex_for_name(colours[0] if colours else "crimson", (169, 29, 58))
    accent_rgb = _hex_for_name(colours[1] if len(colours) > 1 else "gold", (212, 160, 23))
    border_rgb = _hex_for_name(colours[2] if len(colours) > 2 else "indigo", (49, 46, 129))

    seed_val = int(hashlib.md5(f"{prompt}:{attrs['motif']}:{attrs['category']}".encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed_val)

    # 1) Base flat motif & border textile canvas (before 3D drape & weave lighting)
    base_img = Image.new("RGB", (w, h), body_rgb)
    draw = ImageDraw.Draw(base_img)

    # Rich top/bottom handloom contrast borders + metallic zari bands
    border_h = 78
    draw.rectangle([0, 0, w, border_h], fill=border_rgb)
    draw.rectangle([0, h - border_h, w, h], fill=border_rgb)

    # Inner piping & intricate temple spire zari borders
    draw.rectangle([0, border_h - 10, w, border_h], fill=accent_rgb)
    draw.rectangle([0, h - border_h, w, h - border_h + 10], fill=accent_rgb)
    draw.rectangle([0, border_h - 15, w, border_h - 12], fill=(248, 232, 178))
    draw.rectangle([0, h - border_h + 12, w, h - border_h + 15], fill=(248, 232, 178))

    step_t = 28
    for x in range(0, w, step_t):
        draw.polygon(
            [(x, border_h - 10), (x + step_t // 2, border_h - 38), (x + step_t, border_h - 10)],
            fill=accent_rgb,
        )
        draw.polygon(
            [(x + 4, border_h - 10), (x + step_t // 2, border_h - 26), (x + step_t - 4, border_h - 10)],
            fill=(248, 232, 178),
        )
        draw.polygon(
            [(x, h - border_h + 10), (x + step_t // 2, h - border_h + 38), (x + step_t, h - border_h + 10)],
            fill=accent_rgb,
        )
        draw.polygon(
            [(x + 4, h - border_h + 10), (x + step_t // 2, h - border_h + 26), (x + step_t - 4, h - border_h + 10)],
            fill=(248, 232, 178),
        )

    # Ornate Pallu / Zari Placket panel on the right
    pallu_x = int(w * 0.70)
    draw.rectangle([pallu_x, border_h, w, h - border_h], fill=border_rgb)
    for idx_s, stripe_x in enumerate(range(pallu_x + 8, w, 20)):
        col_s = (245, 220, 145) if idx_s % 2 == 0 else accent_rgb
        draw.rectangle([stripe_x, border_h, stripe_x + 5, h - border_h], fill=col_s)

    # Woven Butti / Ikat / Lotus Motifs embedded into body weave
    motif_lower = attrs["motif"].lower()
    cell = 58
    for row_i, gy in enumerate(range(border_h + 28, h - border_h - 28, cell)):
        x_offset = (cell // 2) if (row_i % 2 == 1) else 0
        for gx in range(36 + x_offset, pallu_x - 30, cell):
            cx, cy = gx + 12, gy + 12
            if "check" in motif_lower:
                draw.rectangle([cx - 16, cy - 16, cx + 16, cy + 16], outline=accent_rgb, width=2)
                draw.rectangle([cx - 10, cy - 10, cx + 10, cy + 10], outline=(245, 224, 165), width=1)
            elif "stripe" in motif_lower:
                draw.line([(cx - 14, border_h + 10), (cx - 14, h - border_h - 10)], fill=accent_rgb, width=2)
            elif "floral" in motif_lower or "lotus" in motif_lower:
                for angle_deg in range(0, 360, 45):
                    rad = math.radians(angle_deg + (seed_val % 15))
                    px = cx + int(11 * math.cos(rad))
                    py = cy + int(11 * math.sin(rad))
                    draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=accent_rgb)
                draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(252, 240, 195))
            elif "peacock" in motif_lower:
                draw.ellipse([cx - 11, cy - 8, cx + 11, cy + 10], fill=accent_rgb)
                draw.ellipse([cx - 6, cy - 4, cx + 6, cy + 5], fill=border_rgb)
                draw.ellipse([cx - 3, cy - 2, cx + 3, cy + 3], fill=(248, 232, 178))
            else:
                draw.polygon([(cx, cy - 15), (cx + 15, cy), (cx, cy + 15), (cx - 15, cy)], fill=accent_rgb)
                draw.polygon([(cx, cy - 8), (cx + 8, cy), (cx, cy + 8), (cx - 8, cy)], fill=body_rgb)
                draw.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=(250, 236, 185))

    # Tailored garment neckline / stitched pleat cue when category or prompt implies tailoring
    cat_lower = (attrs.get("category") or "").lower()
    p_lower = (prompt or "").lower()
    if any(k in cat_lower or k in p_lower for k in ("kurta", "blouse", "shirt", "fabric", "gown", "lehenga")):
        # Subtle tailored zari placket trim & stitched seam line on left drape
        draw.rectangle([92, border_h + 18, 122, h - border_h - 40], fill=border_rgb)
        draw.rectangle([96, border_h + 22, 118, h - border_h - 44], outline=(245, 220, 145), width=2)
        for by in range(border_h + 44, h - border_h - 60, 44):
            draw.ellipse([102, by - 5, 112, by + 5], fill=(248, 232, 178), outline=(120, 82, 20), width=1)

    # Soften motif edges slightly so thread weave merges naturally
    base_img = base_img.filter(ImageFilter.GaussianBlur(radius=0.45))
    arr = np.asarray(base_img, dtype=np.float32)

    # 2) Vectorized Handloom Warp/Weft Slub Grain (realistic silk & cotton thread micro-texture)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    warp_noise = rng.normal(0.0, 5.5, size=(1, w)).astype(np.float32)
    weft_noise = rng.normal(0.0, 5.5, size=(h, 1)).astype(np.float32)
    fine_grain = rng.normal(0.0, 3.2, size=(h, w)).astype(np.float32)
    weave_rib = 4.2 * np.sin(xx * 1.55) + 4.2 * np.cos(yy * 1.55) + warp_noise + weft_noise + fine_grain

    # 3) 3D Draped Silk Folds & Studio Lighting Normals (pleated cloth depth)
    phase = (seed_val % 100) * 0.03
    fold_height = (
        np.sin(xx * 0.026 + yy * 0.008 + phase) * 1.0
        + 0.45 * np.sin(xx * 0.058 - yy * 0.012 + phase * 1.7)
        + 0.30 * np.cos(yy * 0.019 + xx * 0.007)
    )
    # Approximate surface normal slope along light vector
    dx_slope = (
        0.026 * np.cos(xx * 0.026 + yy * 0.008 + phase) * 28.0
        + 0.058 * 0.45 * np.cos(xx * 0.058 - yy * 0.012 + phase * 1.7) * 28.0
    )
    dy_slope = (
        0.008 * np.cos(xx * 0.026 + yy * 0.008 + phase) * 28.0
        - 0.30 * 0.019 * np.sin(yy * 0.019 + xx * 0.007) * 28.0
    )

    # Warm directional studio light from upper-left
    diffuse = 0.84 + 0.24 * np.clip(0.55 * dx_slope + 0.35 * dy_slope + 0.35 * fold_height, -1.0, 1.0)
    # Soft studio vignette across the cloth
    vignette = 1.0 - 0.14 * (((xx - w * 0.44) / (w * 0.65)) ** 2 + ((yy - h * 0.48) / (h * 0.65)) ** 2)
    # Silk specular highlight on fold ridges + extra metallic shimmer in zari regions
    spec = np.power(np.clip(diffuse - 0.72, 0.0, 1.0) / 0.36, 2.2) * 26.0
    is_zari = (
        (yy < border_h + 2)
        | (yy > h - border_h - 2)
        | (xx > pallu_x - 2)
    ).astype(np.float32)
    zari_sheen = is_zari * np.power(np.clip(diffuse - 0.68, 0.0, 1.0) / 0.40, 1.6) * 22.0

    lit = arr * (diffuse * vignette)[..., None] + (weave_rib + spec + zari_sheen)[..., None]
    lit = np.clip(lit, 0, 255).astype(np.uint8)
    cloth_img = Image.fromarray(lit, mode="RGB")

    # 4) Present the draped cloth cleanly on a warm handloom studio surface with soft drop shadow
    studio = Image.new("RGB", (w, h), (242, 236, 224))
    # Subtle studio surface gradient
    s_arr = np.asarray(studio, dtype=np.float32)
    s_grad = (1.0 - 0.12 * (((xx - w * 0.5) / (w * 0.7)) ** 2 + ((yy - h * 0.5) / (h * 0.7)) ** 2))[..., None]
    studio = Image.fromarray(np.clip(s_arr * s_grad, 0, 255).astype(np.uint8), mode="RGB")

    margin_x, margin_y = 26, 22
    cw, ch = w - 2 * margin_x, h - 2 * margin_y
    cloth_resized = cloth_img.resize((cw, ch), Image.Resampling.LANCZOS)

    studio_rgba = studio.convert("RGBA")

    if "fabric" in cat_lower:
        # Stacked multi-fold tailor fabric bolt presentation (2 staggered folded layers)
        b1_box = [margin_x + 42, margin_y + 18, w - margin_x - 16, h - margin_y - 36]
        b2_box = [margin_x + 12, margin_y + 44, w - margin_x - 46, h - margin_y - 10]
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.rounded_rectangle([b1_box[0] + 8, b1_box[1] + 10, b1_box[2] + 8, b1_box[3] + 10], radius=12, fill=(45, 30, 18, 85))
        sd.rounded_rectangle([b2_box[0] + 8, b2_box[1] + 12, b2_box[2] + 8, b2_box[3] + 12], radius=12, fill=(45, 30, 18, 105))
        studio_rgba = Image.alpha_composite(studio_rgba, shadow.filter(ImageFilter.GaussianBlur(radius=10)))

        for bx in (b1_box, b2_box):
            bw, bh = bx[2] - bx[0], bx[3] - bx[1]
            sub = cloth_resized.resize((bw, bh), Image.Resampling.LANCZOS).convert("RGBA")
            msk = Image.new("L", (bw, bh), 0)
            ImageDraw.Draw(msk).rounded_rectangle([0, 0, bw, bh], radius=12, fill=255)
            studio_rgba.paste(sub, (bx[0], bx[1]), msk)
    elif "stole" in cat_lower:
        # Narrow folded handloom stole drape centered on wooden studio table with end fringes
        sx1, sy1, sx2, sy2 = int(w * 0.24), margin_y + 12, int(w * 0.76), h - margin_y - 26
        sw, sh = sx2 - sx1, sy2 - sy1
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle([sx1 + 8, sy1 + 12, sx2 + 8, sy2 + 12], radius=14, fill=(45, 30, 18, 95))
        studio_rgba = Image.alpha_composite(studio_rgba, shadow.filter(ImageFilter.GaussianBlur(radius=10)))
        sub = cloth_resized.resize((sw, sh), Image.Resampling.LANCZOS).convert("RGBA")
        msk = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(msk).rounded_rectangle([0, 0, sw, sh], radius=12, fill=255)
        studio_rgba.paste(sub, (sx1, sy1), msk)
        f_draw = ImageDraw.Draw(studio_rgba)
        for fx in range(sx1 + 14, sx2 - 10, 14):
            f_draw.line([(fx, sy2), (fx - 2, sy2 + 18)], fill=accent_rgb + (220,), width=3)
    elif "dupatta" in cat_lower:
        # Flowing dupatta drape with decorative bottom zari tassels
        dx1, dy1, dx2, dy2 = margin_x + 48, margin_y + 6, w - margin_x - 48, h - margin_y - 28
        dw, dh = dx2 - dx1, dy2 - dy1
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle([dx1 + 8, dy1 + 10, dx2 + 8, dy2 + 10], radius=14, fill=(45, 30, 18, 90))
        studio_rgba = Image.alpha_composite(studio_rgba, shadow.filter(ImageFilter.GaussianBlur(radius=10)))
        sub = cloth_resized.resize((dw, dh), Image.Resampling.LANCZOS).convert("RGBA")
        msk = Image.new("L", (dw, dh), 0)
        ImageDraw.Draw(msk).rounded_rectangle([0, 0, dw, dh], radius=14, fill=255)
        studio_rgba.paste(sub, (dx1, dy1), msk)
        f_draw = ImageDraw.Draw(studio_rgba)
        for fx in range(dx1 + 16, dx2 - 14, 18):
            f_draw.line([(fx, dy2), (fx, dy2 + 16)], fill=accent_rgb + (235,), width=3)
            f_draw.ellipse([fx - 3, dy2 + 13, fx + 3, dy2 + 19], fill=border_rgb + (245,))
    else:
        # Full draped handloom saree presentation
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(shadow)
        sh_draw.rounded_rectangle(
            [margin_x + 6, margin_y + 10, w - margin_x + 6, h - margin_y + 10],
            radius=14,
            fill=(48, 32, 20, 95),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=11))
        studio_rgba = Image.alpha_composite(studio_rgba, shadow)
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw, ch], radius=12, fill=255)
        studio_rgba.paste(cloth_resized.convert("RGBA"), (margin_x, margin_y), mask)

    studio_rgba.convert("RGB").save(out_path, format="PNG", optimize=True)
    return f"/storage/designs/{design_id}.png"


def _try_gemini_design_enhancement(prompt: str, attrs: Dict[str, str]) -> Optional[Dict[str, str]]:
    """Optional external LLM enrichment when GEMINI_API_KEY is configured."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                "Refine this Indian handloom textile design request into concise JSON with keys "
                                "motif, pattern, border_style, pallu_style, colour_palette: "
                                f"Prompt={prompt}; Initial={json.dumps(attrs)}"
                            )
                        }
                    ]
                }
            ]
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            start = raw_text.find("{")
            end = raw_text.rfind("}")
            if start >= 0 and end > start:
                parsed = json.loads(raw_text[start : end + 1])
                for k in ("motif", "pattern", "border_style", "pallu_style", "colour_palette"):
                    if parsed.get(k):
                        attrs[k] = str(parsed[k])
                return {"provider": "Gemini-2.0-Flash + Procedural-Weave-Renderer"}
    except Exception:
        return None
    return None


def generate_textile_design(token: str, payload: Dict[str, Any], persist: bool = True) -> Dict[str, Any]:
    """Generate a new textile design or regenerate/modify an existing design."""
    user = require_user(token)
    prompt = str(payload.get("prompt") or "").strip()
    parent_design_id = payload.get("parent_design_id")

    if len(prompt) < 4:
        raise AuthError(
            400,
            "INVALID_PROMPT",
            "Please describe the textile design you want to generate.",
            "దయచేసి మీరు కోరుకునే వస్త్ర డిజైన్‌ను వివరించండి.",
        )

    overrides = {
        k: payload.get(k)
        for k in ("category", "colour_palette", "motif", "pattern", "border_style", "pallu_style")
        if payload.get(k)
    }

    # If regenerating from a parent design, merge base context
    if parent_design_id and persist:
        with db_session() as conn:
            parent = conn.execute(
                "SELECT * FROM ai_generated_designs WHERE ai_design_id = ?",
                (parent_design_id,),
            ).fetchone()
            if parent:
                for k in ("category", "colour_palette", "motif", "pattern", "border_style", "pallu_style"):
                    if k not in overrides and k in parent.keys() and parent[k]:
                        overrides.setdefault(k, parent[k])

    attrs = _parse_design_attributes(prompt, overrides)
    ext = _try_gemini_design_enhancement(prompt, attrs)
    model_used = ext["provider"] if ext else "Realistic-Weave-Drape-Engine-v2"

    design_id = f"{'des' if persist else 'ephem'}_{uuid.uuid4().hex[:12]}"
    image_url = _render_procedural_textile_png(design_id, prompt, attrs)
    now_iso = utc_now().isoformat()

    metadata = {
        "external_llm_used": bool(ext),
        "limitations": "Visual textile concept generated for ideation; verify thread count and dye match on physical loom.",
    }
    if persist:
        metadata["prompt"] = prompt

    if not persist:
        return {
            "design": {
                "ai_design_id": design_id,
                "user_id": user["user_id"],
                "product_id": payload.get("product_id"),
                "category": attrs["category"],
                "pattern": attrs["pattern"],
                "motif": attrs["motif"],
                "border_style": attrs["border_style"],
                "pallu_style": attrs["pallu_style"],
                "colour_palette": attrs["colour_palette"],
                "model_used": model_used,
                "image_url": image_url,
                "status": "Ephemeral",
                "parent_design_id": None,
                "created_at": now_iso,
            },
            "message_en": "Textile design preview generated ephemerally without storing prompt.",
            "message_te": "ప్రాంప్ట్ సేవ్ చేయకుండా AI వస్త్ర ప్రివ్యూ రూపొందించబడింది.",
        }

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO ai_generated_designs (
                ai_design_id, user_id, product_id, prompt, category, pattern,
                motif, border_style, pallu_style, colour_palette,
                model_used, image_url, status, parent_design_id, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Draft', ?, ?, ?)
            """,
            (
                design_id,
                user["user_id"],
                payload.get("product_id"),
                prompt,
                attrs["category"],
                attrs["pattern"],
                attrs["motif"],
                attrs["border_style"],
                attrs["pallu_style"],
                attrs["colour_palette"],
                model_used,
                image_url,
                parent_design_id,
                json.dumps(metadata),
                now_iso,
            ),
        )
        row = conn.execute(
            "SELECT * FROM ai_generated_designs WHERE ai_design_id = ?", (design_id,)
        ).fetchone()
        return {
            "design": dict(row),
            "message_en": "Textile design generated successfully.",
            "message_te": "AI వస్త్ర డిజైన్ విజయవంతంగా రూపొందించబడింది.",
        }


def list_user_designs(token: str) -> Dict[str, Any]:
    user = require_user(token)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT * FROM ai_generated_designs
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 30
            """,
            (user["user_id"],),
        ).fetchall()
        return {"designs": [dict(r) for r in rows]}


def approve_design(token: str, design_id: str) -> Dict[str, Any]:
    user = require_user(token)
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM ai_generated_designs WHERE ai_design_id = ?", (design_id,)
        ).fetchone()
        if not row:
            raise AuthError(404, "DESIGN_NOT_FOUND", "Design not found.", "డిజైన్ కనుగొనబడలేదు.")
        if row["user_id"] != user["user_id"]:
            raise AuthError(403, "FORBIDDEN", "You can only approve your own designs.", "మీ స్వంత డిజైన్లను మాత్రమే ఆమోదించగలరు.")
        conn.execute(
            "UPDATE ai_generated_designs SET status = 'Approved' WHERE ai_design_id = ?",
            (design_id,),
        )
        updated = conn.execute(
            "SELECT * FROM ai_generated_designs WHERE ai_design_id = ?", (design_id,)
        ).fetchone()
        return {
            "design": dict(updated),
            "message_en": "Design marked as Approved for production/listing.",
            "message_te": "డిజైన్ ఉత్పత్తి కోసం ఆమోదించబడింది.",
        }

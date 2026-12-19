"""2D Shelf/Guillotine Fabric Cutting Layout Optimizer & Measurement-Driven Pattern Generator."""

from typing import Any, Dict, List, Optional


GARMENT_TEMPLATES: Dict[str, List[Dict[str, Any]]] = {
    "Kurta": [
        {"name": "Front Panel", "width_cm": 56, "height_cm": 105, "qty": 1, "role": "body"},
        {"name": "Back Panel", "width_cm": 56, "height_cm": 105, "qty": 1, "role": "body"},
        {"name": "Sleeve", "width_cm": 38, "height_cm": 58, "qty": 2, "role": "body"},
        {"name": "Collar & Placket", "width_cm": 44, "height_cm": 14, "qty": 1, "role": "border"},
    ],
    "Blouse": [
        {"name": "Front Bodice", "width_cm": 46, "height_cm": 40, "qty": 1, "role": "body"},
        {"name": "Back Bodice", "width_cm": 46, "height_cm": 40, "qty": 1, "role": "body"},
        {"name": "Sleeve", "width_cm": 34, "height_cm": 28, "qty": 2, "role": "body"},
        {"name": "Waistband / Patti", "width_cm": 42, "height_cm": 10, "qty": 2, "role": "border"},
    ],
    "Shirt": [
        {"name": "Back Panel", "width_cm": 58, "height_cm": 76, "qty": 1, "role": "body"},
        {"name": "Front Left", "width_cm": 31, "height_cm": 76, "qty": 1, "role": "body"},
        {"name": "Front Right", "width_cm": 31, "height_cm": 76, "qty": 1, "role": "body"},
        {"name": "Sleeve", "width_cm": 42, "height_cm": 62, "qty": 2, "role": "body"},
        {"name": "Collar & Cuffs", "width_cm": 44, "height_cm": 16, "qty": 2, "role": "border"},
    ],
    "Skirt": [
        {"name": "Front Panel", "width_cm": 74, "height_cm": 96, "qty": 1, "role": "body"},
        {"name": "Back Panel", "width_cm": 74, "height_cm": 96, "qty": 1, "role": "body"},
        {"name": "Waistband", "width_cm": 86, "height_cm": 12, "qty": 1, "role": "border"},
    ],
}


def normalize_garment_template(garment_type: str) -> str:
    g = (garment_type or "").lower()
    if "blouse" in g:
        return "Blouse"
    if "shirt" in g:
        return "Shirt"
    if "skirt" in g or "lehenga" in g or "gown" in g or "saree" in g:
        return "Skirt"
    return "Kurta"


def build_pieces_from_measurements(
    garment_type: str, measurements: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """Compute exact pattern piece dimensions (cm) from customer body measurements."""
    template_key = normalize_garment_template(garment_type)
    if not measurements:
        return [dict(p) for p in GARMENT_TEMPLATES[template_key]]

    h = float(measurements.get("height_cm") or 165.0)
    ch = float(measurements.get("chest_cm") or 92.0)
    wa = float(measurements.get("waist_cm") or 78.0)
    hp = float(measurements.get("hip_cm") or 98.0)
    sh = float(measurements.get("shoulder_cm") or 40.0)

    if template_key == "Blouse":
        bodice_w = round(max(36.0, ch / 2.0 + 4.0), 1)
        bodice_h = round(max(32.0, h * 0.235), 1)
        sleeve_w = round(max(28.0, sh * 0.85), 1)
        sleeve_h = round(max(20.0, h * 0.165), 1)
        patti_w = round(max(34.0, wa / 2.0 + 4.0), 1)
        return [
            {"name": "Front Bodice", "width_cm": bodice_w, "height_cm": bodice_h, "qty": 1, "role": "body"},
            {"name": "Back Bodice", "width_cm": bodice_w, "height_cm": bodice_h, "qty": 1, "role": "body"},
            {"name": "Sleeve", "width_cm": sleeve_w, "height_cm": sleeve_h, "qty": 2, "role": "body"},
            {"name": "Waistband / Patti", "width_cm": patti_w, "height_cm": 10.0, "qty": 2, "role": "border"},
        ]
    if template_key == "Shirt":
        back_w = round(max(44.0, max(ch, wa) / 2.0 + 8.0), 1)
        front_w = round(back_w / 2.0 + 2.5, 1)
        body_h = round(max(62.0, h * 0.455), 1)
        sleeve_w = round(max(34.0, sh * 1.02), 1)
        sleeve_h = round(max(50.0, h * 0.365), 1)
        return [
            {"name": "Back Panel", "width_cm": back_w, "height_cm": body_h, "qty": 1, "role": "body"},
            {"name": "Front Left", "width_cm": front_w, "height_cm": body_h, "qty": 1, "role": "body"},
            {"name": "Front Right", "width_cm": front_w, "height_cm": body_h, "qty": 1, "role": "body"},
            {"name": "Sleeve", "width_cm": sleeve_w, "height_cm": sleeve_h, "qty": 2, "role": "body"},
            {"name": "Collar & Cuffs", "width_cm": round(sh + 4.0, 1), "height_cm": 15.0, "qty": 2, "role": "border"},
        ]
    if template_key == "Skirt":
        panel_w = round(max(58.0, hp / 2.0 + 24.0), 1)
        panel_h = round(max(78.0, h * 0.565), 1)
        waist_w = round(max(64.0, wa + 8.0), 1)
        return [
            {"name": "Front Panel", "width_cm": panel_w, "height_cm": panel_h, "qty": 1, "role": "body"},
            {"name": "Back Panel", "width_cm": panel_w, "height_cm": panel_h, "qty": 1, "role": "body"},
            {"name": "Waistband", "width_cm": waist_w, "height_cm": 12.0, "qty": 1, "role": "border"},
        ]

    # Default: Kurta
    panel_w = round(max(46.0, max(ch, hp) / 2.0 + 7.0), 1)
    panel_h = round(max(86.0, h * 0.625), 1)
    sleeve_w = round(max(32.0, sh * 0.94), 1)
    sleeve_h = round(max(46.0, h * 0.345), 1)
    return [
        {"name": "Front Panel", "width_cm": panel_w, "height_cm": panel_h, "qty": 1, "role": "body"},
        {"name": "Back Panel", "width_cm": panel_w, "height_cm": panel_h, "qty": 1, "role": "body"},
        {"name": "Sleeve", "width_cm": sleeve_w, "height_cm": sleeve_h, "qty": 2, "role": "body"},
        {"name": "Collar & Placket", "width_cm": round(sh + 4.0, 1), "height_cm": 14.0, "qty": 1, "role": "border"},
    ]


def _shade_hex(hex_str: str, factor: float) -> str:
    cleaned = (hex_str or "#0f766e").strip().lstrip("#")
    if len(cleaned) != 6:
        return "#0f766e"
    try:
        r, g, b = (int(cleaned[i : i + 2], 16) for i in (0, 2, 4))
        r = max(0, min(255, int(r * factor)))
        g = max(0, min(255, int(g * factor)))
        b = max(0, min(255, int(b * factor)))
        return f"#{r:02x}{g:02x}{b:02x}"
    except ValueError:
        return "#0f766e"


def optimize_cutting_layout(
    fabric_width_cm: float,
    fabric_length_cm: float,
    garment_type: str = "Kurta",
    custom_pieces: List[Dict[str, Any]] | None = None,
    allow_rotation: bool = True,
    measurements: Optional[Dict[str, Any]] = None,
    colour_hex: str = "#0f766e",
    border_hex: str = "#d97706",
) -> Dict[str, Any]:
    """
    Pack measurement-derived garment pattern rectangles onto a fabric bolt (width x length in cm)
    using First-Fit Decreasing Height (FFDH) shelf heuristic and synchronized garment colours.
    """
    if fabric_width_cm <= 20 or fabric_length_cm <= 20:
        raise ValueError("Fabric width and length must both exceed 20 cm.")

    template_key = normalize_garment_template(garment_type)
    raw_pieces = custom_pieces if custom_pieces else build_pieces_from_measurements(template_key, measurements)

    body_main = colour_hex if (colour_hex or "").startswith("#") and len(colour_hex) == 7 else "#0f766e"
    body_alt = _shade_hex(body_main, 0.82)
    border_col = border_hex if (border_hex or "").startswith("#") and len(border_hex) == 7 else "#d97706"

    expanded: List[Dict[str, Any]] = []
    for idx, piece in enumerate(raw_pieces):
        pw = float(piece["width_cm"])
        ph = float(piece["height_cm"])
        qty = int(piece.get("qty", 1))
        role = piece.get("role", "body")
        if pw <= 0 or ph <= 0 or qty <= 0:
            raise ValueError(f"Invalid dimensions for piece {piece.get('name', idx + 1)}.")
        for copy_i in range(qty):
            label = piece["name"] if qty == 1 else f"{piece['name']} #{copy_i + 1}"
            if role == "border":
                p_color = border_col
            else:
                p_color = body_main if len(expanded) % 2 == 0 else body_alt
            expanded.append(
                {
                    "name": label,
                    "width_cm": pw,
                    "height_cm": ph,
                    "role": role,
                    "color": p_color,
                }
            )

    expanded.sort(key=lambda p: p["width_cm"] * p["height_cm"], reverse=True)

    shelves: List[Dict[str, float]] = []
    placements: List[Dict[str, Any]] = []
    unplaced: List[Dict[str, Any]] = []

    for piece in expanded:
        w, h = piece["width_cm"], piece["height_cm"]
        orientations = [(w, h, False)]
        if allow_rotation and w != h:
            orientations.append((h, w, True))
        orientations.sort(key=lambda o: (o[1], o[0]))

        placed_flag = False
        for shelf in shelves:
            for ow, oh, rotated in orientations:
                if oh <= shelf["height"] and shelf["used_x"] + ow <= fabric_width_cm:
                    placements.append(
                        {
                            "name": piece["name"],
                            "x_cm": round(shelf["used_x"], 1),
                            "y_cm": round(shelf["y"], 1),
                            "width_cm": round(ow, 1),
                            "height_cm": round(oh, 1),
                            "rotated": rotated,
                            "role": piece["role"],
                            "color": piece["color"],
                        }
                    )
                    shelf["used_x"] += ow
                    placed_flag = True
                    break
            if placed_flag:
                break

        if not placed_flag:
            next_y = sum(s["height"] for s in shelves)
            for ow, oh, rotated in orientations:
                if ow <= fabric_width_cm and next_y + oh <= fabric_length_cm:
                    shelves.append({"y": next_y, "height": oh, "used_x": ow})
                    placements.append(
                        {
                            "name": piece["name"],
                            "x_cm": 0.0,
                            "y_cm": round(next_y, 1),
                            "width_cm": round(ow, 1),
                            "height_cm": round(oh, 1),
                            "rotated": rotated,
                            "role": piece["role"],
                            "color": piece["color"],
                        }
                    )
                    placed_flag = True
                    break

        if not placed_flag:
            unplaced.append({"name": piece["name"], "width_cm": w, "height_cm": h})

    total_fabric_area = fabric_width_cm * fabric_length_cm
    placed_area = sum(p["width_cm"] * p["height_cm"] for p in placements)
    used_length_cm = round(sum(s["height"] for s in shelves), 1)
    utilization_pct = round((placed_area / total_fabric_area) * 100.0, 2)
    waste_pct = round(max(0.0, 100.0 - utilization_pct), 2)

    svg = _render_cutting_svg(fabric_width_cm, fabric_length_cm, placements, body_main, border_col)

    return {
        "garment_type": garment_type,
        "template_key": template_key,
        "fabric_width_cm": fabric_width_cm,
        "fabric_length_cm": fabric_length_cm,
        "used_length_cm": used_length_cm,
        "placed_count": len(placements),
        "total_pieces": len(expanded),
        "unplaced_pieces": unplaced,
        "utilization_pct": utilization_pct,
        "waste_pct": waste_pct,
        "colour_hex": body_main,
        "border_hex": border_col,
        "measurements_used": measurements or {},
        "pieces_used": raw_pieces,
        "placements": placements,
        "svg_preview": svg,
    }


def _render_cutting_svg(
    fabric_w: float,
    fabric_h: float,
    placements: List[Dict[str, Any]],
    body_hex: str,
    border_hex: str,
) -> str:
    view_w = 480.0
    scale = (view_w - 40.0) / max(fabric_w, 1.0)
    rect_w = fabric_w * scale
    rect_h = fabric_h * scale
    view_h = rect_h + 44.0

    rects = []
    for p in placements:
        rx = 20.0 + p["x_cm"] * scale
        ry = 22.0 + p["y_cm"] * scale
        rw = p["width_cm"] * scale
        rh = p["height_cm"] * scale
        rot_tag = " (R)" if p["rotated"] else ""
        rects.append(
            f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" '
            f'fill="{p["color"]}" fill-opacity="0.88" stroke="#ffffff" stroke-width="1.5" rx="3" />'
            f'<text x="{rx + rw / 2:.1f}" y="{ry + rh / 2:.1f}" fill="#ffffff" '
            f'font-size="8.5" font-weight="700" text-anchor="middle" dominant-baseline="middle">'
            f'{p["name"]} ({p["width_cm"]:.0f}×{p["height_cm"]:.0f}){rot_tag}</text>'
        )

    return (
        f'<svg viewBox="0 0 {view_w:.0f} {view_h:.0f}" xmlns="http://www.w3.org/2000/svg">'
        f'<rect x="20" y="22" width="{rect_w:.1f}" height="{rect_h:.1f}" '
        f'fill="{body_hex}" fill-opacity="0.09" stroke="{border_hex}" stroke-width="2.5" stroke-dasharray="6 3" rx="4" />'
        f'<text x="20" y="14" font-size="10" font-weight="700" fill="#1e293b">'
        f'Fabric Roll: {fabric_w:.0f}cm × {fabric_h:.0f}cm (Main: {body_hex}, Border: {border_hex})</text>'
        + "".join(rects)
        + "</svg>"
    )

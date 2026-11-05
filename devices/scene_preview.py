import math

from django.utils.html import format_html, format_html_join

IN_ARROW_LENGTH_PX = 40


def in_arrow(line_points: list[list[float]], frame: dict) -> tuple[float, float, float, float]:
    """Arrow from the line's middle towards the side a track crosses to count as "in" (edge compute_crossing_arrows)."""
    (start_x, start_y), (end_x, end_y) = line_points
    width, height = frame["width"], frame["height"]
    dx_px, dy_px = (end_x - start_x) * width, (end_y - start_y) * height
    length_px = max(math.hypot(dx_px, dy_px), 1.0)
    middle_x, middle_y = (start_x + end_x) / 2, (start_y + end_y) / 2
    arrow_end_x = middle_x + -dy_px / length_px * IN_ARROW_LENGTH_PX / width
    arrow_end_y = middle_y + dx_px / length_px * IN_ARROW_LENGTH_PX / height
    return middle_x, middle_y, arrow_end_x, arrow_end_y


def render_zone_shape(zone_definition: dict, frame: dict) -> str:
    points_text = " ".join(f"{x:.4f},{y:.4f}" for x, y in zone_definition["geometry"])
    if zone_definition["type"] == "polygon":
        return format_html('<polygon points="{}" class="zone-shape"/>', points_text)
    arrow_start_x, arrow_start_y, arrow_end_x, arrow_end_y = in_arrow(zone_definition["geometry"], frame)
    return format_html(
        '<polyline points="{}" class="zone-shape"/><line x1="{}" y1="{}" x2="{}" y2="{}" class="in-arrow"/>',
        points_text,
        f"{arrow_start_x:.4f}",
        f"{arrow_start_y:.4f}",
        f"{arrow_end_x:.4f}",
        f"{arrow_end_y:.4f}",
    )


def render_scene_preview(snapshot_url: str, zone_set) -> str:
    zone_shapes = format_html_join("", "{}", ((render_zone_shape(zone, zone_set.frame),) for zone in zone_set.zones))
    zone_names = format_html_join(", ", "{}", ((zone["name"],) for zone in zone_set.zones))
    return format_html(
        '<div style="position:relative;max-width:960px">'
        '<img src="{}" style="width:100%;display:block" alt="latest snapshot">'
        '<svg viewBox="0 0 1 1" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%">'
        "<style>.zone-shape{{fill:rgba(255,200,0,.15);stroke:#ffc800;stroke-width:3;vector-effect:non-scaling-stroke}}"
        ".in-arrow{{stroke:#00d060;stroke-width:3;vector-effect:non-scaling-stroke}}</style>{}</svg></div>"
        "<p>zones: {} (green: in direction)</p>",
        snapshot_url,
        zone_shapes,
        zone_names,
    )

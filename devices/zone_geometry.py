import math

Point = list[float]

LARGE_MOVEMENT = 0.1
LARGE_TURN_DEGREES = 45
FLIPPED_TURN_DEGREES = 135
LARGE_AREA_CHANGE = 0.1


def distance(first_point: Point, second_point: Point) -> float:
    return math.dist(first_point, second_point)


def line_endpoint_movement(old_line: list[Point], new_line: list[Point]) -> float:
    (old_start, old_end), (new_start, new_end) = old_line, new_line
    same_direction_movement = max(distance(old_start, new_start), distance(old_end, new_end))
    swapped_movement = max(distance(old_start, new_end), distance(old_end, new_start))
    return min(same_direction_movement, swapped_movement)


def pixel_direction(line: list[Point], frame: dict) -> tuple[float, float]:
    (start_x, start_y), (end_x, end_y) = line
    return (end_x - start_x) * frame["width"], (end_y - start_y) * frame["height"]


def line_direction_turn_degrees(old_line: list[Point], new_line: list[Point], frame: dict) -> float:
    old_dx, old_dy = pixel_direction(old_line, frame)
    new_dx, new_dy = pixel_direction(new_line, frame)
    turn_radians = math.atan2(old_dx * new_dy - old_dy * new_dx, old_dx * new_dx + old_dy * new_dy)
    return abs(math.degrees(turn_radians))


def polygon_centroid(polygon: list[Point]) -> tuple[float, float]:
    return sum(x for x, _ in polygon) / len(polygon), sum(y for _, y in polygon) / len(polygon)


def polygon_area(polygon: list[Point]) -> float:
    shifted_polygon = polygon[1:] + polygon[:1]
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(polygon, shifted_polygon, strict=True))) / 2


def classify_line_change(old_line: list[Point], new_line: list[Point], frame: dict) -> str:
    turn_degrees = line_direction_turn_degrees(old_line, new_line, frame)
    if turn_degrees > FLIPPED_TURN_DEGREES:
        return "flipped"
    if line_endpoint_movement(old_line, new_line) >= LARGE_MOVEMENT or turn_degrees >= LARGE_TURN_DEGREES:
        return "moved_a_lot"
    return "moved"


def classify_polygon_change(old_polygon: list[Point], new_polygon: list[Point]) -> str:
    old_area, new_area = polygon_area(old_polygon), polygon_area(new_polygon)
    has_area_changed_a_lot = old_area == 0 or abs(new_area - old_area) / old_area > LARGE_AREA_CHANGE
    has_centroid_moved_a_lot = distance(polygon_centroid(old_polygon), polygon_centroid(new_polygon)) >= LARGE_MOVEMENT
    return "moved_a_lot" if has_area_changed_a_lot or has_centroid_moved_a_lot else "moved"


def classify_geometry_change(
    zone_type: str, old_geometry: list[Point], new_geometry: list[Point], frame: dict
) -> str | None:
    if old_geometry == new_geometry:
        return None
    if zone_type == "line":
        return classify_line_change(old_geometry, new_geometry, frame)
    return classify_polygon_change(old_geometry, new_geometry)

import pytest

from devices.zone_geometry import (
    classify_geometry_change,
    line_direction_turn_degrees,
    line_endpoint_movement,
    polygon_area,
    polygon_centroid,
)

FRAME = {"width": 1280, "height": 720}
HORIZONTAL_LINE = [[0.2, 0.5], [0.8, 0.5]]


@pytest.mark.spec("ZONE-GEO-1")
def test_flipped_line_has_no_endpoint_movement():
    assert line_endpoint_movement(HORIZONTAL_LINE, [[0.8, 0.5], [0.2, 0.5]]) == 0


@pytest.mark.spec("ZONE-GEO-1")
def test_endpoint_movement_is_the_larger_endpoint_distance():
    assert line_endpoint_movement(HORIZONTAL_LINE, [[0.2, 0.5], [0.8, 0.8]]) == pytest.approx(0.3)


@pytest.mark.spec("ZONE-GEO-2")
def test_direction_turn_is_measured_in_pixels():
    diagonal_in_normalized_units = [[0.0, 0.0], [0.1, 0.1]]

    turn_degrees = line_direction_turn_degrees([[0.0, 0.0], [0.1, 0.0]], diagonal_in_normalized_units, FRAME)

    assert turn_degrees == pytest.approx(29.36, abs=0.01)


@pytest.mark.spec("ZONE-GEO-2")
def test_reversed_line_turned_180_degrees():
    assert line_direction_turn_degrees(HORIZONTAL_LINE, [[0.8, 0.5], [0.2, 0.5]], FRAME) == pytest.approx(180)


@pytest.mark.spec("ZONE-GEO-3")
def test_polygon_centroid_and_area():
    square = [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3], [0.1, 0.3]]

    assert polygon_centroid(square) == pytest.approx((0.2, 0.2))
    assert polygon_area(square) == pytest.approx(0.04)


@pytest.mark.spec("ZONE-CHG-1")
def test_identical_geometry_is_no_change():
    assert classify_geometry_change("line", HORIZONTAL_LINE, HORIZONTAL_LINE, FRAME) is None


@pytest.mark.spec("ZONE-CHG-1")
def test_small_line_shift_is_moved():
    assert classify_geometry_change("line", HORIZONTAL_LINE, [[0.22, 0.52], [0.82, 0.52]], FRAME) == "moved"


@pytest.mark.spec("ZONE-CHG-2")
def test_large_line_shift_is_moved_a_lot():
    assert classify_geometry_change("line", HORIZONTAL_LINE, [[0.2, 0.65], [0.8, 0.65]], FRAME) == "moved_a_lot"


@pytest.mark.spec("ZONE-CHG-2")
def test_line_turned_ninety_degrees_is_moved_a_lot():
    vertical_line = [[0.5, 0.45], [0.5, 0.55]]

    assert classify_geometry_change("line", [[0.45, 0.5], [0.55, 0.5]], vertical_line, FRAME) == "moved_a_lot"


@pytest.mark.spec("ZONE-CHG-3")
def test_line_drawn_the_other_way_is_flipped():
    assert classify_geometry_change("line", HORIZONTAL_LINE, [[0.8, 0.5], [0.2, 0.5]], FRAME) == "flipped"


@pytest.mark.spec("ZONE-CHG-2")
def test_polygon_grown_by_more_than_ten_percent_is_moved_a_lot():
    square = [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3], [0.1, 0.3]]
    bigger_square = [[0.09, 0.09], [0.31, 0.09], [0.31, 0.31], [0.09, 0.31]]

    assert classify_geometry_change("polygon", square, bigger_square, FRAME) == "moved_a_lot"


@pytest.mark.spec("ZONE-CHG-1")
def test_polygon_with_one_vertex_nudged_is_moved():
    square = [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3], [0.1, 0.3]]
    nudged_square = [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3], [0.1, 0.302]]

    assert classify_geometry_change("polygon", square, nudged_square, FRAME) == "moved"

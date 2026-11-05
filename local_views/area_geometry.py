def is_point_in_area(lon: float, lat: float, area: dict) -> bool:
    """Ray casting over the outer ring of a GeoJSON polygon; points on the left or bottom edge count as inside."""
    outer_ring = area["coordinates"][0]
    is_inside = False
    for (start_lon, start_lat), (end_lon, end_lat) in zip(outer_ring, outer_ring[1:], strict=False):
        if (start_lat > lat) != (end_lat > lat):
            crossing_lon = start_lon + (lat - start_lat) * (end_lon - start_lon) / (end_lat - start_lat)
            if lon < crossing_lon:
                is_inside = not is_inside
    return is_inside

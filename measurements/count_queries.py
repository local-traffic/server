from collections import defaultdict
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from devices.models import CountingPoint, ZoneChange
from measurements.models import CountBucket

WINDOW_S = 300
STEP_SECONDS = {"5m": 300, "1h": 3600, "1d": 86400}
LOCAL_DAY_ZONE = ZoneInfo("Europe/Prague")


def floor_to_seconds(moment: datetime, step_s: int) -> datetime:
    return datetime.fromtimestamp(moment.timestamp() // step_s * step_s, tz=UTC)


def local_midnight(moment: datetime) -> datetime:
    local_moment = moment.astimezone(LOCAL_DAY_ZONE)
    return local_moment.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def step_start_of(moment: datetime, step_name: str) -> datetime:
    return local_midnight(moment) if step_name == "1d" else floor_to_seconds(moment, STEP_SECONDS[step_name])


def next_step_start(step_start: datetime, step_name: str) -> datetime:
    if step_name != "1d":
        return step_start + timedelta(seconds=STEP_SECONDS[step_name])
    return local_midnight(step_start.astimezone(LOCAL_DAY_ZONE) + timedelta(hours=26))


def list_step_starts(range_start: datetime, range_end: datetime, step_name: str) -> list[datetime]:
    step_starts, step_start = [], step_start_of(range_start, step_name)
    while step_start < range_end:
        step_starts.append(step_start)
        step_start = next_step_start(step_start, step_name)
    return step_starts


def add_counts(summed_counts: dict, added_counts: dict) -> None:
    for count_key, class_counts in added_counts.items():
        summed_class_counts = summed_counts.setdefault(count_key, {})
        for class_name, vehicle_count in class_counts.items():
            summed_class_counts[class_name] = summed_class_counts.get(class_name, 0) + vehicle_count


def sum_windows(bucket_rows) -> dict[datetime, dict]:
    """Buckets of one counting point per window; zones sharing a window (rename mid-window) are added up."""
    windows: dict[datetime, dict] = {}
    for bucket_row in bucket_rows:
        window = windows.setdefault(bucket_row["start"], {"counts": {}, "observed_s": 0})
        add_counts(window["counts"], bucket_row["counts"])
        window["observed_s"] = min(WINDOW_S, window["observed_s"] + bucket_row["observed_s"])
    return windows


def counting_point_windows(counting_point_ids, range_start: datetime, range_end: datetime) -> dict[int, dict]:
    bucket_rows = CountBucket.objects.filter(
        zone__counting_point_id__in=counting_point_ids, start__gte=range_start, start__lt=range_end
    ).values("zone__counting_point_id", "start", "counts", "observed_s")
    rows_by_point = defaultdict(list)
    for bucket_row in bucket_rows:
        rows_by_point[bucket_row["zone__counting_point_id"]].append(bucket_row)
    return {point_id: sum_windows(point_rows) for point_id, point_rows in rows_by_point.items()}


def sum_into_steps(windows: dict[datetime, dict], step_starts: list[datetime], step_name: str) -> list[dict]:
    steps = {step_start: {"start": step_start, "counts": {}, "observed_s": 0} for step_start in step_starts}
    for window_start, window in windows.items():
        step = steps.get(step_start_of(window_start, step_name))
        if step is not None:
            add_counts(step["counts"], window["counts"])
            step["observed_s"] += window["observed_s"]
    return list(steps.values())


def counting_point_steps(counting_point: CountingPoint, range_start: datetime, range_end: datetime, step_name: str):
    step_starts = list_step_starts(range_start, range_end, step_name)
    query_start = step_starts[0] if step_starts else range_start
    windows = counting_point_windows([counting_point.id], query_start, range_end).get(counting_point.id, {})
    return sum_into_steps(windows, step_starts, step_name)


def counting_point_changes(counting_point: CountingPoint, range_start: datetime, range_end: datetime) -> list[dict]:
    zone_changes = ZoneChange.objects.filter(
        zone__counting_point=counting_point,
        zone_set_activation__active_from__gte=range_start,
        zone_set_activation__active_from__lt=range_end,
    ).order_by("zone_set_activation__active_from", "id")
    return [{"at": change.zone_set_activation.active_from, "kind": change.kind} for change in zone_changes]


def total_per_key(counts: dict) -> dict[str, int]:
    return {count_key: sum(class_counts.values()) for count_key, class_counts in counts.items()}


def sparkline_window(window_start: datetime, point_windows: dict[datetime, dict]) -> dict:
    window = point_windows.get(window_start, {"counts": {}, "observed_s": 0})
    return {"start": window_start, "totals": total_per_key(window["counts"]), "observed_s": window["observed_s"]}


def sparklines(counting_point_ids: list[int], now: datetime, window_count: int) -> dict[int, list[dict]]:
    range_end = floor_to_seconds(now, WINDOW_S)
    range_start = range_end - timedelta(seconds=WINDOW_S * window_count)
    window_starts = [range_start + timedelta(seconds=WINDOW_S * index) for index in range(window_count)]
    windows_by_point = counting_point_windows(counting_point_ids, range_start, range_end)
    return {
        point_id: [sparkline_window(window_start, windows_by_point.get(point_id, {})) for window_start in window_starts]
        for point_id in counting_point_ids
    }


def add_histogram(summed_bins: list[int], added_bins: list[int]) -> None:
    summed_bins.extend([0] * (len(added_bins) - len(summed_bins)))
    for bin_index, vehicle_count in enumerate(added_bins):
        summed_bins[bin_index] += vehicle_count


def sum_histograms(bucket_histograms) -> dict[str, list[int]]:
    """Histograms of many buckets summed over buckets and classes, per count key; None (not measured) is skipped."""
    summed_histograms: dict[str, list[int]] = {}
    for bucket_histogram in bucket_histograms:
        for count_key, class_histograms in (bucket_histogram or {}).items():
            for class_bins in class_histograms.values():
                add_histogram(summed_histograms.setdefault(count_key, []), class_bins)
    return summed_histograms


def counting_point_distributions(counting_point: CountingPoint, range_start: datetime, range_end: datetime) -> dict:
    bucket_rows = CountBucket.objects.filter(
        zone__counting_point=counting_point, start__gte=range_start, start__lt=range_end
    ).values("speed_histogram", "noise_histogram")
    return {
        "speeds": sum_histograms(bucket_row["speed_histogram"] for bucket_row in bucket_rows),
        "noise_levels": sum_histograms(bucket_row["noise_histogram"] for bucket_row in bucket_rows),
    }

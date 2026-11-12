"""A simulated edge camera that reports over HTTP like a real device: pairs with a code, sends its zones, then
5-minute buckets of sinus-shaped traffic with random speeds and noise levels (report/1.1, RPT-BKT-10).

    uv run python -m tests.synthetic_camera --server http://127.0.0.1:8000 --pairing_code K7M4-Q2XP --keep_reporting
"""

import argparse
import json
import math
import random
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta

from tests.device_signing import SimulatedDeviceKey
from tests.report_bodies import DEFAULT_FRAME, hash_zone_set, line_zone

SYNTHETIC_FORMAT = "report/1.1"
SOFTWARE = {"version": "synthetic-0.1", "commit": "synthetic"}
ZONE_NAME = "Synthetic Crossing"
WINDOW = timedelta(minutes=5)
MAX_BUCKETS_PER_REQUEST = 288
SPEED_BIN_KMH = 5
NOISE_BIN_DB = 5
MAX_SPEED_BINS = 40
MAX_NOISE_BINS = 30
SEND_DELAY = timedelta(seconds=5)

# (mean, spread) per direction and class; bicycles are slow and quiet
SPEED_KMH = {"car": (47.0, 8.0), "bicycle": (19.0, 4.0)}
NOISE_DB = {"car": (67.0, 3.0), "bicycle": (52.0, 3.0)}
OUT_DIRECTION_PHASE = math.pi / 3


def format_utc(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def latest_complete_window(now: datetime) -> datetime:
    window_start = now.replace(minute=now.minute - now.minute % 5, second=0, microsecond=0)
    return window_start - WINDOW


def traffic_rate(window_start: datetime, phase: float) -> float:
    """Vehicles per 5 minutes: a 90-minute wave on top of a daily wave, so both the 6 hours and the Week view move."""
    hours = window_start.timestamp() / 3600
    return 14 + 8 * math.sin(2 * math.pi * hours / 1.5 + phase) + 5 * math.sin(2 * math.pi * hours / 24 + phase)


def vehicle_numbers(window_start: datetime, phase: float, random_source: random.Random) -> dict[str, int]:
    cars = max(0, round(traffic_rate(window_start, phase) + random_source.gauss(0, 2)))
    bicycles = max(0, round(cars / 6 + random_source.gauss(0, 1)))
    return {"car": cars, "bicycle": bicycles}


def histogram_of(measured_values: list[float], bin_width: float, max_bins: int) -> list[int]:
    histogram_bins = [0] * max_bins
    for measured_value in measured_values:
        histogram_bins[min(max(int(measured_value // bin_width), 0), max_bins - 1)] += 1
    while histogram_bins and histogram_bins[-1] == 0:
        histogram_bins.pop()
    return histogram_bins


def measured_histograms(vehicle_class: str, vehicle_count: int, random_source: random.Random) -> tuple[list, list]:
    speeds = [random_source.gauss(*SPEED_KMH[vehicle_class]) for _ in range(vehicle_count)]
    noise_mean, noise_spread = NOISE_DB[vehicle_class]
    noise_levels = [
        random_source.gauss(noise_mean + 0.2 * (speed - SPEED_KMH[vehicle_class][0]), noise_spread) for speed in speeds
    ]
    return histogram_of(speeds, SPEED_BIN_KMH, MAX_SPEED_BINS), histogram_of(noise_levels, NOISE_BIN_DB, MAX_NOISE_BINS)


def synthetic_bucket(zones_hash: str, window_start: datetime, random_source: random.Random) -> dict:
    bucket = {
        "zone_name": ZONE_NAME,
        "zone_set_hash": zones_hash,
        "start": format_utc(window_start),
        "duration_s": 300,
        "observed_s": 300,
        "counts": {},
        "speed_histogram": {},
        "noise_histogram": {},
    }
    for direction, phase in (("in", 0.0), ("out", OUT_DIRECTION_PHASE)):
        class_numbers = vehicle_numbers(window_start, phase, random_source)
        bucket["counts"][direction] = class_numbers
        for vehicle_class, vehicle_count in class_numbers.items():
            speed_bins, noise_bins = measured_histograms(vehicle_class, vehicle_count, random_source)
            bucket["speed_histogram"].setdefault(direction, {})[vehicle_class] = speed_bins
            bucket["noise_histogram"].setdefault(direction, {})[vehicle_class] = noise_bins
    return bucket


class SyntheticCamera:
    def __init__(self, server_url: str, seed: int = 7):
        self.server_url = server_url.rstrip("/")
        self.device_key = SimulatedDeviceKey()
        self.device_id: str | None = None
        self.zones = [line_zone(ZONE_NAME, geometry=((0.15, 0.6), (0.85, 0.55)), trigger_classes=["car", "bicycle"])]
        self.zones_hash = hash_zone_set(self.zones, DEFAULT_FRAME)
        self.random_source = random.Random(seed)

    def post_report(self, endpoint: str, report_fields: dict) -> dict:
        report_body = {
            "format": SYNTHETIC_FORMAT,
            "sent_at": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "software": SOFTWARE,
            "clock": {"is_ntp_synced": True},
        } | report_fields
        body_bytes = json.dumps(report_body).encode()
        signed_headers = {"Content-Type": "application/json", "X-Signature": self.device_key.sign_base64(body_bytes)}
        if self.device_id:
            signed_headers["X-Device-Id"] = self.device_id
        report_request = urllib.request.Request(
            f"{self.server_url}/api/report/v1/{endpoint}", data=body_bytes, headers=signed_headers, method="POST"
        )
        try:
            with urllib.request.urlopen(report_request, timeout=30) as server_response:
                return json.loads(server_response.read())
        except urllib.error.HTTPError as rejection:
            raise RuntimeError(f"{endpoint}: {rejection.code} {rejection.read().decode()}") from rejection

    def pair(self, pairing_code: str) -> str:
        pairing_answer = self.post_report(
            "pair", {"pairing_code": pairing_code, "public_key": self.device_key.public_key_base64}
        )
        self.device_id = pairing_answer["device_id"]
        return self.device_id

    def send_zones(self, active_from: datetime) -> None:
        self.post_report(
            "zones",
            {
                "device_id": self.device_id,
                "zone_set_hash": self.zones_hash,
                "active_from": format_utc(active_from),
                "frame": DEFAULT_FRAME,
                "zones": self.zones,
            },
        )

    def send_windows(self, window_starts: list[datetime]) -> int:
        accepted_buckets = 0
        for chunk_start in range(0, len(window_starts), MAX_BUCKETS_PER_REQUEST):
            buckets = [
                synthetic_bucket(self.zones_hash, window_start, self.random_source)
                for window_start in window_starts[chunk_start : chunk_start + MAX_BUCKETS_PER_REQUEST]
            ]
            accepted_buckets += self.post_report("buckets", {"device_id": self.device_id, "buckets": buckets})[
                "accepted"
            ]
        return accepted_buckets

    def report_history(self, hours_back: float, now: datetime) -> int:
        """Zones active since the first window, then every complete window up to now."""
        latest_window = latest_complete_window(now)
        window_count = int(timedelta(hours=hours_back) / WINDOW)
        window_starts = [latest_window - WINDOW * index for index in reversed(range(window_count))]
        self.send_zones(window_starts[0])
        return self.send_windows(window_starts)

    def keep_reporting(self) -> None:
        while True:
            next_window_end = latest_complete_window(datetime.now(UTC)) + 2 * WINDOW
            time.sleep(max(0.0, (next_window_end + SEND_DELAY - datetime.now(UTC)).total_seconds()))
            window_start = next_window_end - WINDOW
            print(f"{format_utc(window_start)}: accepted {self.send_windows([window_start])}", flush=True)


def main() -> None:
    argument_parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    argument_parser.add_argument("--server", default="http://127.0.0.1:8000")
    argument_parser.add_argument("--pairing_code", required=True, help="code from 'Add device' on the website")
    argument_parser.add_argument("--hours_back", type=float, default=24.0, help="history to send right away")
    argument_parser.add_argument("--keep_reporting", action="store_true", help="then send a bucket every 5 minutes")
    arguments = argument_parser.parse_args()

    synthetic_camera = SyntheticCamera(arguments.server)
    print(f"paired as {synthetic_camera.pair(arguments.pairing_code)}")
    accepted_buckets = synthetic_camera.report_history(arguments.hours_back, datetime.now(UTC))
    print(
        f"history: {accepted_buckets} buckets accepted; statistics: {arguments.server}/d/{synthetic_camera.device_id}"
    )
    if arguments.keep_reporting:
        synthetic_camera.keep_reporting()


if __name__ == "__main__":
    main()

# Reporting API v1 (device → server)

Base URL: `<server>/api/report/v1/`. All endpoints are `POST`. Pairing (`pair`, `unpair`) is in
[pairing.md](pairing.md) and uses the same authentication, envelope and error format.

## Principles
- **The raw body is the record.** The server stores the exact request bytes next to the parsed rows.
- **Idempotent by content key.** Resending a request is always safe. There are no nonces and no sessions.
- **Zero is data.** A bucket is sent even with no traffic, together with how long the device was counting, so
  "no cars" and "device was off" differ.
- **Additive within v1, breaking means v2.** Both sides ignore fields they don't know.

## Encoding
- **RPT-ENC-1** JSON bodies are UTF-8, at most 1 MiB; larger → `413 too_large`.
- **RPT-ENC-2** Times are RFC 3339 in UTC with `Z` (`2026-11-05T14:35:07.412Z`; fractional seconds optional).
  Anything else → `400 invalid_field`.
- **RPT-ENC-3** Unknown fields anywhere in a body are ignored, and kept in the stored raw request.
- **RPT-CLS-1** Class names are COCO names of road users only: `bicycle`, `bus`, `car`, `dog`, `motorcycle`,
  `person`, `train` (trams are detected as trains), `truck`. Any other class in `counts`, the histograms or
  `trigger_classes` → `400 invalid_field`. The device counts other classes only locally.

## Authentication
Headers on every request except `pair` (which hands out the token, see [pairing.md](pairing.md)):
```
Authorization: Bearer <device token from pairing>
Content-Type: application/json | image/jpeg
```
- **RPT-AUTH-1** The server stores only the sha256 of the token (`Device.token_hash`) and finds the device by it.
- **RPT-AUTH-2** Missing `Authorization`, another scheme than `Bearer`, or a token of no device → `401 bad_token`.
- **RPT-AUTH-3** A token of an unpaired or blocked device, or one revoked by deleting the device or replacing
  its key (`RevokedDeviceKey`), → `403 device_revoked`. Only the holder of that token learns the status.
- Replay needs no protection beyond idempotency: a replayed request has the same content keys and changes nothing.
  HTTPS keeps the token secret on the way.

## Envelope (every JSON body)
```json
{
  "format": "report/1.0",
  "sent_at": "2026-11-05T14:35:07.412Z",
  "software": {"version": "0.1.0", "commit": "84f79ce"},
  "clock": {"is_ntp_synced": true}
}
```
- **RPT-ENV-1** `format` is `report/<major>.<minor>`. Major must be `1` on `/v1/`, else `400 invalid_field`. A
  retired format → `410 format_retired` (none retired yet). Any minor is accepted.
- **RPT-ENV-2** The server stores `received_at - sent_at` as the device's clock offset for this request, plus
  `is_ntp_synced` and `software`. `Device.software_version` and `Device.last_report_at` are updated on every
  accepted request.
- **RPT-ENV-3** Missing `format`, `sent_at` or `software.version` → `400 invalid_field`; `clock` and
  `software.commit` are optional. The device is known from the token; a `device_id` in the body is ignored.

## `buckets`
```json
{
  "format": "report/1.0", "sent_at": "...", "software": {...}, "clock": {...},
  "zone_sets": [{"zone_set_hash": "sha256:9a1e5c...", "active_from": "...", "frame": {...}, "zones": [...]}],
  "buckets": [
    {
      "zone_name": "Main Crossing",
      "zone_set_hash": "sha256:9a1e5c...",
      "start": "2026-11-05T14:25:00Z",
      "duration_s": 300,
      "observed_s": 300,
      "counts": {"in": {"car": 12, "bicycle": 2}, "out": {"car": 9, "truck": 1}},
      "speed_histogram": {"in": {"car": [0, 0, 0, 0, 0, 0, 1, 4, 5, 2]}, "out": {"car": [0, 0, 0, 0, 0, 0, 0, 3, 4, 2]}},
      "noise_histogram": {"in": {"car": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 7, 3]}}
    },
    {
      "zone_name": "Parking Area",
      "zone_set_hash": "sha256:9a1e5c...",
      "start": "2026-11-05T14:25:00Z",
      "duration_s": 300,
      "observed_s": 300,
      "counts": {"zone_enter": {"car": 4}}
    }
  ]
}
```
- **RPT-BKT-1** 0 to 288 buckets per request (0 when only a zone set is sent); more → `413 too_many_buckets`.
- **RPT-BKT-2** `duration_s` is `300` in v1; `start` is aligned to it (`epoch seconds % 300 == 0`); `start` more
  than 5 minutes after the server's time → `400 invalid_field`.
- **RPT-BKT-3** `observed_s` is an integer `0 ≤ observed_s ≤ duration_s`: seconds of the window the device was
  running and reading frames. A window the device was off for has no bucket at all.
- **RPT-BKT-4** `counts`: keys `in` / `out` for line zones, `zone_enter` / `zone_exit` for polygon zones (any
  subset, `{}` for no traffic); inner keys are class names (RPT-CLS-1), values integers ≥ 0.
  Wrong keys for the zone type → `400 invalid_field`.
- **RPT-BKT-5** `zone_set_hash` must name a zone set stored for this device or sent in the same request, else the
  whole request is `409 unknown_zone_set`. `zone_name` must be a zone of that set,
  else `400 invalid_field`.
- **RPT-BKT-6** Content key `(device, zone_name, start)`. New key → stored. Same key, same `observed_s`,
  `counts` and histograms (RPT-BKT-11) → `duplicates`. Same key, different content → the stored one stays, the new one counts under
  `conflicts` and is kept in the raw request log for the operator. Buckets are never changed after storing.
- **RPT-BKT-7** Validation is all-or-nothing per request: any invalid bucket rejects the whole request and stores
  nothing (except the raw request log entry, see RPT-LOG-1).
- **RPT-BKT-8** Each stored bucket is linked to the server `Zone` that had this name at the bucket's time
  ([zone_lifecycle.md](zone_lifecycle.md), ZONE-RES-1).
- **RPT-BKT-9** `200` body: `{"accepted": 2, "duplicates": 0, "conflicts": 0, "zone_sets_stored": 1,
  "server_time": "...", "device_status": "active", "notice": null}`; `zone_sets_stored` counts new activations.

- **RPT-BKT-10** How fast and how loud the counted vehicles were. A device without speed calibration leaves
  `speed_histogram` out, one without a microphone `noise_histogram`; a missing field means "not measured", not zero.
  `speed_histogram` and `noise_histogram` have the keys of `counts` (RPT-BKT-4, the same check against
  the zone type) and class names; each class holds a list of vehicle numbers per bin, integers ≥ 0. Speed entry `i`
  counts vehicles with a speed in `[5·i, 5·i + 5)` km/h, at most 40 entries (the last one also holds anything
  faster); noise entry `i` counts vehicles whose passage measured `[5·i, 5·i + 5)` dB(A), at most 30 entries.
  Trailing zero entries may be left out. Vehicles without a valid measurement are in no bin, so a class's bins can
  add up to less than its count. Anything else → `400 invalid_field`.
- **RPT-BKT-11** The histograms are stored with the bucket and belong to its content for RPT-BKT-6: the same key with
  different histograms is a conflict.

### How the device makes buckets (informative, the server does not depend on it)
Windows are aligned to the clock (`:00`, `:05`, …) on every device so cameras line up. The device builds a bucket
60 s after the window ends (events arrive when a track completes) and sends at a fixed per-device moment within its
send interval (default 5 min), so devices don't all send in the same second. Events arriving later are not counted;
buckets are never corrected. Unsent buckets are retried for a limited time and lost on a device restart.

### Zone sets (`zone_sets` in `buckets`)
A request carries the zone sets its buckets refer to; there is no separate endpoint. Each entry:
```json
{
  "zone_set_hash": "sha256:9a1e5c...",
  "active_from": "2026-11-05T14:12:40Z",
  "frame": {"width": 1280, "height": 720},
  "zones": [
    {"name": "Main Crossing", "type": "line",
     "geometry": [[0.21, 0.55], [0.78, 0.61]], "trigger_classes": ["car", "truck", "bicycle"]},
    {"name": "Parking Area", "type": "polygon",
     "geometry": [[0.1, 0.7], [0.3, 0.7], [0.3, 0.9], [0.1, 0.9]], "trigger_classes": null}
  ]
}
```
- `zone_set_hash`: identifier of the zone set content, chosen by the device; identical content gives the same
  hash (the edge uses `sha256:` + hex sha256 of the canonical JSON of `frame` + `zones`). The server treats it as
  an opaque string of at most 80 characters and does not recompute it.
- `active_from`: when the device started using this zone set (not when it was sent; the device may have been
  offline).
- `geometry`: points normalized to the frame, `0 ≤ x, y ≤ 1`. Line: exactly 2 points; polygon: 3 or more.
- `trigger_classes`: list of class names counted (RPT-CLS-1), or `null` for all of them.
- **RPT-ZON-1** Zone names are non-empty, at most 100 characters, unique within the set; `type` is `line` or
  `polygon`; geometry as above, at most 100 points per zone and 100 zones per set. Violations → `400 invalid_field`.
- **RPT-ZON-2** First time a hash is seen for the device: store the zone set. Same hash again with the same content
  and a new `active_from`: store another activation (going back to an earlier set, A → B → A). Same hash and same
  `active_from` again: duplicate, `200` and nothing changes. Same hash with different content → `409
  zone_set_conflict`.
- **RPT-ZON-3** `active_from` must be later than the device's latest stored activation, else
  `409 zone_set_out_of_order` (except the exact duplicate of RPT-ZON-2).
- **RPT-ZON-4** Each new activation runs the zone lifecycle comparison against the previous activation
  ([zone_lifecycle.md](zone_lifecycle.md)) in the same transaction.
- **RPT-ZON-5** Zone sets are stored in the order sent and before the request's buckets are checked, so buckets
  may refer to a zone set of the same request; at most 50 per request. A rejected request stores none of them
  (RPT-BKT-7).


## `snapshots`
```
POST /api/report/v1/snapshots
Content-Type: image/jpeg
Authorization: Bearer <device token>
X-Report-Format: report/1.0
X-Captured-At: 2026-11-05T14:30:00Z
X-Zone-Set-Hash: sha256:9a1e5c...
X-Software-Version: 0.1.0
<JPEG bytes>
```
- **RPT-SNP-1** The request log keeps the headers and the sha256 of the image, not the image:
  `X-Report-Format + "\n" + X-Captured-At + "\n" + X-Zone-Set-Hash + "\n" + lowercase hex sha256 of the body`.
- **RPT-SNP-2** Body must start with the JPEG marker `FF D8 FF` and be at most 2 MiB (`413 too_large`), else
  `400 invalid_field`.
- **RPT-SNP-3** Only the latest snapshot per device is kept: a snapshot replaces the stored one only if its
  `X-Captured-At` is later; otherwise `200 {"stored": false}` (a replayed old snapshot can't replace a new one).
- **RPT-SNP-4** The snapshot is readable only by the owner and staff ([website_api.md](website_api.md)).

## Errors
Error body, always JSON: `{"error": "<code>", "message": "<human readable>"}`, for `410` also
`"supported_formats": ["report/2.0"]`.

| status | `error` | meaning | device should |
|---|---|---|---|
| 400 | `bad_json`, `invalid_field` | malformed request | log, drop this request (retrying won't help), show on its status page |
| 401 | `bad_token` | token missing or not known | stop sending, show "not paired" |
| 403 | `device_revoked` | unpaired, blocked or deleted | stop sending, show "unpaired" |
| 409 | `unknown_zone_set` | buckets refer to a zone set neither stored nor in the request | device bug: log, drop |
| 409 | `zone_set_conflict`, `zone_set_out_of_order` | device bug | log, drop that zone set and the buckets referring to it |
| 410 | `format_retired` | v1 no longer accepted | stop sending, show "update your device" |
| 413 | `too_many_buckets`, `too_large` | over the limits | split, retry |
| 405 | `method_not_allowed` | not a `POST` | device bug |
| 429, 5xx, network | – | temporary | retry at the next send, keep order |

- **RPT-ERR-1** Every error response uses the body above and the status / code from this table.
- **RPT-ERR-2** `bad_json` for a body that is not valid JSON or not a JSON object.

## Request log
- **RPT-LOG-1** Every request with a known token is stored in `ReportRequest` (endpoint, received_at, raw body or
  snapshot headers, clock offset, format, software version, response status). Append-only:
  never updated, deleted only together with its device.
- **RPT-LOG-2** Requests with a missing or unknown token are not stored in `ReportRequest`; the server logs them
  (IP, path, reason) for the operator, never the token.

## Version skew
- **RPT-VER-1** Old device, new server: v1 endpoints stay for at least 12 months after v2 ships. While deprecated,
  successful responses carry `"notice": "format_deprecated"` and a `Deprecation: true` header.
- New device, old server: a device speaking only v2 gets `404` on `/api/report/v2/`; it falls back to v1 if it
  can, else it keeps queuing and shows "server does not support this device version yet".
- Minor versions (`report/1.x`) only add optional fields; unknown fields are kept in the raw request (RPT-ENC-3).
- Per-vehicle events, if ever, would be a new endpoint `events` in a minor version, opt-in per device.

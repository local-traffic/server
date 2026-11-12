# Data model

PostgreSQL, Django models. All timestamps `timestamptz` in UTC. `→` is a foreign key.

| app | model | fields | keys, constraints |
|---|---|---|---|
| auth | `User` | Django default; allauth `SocialAccount` rows hang off it | |
| devices | `Device` | `id` (`dev_` + 16 hex), → owner `User`, `name`, `public_key` (32 bytes), `status` (`active`, `unpaired_by_device`, `blocked`), `is_public` (default false), `badge` (`new`, `verified`, `flagged`; default `new`), `created_at`, `paired_at`, `last_report_at`, `software_version` | pk `id`; `public_key` unique |
| devices | `PairingCode` | `code_hash`, → owner `User`, `device_name`, → `target_device` (nullable, replace key), `created_at`, `expires_at`, `used_at`, → `paired_device` (nullable, the device created or re-keyed with it, WEB-PAIR-2) | `code_hash` unique |
| devices | `RevokedDeviceKey` | `device_id` (plain string, no FK: survives deletion), `public_key`, `revoked_at`, `reason` (`unpaired`, `blocked`, `replaced`, `deleted`) | `public_key` unique |
| devices | `CountingPoint` | → `Device`, `name`, `lat`, `lon`, `in_bearing_deg`, `in_label`, `out_label` (all placement fields nullable), `needs_check`, `ended_at` | |
| devices | `Zone` | → `Device`, → `CountingPoint`, `name`, `type` (`line`, `polygon`), `active_from`, `ended_at` (nullable) | index `(device, name)` |
| devices | `ZoneChange` | → `Zone`, → `ZoneSetActivation`, `kind` (`moved`, `moved_a_lot`, `flipped`, `classes`, `frame`), `detail` (JSON: old and new values) | |
| reporting | `ReportRequest` | → `Device`, `endpoint`, `received_at`, `raw_body` (bytes; snapshot: the signed header string), `signature`, `clock_offset_ms`, `is_ntp_synced`, `format`, `software_version`, `response_status` | append-only |
| reporting | `ZoneSet` | → `Device`, `zone_set_hash`, `frame` (JSON), `zones` (JSON) | unique `(device, zone_set_hash)` |
| reporting | `ZoneSetActivation` | → `ZoneSet`, `active_from`, `received_at` | unique `(zone_set, active_from)` |
| reporting | `SceneSnapshot` | → `Device` (one-to-one), `captured_at`, `zone_set_hash`, `file` | file path `snapshots/<device_id>.jpg` |
| measurements | `CountBucket` | → `Device`, → `Zone`, `zone_name` (as sent), `start`, `duration_s`, `observed_s`, `counts` (JSON), `speed_histogram` and `noise_histogram` (JSON, null when not measured, RPT-BKT-10), → `ReportRequest` | unique `(device, zone_name, start)` |
| local_views | `LocalView` | `slug`, `title`, → owner `User`, `area` (GeoJSON polygon, JSON), `description`, `created_at` | `slug` unique |

## Rules
- **DATA-DEL-1** Deleting a `Device` deletes, by cascade, its `PairingCode` targets, `CountingPoint`, `Zone`,
  `ZoneChange`, `ReportRequest`, `ZoneSet`, `ZoneSetActivation`, `SceneSnapshot` (and its file) and `CountBucket`
  rows, and inserts a `RevokedDeviceKey` (reason `deleted`).
- **DATA-DEL-2** Deleting a `User` deletes their devices (DATA-DEL-1), pairing codes and local views.
- **DATA-APP-1** `CountBucket` and `ReportRequest` rows are never updated after insert; only deleted by DATA-DEL-1.
- **DATA-SLUG-1** `LocalView.slug`: lowercase letters, digits and dashes, 3–60 characters, not one of the reserved
  words `api`, `accounts`, `admin`, `me`, `d`, `pair`, `login`, `static`, `media`.
- `CountBucket` volume: 20 devices × ~3 zones × 288 windows/day ≈ 6 M rows/year, fine for plain PostgreSQL.

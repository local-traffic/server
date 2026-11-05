# Website API, pages and operator admin

## `/api/v1/` for the browser
Django Ninja. Sign-in through django-allauth headless (session cookie, same origin through the Vite proxy
locally, Caddy on the VPS). Write endpoints need the CSRF token. Errors: `{"error": "<code>", "message": "..."}`
with `401 not_signed_in`, `403 forbidden`, `404 not_found`, `409 <reason>`, `422 invalid_field`.

| endpoint | who | returns / does |
|---|---|---|
| `GET health` | anyone | **WEB-HEALTH-1** `200 {"status": "ok"}`, no database access |
| `GET map/counting_points` | public | public counting points (ZONE-VIS-1): id, name, lat, lon, in_bearing_deg, labels, zone type, device id, badge, last report |
| `GET map/sparklines` | public | per public counting point the last 2 h in 5-minute steps: `{point_id: [{start, in, out, observed_s}]}` |
| `GET devices/{id}` | public if device public, else owner / staff | name, badge, last report, its counting points (public ones for visitors) |
| `GET counting_points/{id}/counts?from&to&step` | as the device | buckets of all its zones summed to `step` (`5m`, `1h`, `1d`) per direction and class, with `observed_s` per step and change markers (ZoneChange) in range |
| `GET views/{slug}` | public | local view: title, area, public counting points inside the area |
| `GET me` | signed in | user id, display name, linked providers |
| `DELETE me` | signed in | delete the account (DATA-DEL-2) |
| `GET me/devices` | owner | own devices with status, badge, is_public, last report, software version, notice |
| `PATCH me/devices/{id}` | owner | `name`, `is_public` |
| `DELETE me/devices/{id}` | owner | delete with all data (PAIR-DEL-1) |
| `POST me/pairing_codes` | owner | `{device_name?}` or `{target_device}` → `{code, link, expires_at}` |
| `GET me/devices/{id}/snapshot` | owner, staff | latest snapshot JPEG; `404` if none |
| `GET me/devices/{id}/zones` | owner, staff | current zone set with its activation time |
| `GET me/devices/{id}/counting_points` | owner, staff | all counting points incl. unplaced, ended, needs_check |
| `PUT me/counting_points/{id}/placement` | owner, staff | ZONE-PLC-1 |
| `POST me/counting_points/{id}/flip` | owner, staff | ZONE-PLC-2 |
| `GET me/counting_points/{id}/merge_candidates` | owner, staff | ZONE-MRG-3 |
| `POST me/counting_points/{id}/merge` `{into}` | owner, staff | ZONE-MRG-1 |
| `POST me/zones/{id}/split` | owner, staff | ZONE-MRG-4 |
| `GET me/views`, `POST me/views`, `PATCH me/views/{slug}`, `DELETE me/views/{slug}` | signed in owner of ≥ 1 device (create); view owner (change) | local views |

- **WEB-AUTH-1** A device's data is visible to a visitor only if the device is public and not blocked; otherwise
  the endpoint answers `404 not_found` (not `403`, so private devices can't be discovered).
- **WEB-AUTH-2** `me/...` endpoints on another owner's object answer `404 not_found`, unless the user is staff.
- **WEB-CACHE-1** Public `GET` endpoints are cached 60 s per URL.
- **WEB-CNT-1** Summing to steps: windows without a bucket count as not observed; a step's `observed_s` is the
  sum over its windows. The website shows a step with `observed_s` below half the step as a gap.
- **WEB-VIEW-1** Creating a local view requires owning at least one device; `403 forbidden` otherwise. Slug rules
  DATA-SLUG-1; taken slug → `409 slug_taken`.
- **WEB-VIEW-2** A local view lists the public counting points whose position is inside its area (point in
  polygon).

## Pages
| route | content |
|---|---|
| `/` | map, public counting points as arrow pairs on the road, sparkline popup per point |
| `/d/<device_id>` | device page: badge, graphs per counting point and direction (day / week / month), gaps as gaps, change markers |
| `/<slug>` | local view: map limited to the area, its counting points, summed graphs |
| `/pair/<code>` | landing page of the pairing link opened in a browser: explains to paste the link into the device |
| `/login` | sign in with Google or GitHub |
| `/me` | my devices: add device (shows pairing link and code), status, last report, public switch, delete |
| `/me/devices/<id>` | snapshot with zones and in/out arrows drawn over it, map to place each counting point and turn its arrow, labels, merge / split, replace key |
| `/me/views` | my local views: draw an area, name it |
| `/me/account` | linked accounts, delete account |

The in/out arrows over the snapshot are drawn in the browser from the zone set: for a line `p1 → p2` in pixels,
"in" is the side `(-dy, dx)` of the direction `(dx, dy) = p2 - p1` (image coordinates, y down); a track crossing
towards that side counts as `in`. This matches the edge's `compute_crossing_arrows()`.

## Operator: Django admin
- Device list with filters (badge, status, is_public, last report, software version); actions *verify*, *flag*,
  *reset to new*, *block*, *unblock*.
- Device page: latest snapshot with zones drawn over it, counting points with their placement on a small map,
  recent `ReportRequest` rows.
- Lists of conflicting buckets (RPT-BKT-6) and rejected signatures (RPT-LOG-2).

# Website API, pages and operator admin

## `/api/v1/` for the browser
Django Ninja. Sign-in through django-allauth headless (session cookie, same origin through the Vite proxy
locally, Caddy on the VPS). Write endpoints need the CSRF token. Errors: `{"error": "<code>", "message": "..."}`
with `401 not_signed_in`, `403 forbidden`, `404 not_found`, `409 <reason>`, `422 invalid_field`.

| endpoint | who | returns / does |
|---|---|---|
| `GET session` | anyone | **WEB-SESSION-1** `{is_signed_in, display_name, providers}` (`providers`: sign-in providers with credentials, WEB-SIGNIN-6); sets the `csrftoken` cookie the website sends back on writes and sign-in |
| `GET health` | anyone | **WEB-HEALTH-1** `200 {"status": "ok"}`, no database access |
| `GET map/counting_points` | public | public counting points (ZONE-VIS-1): id, name, lat, lon, in_bearing_deg, labels, zone type, device id, badge, last report |
| `GET map/sparklines` | public | **WEB-SPARK-1** per public counting point the 24 five-minute windows before now (rounded down): `{sparklines: {point_id: [{start, totals: {in: n, out: n}, observed_s}]}}`; totals are summed over classes, keys as in the buckets |
| `GET devices/{id}` | public if device public, else owner / staff | **WEB-PUB-1** `{id, name, badge, last_report_at, counting_points}`; visitors get only public counting points (ZONE-VIS-1), owner and staff all |
| `GET counting_points/{id}/counts?from&to&step` | public if the point is public, else owner / staff | `{step_s, steps: [{start, counts, observed_s}], changes: [{at, kind}]}`, see WEB-CNT-* |
| `GET views/{slug}` | public | local view: title, area, public counting points inside the area |
| `GET me` | signed in | **WEB-ME-1** `{id, display_name, providers}`; display name as `owner_name` in PAIR-REQ-6 |
| `DELETE me` | signed in | **WEB-ME-2** delete the account (DATA-DEL-2), sign out, `204` |
| `GET me/devices` | owner | **WEB-DEV-1** `{devices: [{id, name, status, badge, is_public, last_report_at, software_version}]}`, own devices only (staff: all) |
| `PATCH me/devices/{id}` | owner | **WEB-DEV-2** `name` (1–100 characters), `is_public`; answers the device |
| `DELETE me/devices/{id}` | owner | **WEB-DEV-3** delete with all data (PAIR-DEL-1), `204` |
| `POST me/pairing_codes` | owner | **WEB-PAIR-1** `{device_name?}` or `{target_device}` (own device) → `201 {code, link, expires_in_s}`, link `PUBLIC_BASE_URL/pair/<code>` |
| `GET me/devices/{id}/snapshot` | owner, staff | latest snapshot JPEG, `Cache-Control: private, no-store`; `404` if none |
| `GET me/devices/{id}/zones` | owner, staff | **WEB-DEV-4** current zone set: `{zone_set_hash, active_from, frame, zones}`; `404` if none |
| `GET me/devices/{id}/counting_points` | owner, staff | **WEB-DEV-5** all counting points incl. unplaced and ended: `{id, name, zone_type, lat, lon, in_bearing_deg, in_label, out_label, needs_check, ended_at, zones: [{id, name, active_from, ended_at}]}` |
| `PUT me/counting_points/{id}/placement` | owner, staff | ZONE-PLC-1 |
| `POST me/counting_points/{id}/flip` | owner, staff | ZONE-PLC-2 |
| `GET me/counting_points/{id}/merge_candidates` | owner, staff | ZONE-MRG-3 |
| `POST me/counting_points/{id}/merge` `{into}` | owner, staff | ZONE-MRG-1 |
| `POST me/zones/{id}/split` | owner, staff | ZONE-MRG-4 |
| `GET me/views`, `POST me/views`, `PATCH me/views/{slug}`, `DELETE me/views/{slug}` | signed in owner of ≥ 1 device (create); view owner (change) | local views |

- **WEB-AUTH-1** A device's data is visible to a visitor only if the device is public and not blocked; otherwise
  the endpoint answers `404 not_found` (not `403`, so private devices can't be discovered).
- **WEB-AUTH-2** `me/...` endpoints on another owner's object answer `404 not_found`, unless the user is staff.
- **WEB-AUTH-3** Session-authenticated writes without a valid CSRF token are refused with `403`.
- **WEB-CACHE-1** `map/*` and `views/*` answers are cached 60 s per URL (they don't depend on who asks).
- **WEB-CNT-1** Summing to steps: every step in `[from, to)` is listed; windows without a bucket count as not
  observed; a step's `observed_s` is the sum over its windows, `counts` the sum per key and class. The website shows
  a step with `observed_s` below half the step as a gap.
- **WEB-CNT-2** `5m` and `1h` steps are aligned in UTC; `1d` steps start at midnight Europe/Prague (23:00 or 22:00
  UTC), so daily totals are local days.
- **WEB-CNT-3** `from` and `to` are UTC with `Z`, `to` after `from`, `step` one of `5m`, `1h`, `1d`, at most 2500
  steps; otherwise `422 invalid_field`.
- **WEB-CNT-4** `changes` lists the `ZoneChange` rows of the point's zones whose activation lies in `[from, to)`.
- **WEB-VIEW-1** Creating a local view requires owning at least one device; `403 forbidden` otherwise. Slug rules
  DATA-SLUG-1; taken slug → `409 slug_taken`.
- **WEB-VIEW-2** A local view lists the public counting points whose position is inside its area (point in
  polygon, ray casting over the outer ring).
- **WEB-VIEW-3** `area` is a GeoJSON `Polygon` with exactly one closed ring (first position = last) of 4–500
  `[lon, lat]` positions in range; otherwise `422 invalid_field`.

## Pages
- **WEB-FILES-1** Every path that is not `/api/`, `/admin/`, `/accounts/`, `/_allauth/`, `/media/` or `/static/` is
  the website: existing files of the build (`frontend/dist`, e.g. `/assets/…`) are served as they are, every other
  path gets `index.html` (client-side routing). Paths escaping the build directory are refused. On the VPS Caddy does
  the same; Django serves them for development and tests.

### Front page `/`
```
┌ localtraffic.live   Map ─────────────────────────── Sign in ▾ ┐   top bar
│                                                               │
│                map (Czech Republic, OpenFreeMap dark)         │   cameras as in/out arrows
│                        ⇄        ⇅                             │
├───────────────────────────────────────────────────────────────┤   appears when a camera is selected
│ Kodaňská  [verified]  98 % counted        [Day|Week|Month]  ✕ │
│ 1264 towards centre    ▁▃█▅▂ ▁▃█▆▂  (in teal, out coral bars) │
│  930 towards Vršovice  gaps shaded                            │
└───────────────────────────────────────────────────────────────┘
```
- **WEB-HOME-1** Top bar: brand `localtraffic.live`, link Map, *Sign in* opening the choice *Continue with Google* /
  *Continue with GitHub* (a form `POST` to allauth's `/_allauth/browser/v1/auth/provider/redirect` with `provider`,
  `process=login`, `callback_url`, CSRF token). Signed in: the display name and *Sign out* (`DELETE
  /_allauth/browser/v1/auth/session`).
- **WEB-HOME-2** The map starts on the Czech Republic (center 49.82 N 15.47 E, zoom 6.4) and keeps its position in the
  URL hash (`#zoom/lat/lon`). Each public counting point (`map/counting_points`) is an arrow rotated to
  `in_bearing_deg`: teal head = in, coral tail = out; amber ring = *verified*, dashed red = *flagged*; its label tells
  name, badge and vehicles in the last 2 h (`map/sparklines`).
- **WEB-HOME-3** Clicking a camera sets `?point=<id>` (shareable; opening such a link selects it) and opens the
  camera panel below the map: name, badge, share of time counted, totals per direction with the direction labels,
  totals per class, and a bar chart per direction. Periods: *Day* (last 24 h, `1h` steps), *Week* (7 days, `1h`),
  *Month* (30 days, `1d`). Steps counted less than half the time are not drawn and shaded as gaps. The map flies to
  the camera; *Close* removes `?point`.
- **WEB-HOME-4** Without public cameras the map says so.

### Sign-in (django-allauth headless, Google and GitHub)
- **WEB-SIGNIN-1** *Continue with …* posts to `/_allauth/browser/v1/auth/provider/redirect`; the provider sends the
  user back to `/accounts/<provider>/login/callback/`, which creates the account on first use (first and last name
  from the provider; GitHub: the name split at the first space, else the GitHub login), signs in and returns to the
  page the user started from (`callback_url`, a relative path).
- **WEB-SIGNIN-2** No signup step: an account without any email address (GitHub hides it) is created directly with a
  generated username.
- **WEB-SIGNIN-3** Signing in again with the same provider account uses the same user. A provider account whose
  email is verified by the provider and already belongs to a user signs into that user (Google and GitHub of one
  person = one account); unverified emails never connect accounts.
- **WEB-SIGNIN-4** A cancelled sign-in returns to the page with `?error=cancelled&error_process=login`, other failures
  go to `/login?error=…&error_process=login`; the website shows "Sign-in was cancelled." / "Sign-in failed, please
  try again." until dismissed, which removes the error parameters.
- **WEB-SIGNIN-5** `callback_url` pointing to another site is refused (redirect to `/login` with an error).
- **WEB-SIGNIN-6** Only providers with a client id in the environment are offered and can be started; without any,
  the sign-in menu says sign-in is not set up.

### Other pages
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
- **ADMIN-1** `/admin/` is open to staff only.
- **ADMIN-2** Device list with filters (badge, status, is_public, software version) and actions *mark verified*,
  *mark flagged*, *reset to new*, *block* (PAIR-BLK-1), *unblock* (key valid again, status `active`).
- **ADMIN-3** Device page: the latest snapshot with the current zones and each line's "in" arrow drawn over it
  (zone names from devices are escaped), counting points with their placement.
- **ADMIN-4** `CountBucket`, `ReportRequest`, `ZoneSet` and activations are read-only in the admin.
- **ADMIN-5** Conflicting buckets (RPT-BKT-6) are listed. Rejected signatures (RPT-LOG-2) are in the server log, not
  in the database.

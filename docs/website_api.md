# Website API, pages and operator admin

## `/api/v1/` for the browser
Django Ninja. Sign-in through django-allauth headless (session cookie, same origin through the Vite proxy
locally, Caddy on the VPS). Write endpoints need the CSRF token. Errors: `{"error": "<code>", "message": "..."}`
with `401 not_signed_in`, `403 forbidden`, `404 not_found`, `409 <reason>`, `422 invalid_field`.

| endpoint | who | returns / does |
|---|---|---|
| `GET session` | anyone | **WEB-SESSION-1** `{is_signed_in, display_name, is_staff, providers}` (`providers`: sign-in providers with credentials, WEB-SIGNIN-6); sets the `csrftoken` cookie the website sends back on writes and sign-in |
| `GET health` | anyone | **WEB-HEALTH-1** `200 {"status": "ok"}`, no database access |
| `GET map/counting_points` | public | public counting points (ZONE-VIS-1): id, name, lat, lon, in_bearing_deg, labels, zone type, device id, badge, last report |
| `GET map/sparklines` | public | **WEB-SPARK-1** per public counting point the 24 five-minute windows before now (rounded down): `{sparklines: {point_id: [{start, totals: {in: n, out: n}, observed_s}]}}`; totals are summed over classes, keys as in the buckets |
| `GET devices/{id}` | public if device public, else owner / staff | **WEB-PUB-1** `{id, name, badge, last_report_at, counting_points}`; visitors get only public counting points (ZONE-VIS-1), owner and staff all |
| `GET counting_points/{id}/counts?from&to&step` | public if the point is public, else owner / staff | `{step_s, steps: [{start, counts, observed_s}], changes: [{at, kind}]}`, see WEB-CNT-* |
| `GET counting_points/{id}/distributions?from&to` | public if the point is public, else owner / staff | **WEB-DIST-1** `{speed_bin_kmh: 5, noise_bin_db: 5, speeds: {in: [n, …], out: […]}, noise_levels: {…}}`, see WEB-DIST-* |
| `GET views/{slug}` | public | local view: title, area, public counting points inside the area |
| `GET me` | signed in | **WEB-ME-1** `{id, display_name, providers}`; display name as `owner_name` in PAIR-REQ-6. **WEB-ME-3** also `created_at` (account creation), `sign_in_accounts: [{provider, email}]` (email of the linked provider account or `null`), `device_count`, `local_view_count` |
| `DELETE me` | signed in | **WEB-ME-2** delete the account (DATA-DEL-2), sign out, `204` |
| `GET me/devices` | owner | **WEB-DEV-1** `{devices: [{id, name, status, badge, is_public, last_report_at, software_version}]}`, own devices only (staff: all) |
| `PATCH me/devices/{id}` | owner | **WEB-DEV-2** `name` (1–100 characters), `is_public`; answers the device |
| `DELETE me/devices/{id}` | owner | **WEB-DEV-3** delete with all data (PAIR-DEL-1), `204` |
| `POST me/pairing_codes` | owner | **WEB-PAIR-1** `{device_name?}` or `{target_device}` (own device) → `201 {code, link, expires_in_s}`, link `PUBLIC_BASE_URL/pair/<code>` |
| `GET me/pairing_codes/{code}` | owner of the code | **WEB-PAIR-2** `{status, device_id}`: `waiting` (unused, not expired, `device_id` null), `paired` (used; `device_id` of the device it created or re-keyed), `expired` (unused and past `expires_at`). Code normalized as PAIR-CODE-2. Unknown code or another owner's code → `404 not_found` |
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
- **WEB-DIST-1** `speeds` and `noise_levels` sum the buckets' histograms (RPT-BKT-10) of the point's windows starting
  in `[from, to)` over windows and classes, per key; a list is as long as its longest bucket list. Keys without any
  histogram in the range are left out, so `{}` means "not measured".
- **WEB-DIST-2** `from` and `to` as WEB-CNT-3, at most 400 days apart; otherwise `422 invalid_field`.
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
  `process=login`, `callback_url`, CSRF token). Signed in: the account menu (WEB-MENU-1) with *Sign out* (`DELETE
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
- **WEB-HOME-5** Under the counts the camera panel shows the *Speed* and *Noise level* histograms of the selected
  period, as on the statistics page (WEB-STAT-8): only when measured. The histograms line up with the counts chart
  above them (not under the totals), and the panel content is at most 64rem wide, centred, like the owner pages.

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
- **WEB-SIGNIN-7** Behind the HTTPS proxy (Caddy terminates TLS and sends `X-Forwarded-Proto: https`), the request
  counts as HTTPS: sign-in started from the site's `https://` origin passes the CSRF origin check, and the provider
  gets an `https://` callback URL. The header is trusted because only Caddy reaches gunicorn (localhost only).

### Account menu
- **WEB-MENU-1** Signed in, the top bar shows the link *My devices* (`/me`) next to *Map*, and the display name opens
  a menu: *My devices*, *Account* (`/me/account`), *Admin* (`/admin/`, only when `is_staff`), a separator, *Sign out*.
  Hiding *Admin* is convenience only; the admin checks staff rights itself (ADMIN-1).
- **WEB-MENU-2** Below 640 px width *Map* and *My devices* move into the menu; signed out, the menu is the sign-in
  choice (WEB-HOME-1) plus *Map*.
- **WEB-GUARD-1** Opening a `/me` page signed out goes to `/login?next=<path>`; after sign-in the user returns to
  `<path>`; a `next` that is not a relative path of this site is ignored (return to `/`).
- **WEB-GUARD-2** An API answer `401 not_signed_in` on a `/me` page (session ended meanwhile) goes to
  `/login?next=<current path>`.

### Account page `/me/account`
- **WEB-ACC-1** Shows the display name, the account's creation date, each linked sign-in account (Google / GitHub
  with its email, "no email shared" when `null`), and the numbers of devices and local views (WEB-ME-3).
- **WEB-ACC-2** A red *Delete account* button opens step 1: a dialog listing what is deleted: the account, its
  *N* devices with all their counts, zones, snapshots and reports, its *M* local views, and that the paired devices
  stop reporting (they get `device_revoked`). *Cancel* closes, *Continue* goes to step 2.
- **WEB-ACC-3** Step 2 asks to type `delete my account`; *Delete everything* (red) is enabled only when the input,
  trimmed and lower-cased, is exactly that text. It calls `DELETE me`; on `204` the website shows the front page
  with "Your account and all its data were deleted." (dismissible) and the top bar signed out.
- **WEB-ACC-4** If `DELETE me` fails, the dialog stays open with "Deleting failed, nothing was deleted. Try again.";
  the account is unchanged.

### My devices `/me`
- **WEB-MYDEV-1** A list of `me/devices`, oldest first: name (link to `/me/devices/<id>`), state (WEB-MYDEV-2),
  badge, last report (relative time, exact time on hover), software version, public switch (`PATCH is_public`).
  Without devices: "No devices yet" and *Add device*.
- **WEB-MYDEV-2** State shown per device, first match wins: `blocked` → *Blocked by the operator*;
  `unpaired_by_device` → *Unpaired on the device*; no `last_report_at` → *Waiting for the first report*;
  `last_report_at` older than 15 minutes → *Not reporting since <time>*; else *Reporting*.
- **WEB-MYDEV-3** The public switch is disabled for a blocked device. Turning it on shows once "Only placed counting
  points appear on the map." A failed change puts the switch back and shows the error.
- **WEB-MYDEV-4** The list reloads every 30 s while the page is open.

### Add device dialog
- **WEB-ADD-1** *Add device* opens a dialog with an optional name (≤ 100 characters) and *Create pairing link*
  (`POST me/pairing_codes`). It then shows the link with a copy button, the code alone, a countdown from 15:00 and the
  steps: open the device's page → *Server* → paste the link → *Pair*.
- **WEB-ADD-2** While the dialog is open it asks `me/pairing_codes/{code}` every 3 s. `paired` → "Paired as
  <name>" with *Open device* (`/me/devices/<device_id>`) and the list reloads; `expired` or the countdown at 0 →
  "The link expired" with *New link*, which creates a new code with the same name.
- **WEB-ADD-3** Closing the dialog stops asking but does not invalidate the code; it stays valid until used or
  expired. Several open codes are independent.
- **WEB-ADD-4** Opened from a device page with *Replace key* (WEB-DEVPG-5), the dialog has no name field, creates
  the code with `target_device`, and explains: "Use this after re-flashing the SD card or when the device lost its
  key. History and badge stay; every counting point has to be checked again."

### Pairing link page `/pair/<code>`
- **WEB-PAIRPG-1** Public. Explains that this is a pairing link for a localtraffic.live counting device and that it
  belongs into the device's page (*Server* → paste → *Pair*), shows the code and a button copying the full link. It
  does not look the code up (no way to test codes from the browser).

### Device page `/me/devices/<id>`
- **WEB-DEVPG-1** Header: name with *Rename* (inline, 1–100 characters, validation errors shown under the field,
  *Escape* cancels), state (WEB-MYDEV-2), badge, last report, software version, public switch (WEB-MYDEV-3).
- **WEB-DEVPG-2** The latest snapshot with the current zones (`me/devices/{id}/zones`) drawn over it: each line with
  its name and an in arrow (teal) and out arrow (coral), polygons outlined. Coordinates are scaled from the zone set's
  frame to the image. Without a snapshot or zone set: "Waiting for the first snapshot from the device", reloaded
  every 10 s.
- **WEB-DEVPG-3** Counting points of the device (`me/devices/{id}/counting_points`): name, zone type, *Not placed* /
  *Check again* (`needs_check`) / *Placed*, end date when ended.
- **WEB-DEVPG-4** `unpaired_by_device` shows a banner: "This device was unpaired on the device. Its data is kept.
  Pair it again with *Replace key* or delete it." `blocked` shows: "Blocked by the operator. The data is kept and
  hidden from the public."
- **WEB-DEVPG-5** *Replace key* opens the add device dialog for this device (WEB-ADD-4); disabled when blocked
  (PAIR-RPL-2).
- **WEB-DEVPG-6** *Delete device* (red) asks to type the device's name; *Delete* is enabled only when it matches
  exactly. `DELETE me/devices/{id}` → back to `/me` with "<name> and all its data were deleted."
- **WEB-DEVPG-7** An unknown device or another owner's (`404`) shows "Device not found" with a link to `/me`.
- **WEB-DEVPG-8** Each counting point row that has not ended has *Place* (not placed) or *Edit placement*; it opens
  the placement editor below the row: a map with the point as an in/out arrow (as on the front page), fields
  *Towards* (in label) and *Away* (out label), ≤ 60 characters, *Save* and *Cancel*. One editor is open at a time.
- **WEB-DEVPG-9** The editor's map starts at the point's placement (zoom 17), else at another placed point of the
  device, else on the Czech Republic (WEB-HOME-2). Clicking the map moves the arrow there; the arrow can be dragged.
  *Turn left* / *Turn right* turn it by 15°, the bearing field (0–359) sets it exactly. *Save* is disabled until
  the point has a position; it sends `PUT me/counting_points/{id}/placement` and closes the editor.
- **WEB-DEVPG-10** A point with `needs_check` opens with "The zone or the device changed. Check that the arrow still
  points the way traffic counted as *in* goes, then save." *Swap in and out* (`POST .../flip`) turns the arrow by 180°
  and swaps the labels; both clear `needs_check`.
- **WEB-DEVPG-11** A row whose `merge_candidates` are not empty has *Merge into…*: choosing a candidate and
  confirming sends `POST .../merge` `{into}`; the list reloads. A `409` shows its message.
- **WEB-DEVPG-12** A counting point with more than one zone lists its zones (name, from, until); each has *Split
  off* (`POST me/zones/{id}/split`), after which the list reloads.

### Device statistics `/d/<device_id>`
```
┌ Kodaňská camera  [verified]  last report 3 minutes ago       [6 hours|Day|Week|Month] ┐
│ ┌ Main Crossing ──────────────── 97 % counted ┐                                        │
│ │ 41 towards centre   ▁▃█▅▂ ▁▃█▆▂  ┆moved     │   one card per counting point          │
│ │ 30 out of town      car 60 · bicycle 11     │                                        │
│ └─────────────────────────────────────────────┘                                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```
- **WEB-STAT-1** The page reads `devices/{id}` (WEB-PUB-1): device name, badge, last report (relative time). A `404`
  shows "Device not found" with a link to the map. Visitors see the public counting points, the owner and staff all
  of the device's points, also unplaced and ended ones.
- **WEB-STAT-2** Periods for all cards at once: *6 hours* (`5m` steps), *Day*, *Week*, *Month* (as WEB-HOME-3); default
  *Day*. The range ends at the end of the step containing now.
- **WEB-STAT-3** One card per counting point: name, *ended <date>* when ended, share of the time counted, totals per
  direction with the direction labels, totals per class, a bar chart per direction. Steps counted less than half
  the time are not drawn and shaded as gaps (WEB-CNT-1).
- **WEB-STAT-4** Each change of the point's zones in the range (`changes`, WEB-CNT-4) is a dashed vertical line in the
  chart at its step, labelled with its kind, and listed under the chart with its time ("zone moved at Thu 14:05").
- **WEB-STAT-5** The counts reload every 60 s while the page is open, so new buckets appear without a reload.
- **WEB-STAT-6** Without counting points the page says "No counting points yet: the device has not reported its
  zones."
- **WEB-STAT-8** Under the counts chart each card shows a *Speed* histogram (km/h) and a *Noise level* histogram
  (dB(A)) for the same period (`distributions`, WEB-DIST-1), bars stacked per direction with the direction labels.
  A histogram is drawn only from its first to its last non-empty bin, and only when the period holds measurements;
  otherwise it is left out. They reload with the counts (WEB-STAT-5).
- **WEB-STAT-7** Links to the page: *Statistics* on the owner's device page (WEB-DEVPG-1) and *All counting points of
  this camera* in the camera panel of the front page (WEB-HOME-3).

### Other pages
| route | content |
|---|---|
| `/` | map, public counting points as arrow pairs on the road, sparkline popup per point |
| `/d/<device_id>` | device statistics, WEB-STAT-* |
| `/<slug>` | local view: map limited to the area, its counting points, summed graphs |
| `/pair/<code>` | pairing link page, WEB-PAIRPG-1 |
| `/login` | sign in with Google or GitHub |
| `/me` | my devices, WEB-MYDEV-*, WEB-ADD-* |
| `/me/devices/<id>` | device page, WEB-DEVPG-* |
| `/me/views` | my local views: draw an area, name it |
| `/me/account` | account page, WEB-ACC-* |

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

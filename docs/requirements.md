# Requirements

## Purpose
Residents and activist groups put a camera (Raspberry Pi with the `local-traffic` edge app) in a window to count
traffic on their street. They need numbers that hold up when the city council or anyone else pushes back.
localtraffic.live is where they publish those numbers. **Credibility matters more than features**: only registered
devices report, stored data cannot be rewritten, and the public sees how far each camera can be trusted.

Scale for the first version: about 20 devices, one operator, first on a development PC, later one VPS.

## Users
| who | can |
|---|---|
| visitor (not signed in) | see the map, public counting points, their graphs, local views |
| owner (signed in) | pair, rename, publish / hide, delete devices; place counting points on the map; merge zones; create local views; delete the account |
| operator (staff) | everything an owner can for any device; set badges; block devices; see snapshots of all devices |

## Accounts
- **REQ-ACC-1** Sign-in only with external accounts (Google, GitHub). The server stores no passwords.
- **REQ-ACC-2** A signed-in user can delete their account; this deletes their devices (with all data, see
  REQ-DATA-2) and their local views.

## Devices
- **REQ-DEV-1** An owner adds a device by creating a one-time pairing link on the website and pasting it into the
  device's configuration page (details: [pairing.md](pairing.md)).
- **REQ-DEV-2** A device is private after pairing. The owner switches it public or private at any time. Private
  devices still report; their data is kept and hidden, so switching to public shows the full history.
- **REQ-DEV-3** The owner can delete a device; its data is deleted with it.

## What a device reports
- **REQ-RPT-1** Counts in 5-minute buckets per zone, direction (or zone enter / exit) and vehicle class. This is
  the only data the public sees.
- **REQ-RPT-2** A scene snapshot once a day and after every zone change. Only the latest snapshot per device is
  stored. It is never public: only the owner and the operator see it. It is used to check where the camera points
  and that the zones make sense.
- **REQ-RPT-3** No video clips and no per-vehicle events leave the device (GDPR: faces, number plates).
- **REQ-RPT-4** The device's zone geometry (normalized to the image) is reported whenever it changes.
- **REQ-RPT-5** Device and server software change independently; the reporting contract is versioned and both
  sides tolerate the other being older or newer ([report_api_v1.md](report_api_v1.md), Version skew).

## Trust
- **REQ-TRUST-1** Only paired devices can report; every report is signed with the device's own key. Unsigned,
  wrongly signed, and revoked devices' reports are rejected.
- **REQ-TRUST-2** Accepted data is never changed afterwards. A bucket, once stored, is final; the raw signed
  request is stored with it so anyone can re-verify it.
- **REQ-TRUST-3** Every device shows a badge: *new* (default), *verified* (operator checked snapshot, zones and map
  placement), *flagged* (operator doubts the data). Public pages show the badge next to every number.
- **REQ-TRUST-4** A device loses *verified* automatically when its zones change enough to need a new check
  ([zone_lifecycle.md](zone_lifecycle.md)).
- Owners have root on their own device, so faking cannot be prevented with certainty, only made easy to catch.
  Automatic plausibility checks and cross-checks between cameras are planned, not part of the first version.

## Public website
- **REQ-WEB-1** Main page: a map with the public counting points, each as an arrow pair on the road with a small
  graph of recent traffic.
- **REQ-WEB-2** A page per public device with graphs per counting point and direction for day / week / month;
  periods the device was not counting are shown as gaps, not as zero.
- **REQ-WEB-3** Local views: an owner of at least one device draws an area on the map and names it
  (`/kodanska-group`); the page shows all public counting points inside the area, other owners' included.
- **REQ-WEB-4** Graphs are shown in Europe/Prague time; everything is stored in UTC.

## Map placement
- **REQ-MAP-1** In / out on a device only mean "across the line in the image". The owner places each counting
  point on the map and turns its "in" arrow to match the snapshot; only placed counting points are public.
- **REQ-MAP-2** The owner can name the directions (e.g. "towards centre"); graphs use these names instead of
  in / out.

## Data retention
- **REQ-DATA-1** Counts and zone sets are kept indefinitely.
- **REQ-DATA-2** Deleting a device deletes everything about it (buckets, zone sets, snapshot, raw requests, counting
  points), except a tombstone of its id and public key so the device can be told it was removed.

## Not in the first version
Data export (CSV) for meetings; email to the owner when a device stops reporting; plausibility checks;
cross-checks between cameras; traffic flow between cameras; per-vehicle event reporting; privacy policy and terms
(needed before the site is public).

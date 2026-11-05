# Zone lifecycle and counting points

On a device, zones are created, renamed, moved, redrawn and deleted, also while it is offline. The device knows a
zone only by its name. The server does **not** guess renames: a different name is a different zone. The server
compares each new zone set activation with the previous one, name by name, and the owner merges zones on the
website when they belong to the same place.

## Zone and counting point
- **Zone** (server): one name on one device, alive from the activation that introduced the name until the first
  later activation without it (or with it under another type). The server gives it its own id.
- **Counting point**: the public unit. One place on the road with a map placement (position, bearing of the "in"
  arrow, optional direction labels). It holds one or more zones one after another; normally exactly one. The map,
  graphs and local views show counting points; buckets are stored per zone.

## Comparing activations
For each new activation (RPT-ZON-4) the server compares its zone set with the zone set of the previous activation
of the device. With no previous activation, every zone is new.

- **ZONE-NEW-1** A name not in the previous set: new `Zone` (`active_from` = activation time) and a new
  unplaced `CountingPoint` named after the zone, holding it.
- **ZONE-END-1** A name in the previous set but not in the new one: the zone ends (`ended_at` = activation
  time). If it was the latest zone of its counting point, the counting point ends too (`ended_at`), it stays
  stored and visible with its end date.
- **ZONE-TYPE-1** Same name, different `type`: the old zone ends (as ZONE-END-1) and a new zone and counting point
  start (as ZONE-NEW-1).
- **ZONE-SAME-1** Same name, same type: the zone continues. Differences are recorded as `ZoneChange` rows (one per
  kind) linked to the activation:

| kind | rule | effect |
|---|---|---|
| `moved` | **ZONE-CHG-1** geometry differs but is neither `moved_a_lot` nor `flipped` | change marker only |
| `moved_a_lot` | **ZONE-CHG-2** line: an endpoint moved ≥ 0.1 (normalized distance, after matching endpoints, see below) or the line direction turned ≥ 45° and ≤ 135°; polygon: centroid moved ≥ 0.1 or area changed by more than 10 % | counting point `needs_check`; device badge *verified* → *new* |
| `flipped` | **ZONE-CHG-3** line direction turned > 135° (drawn the other way, so in and out swapped) | as `moved_a_lot` |
| `classes` | **ZONE-CHG-4** `trigger_classes` differ (compared as sets; `null` = all classes) | change marker; graphs compare only classes counted on both sides |
| `frame` | **ZONE-CHG-5** `frame` width or height differs (recorded on every continuing zone) | change marker |

Geometry definitions (normalized coordinates `x, y ∈ [0, 1]`; directions measured in pixels, i.e. after
multiplying by the new frame's width and height, so the aspect ratio is respected):
- **ZONE-GEO-1** Line endpoint movement: `min( max(|p1-q1|, |p2-q2|), max(|p1-q2|, |p2-q1|) )` with old points
  `p1, p2` and new `q1, q2`, Euclidean in normalized units. Matching both ways means a flipped but otherwise
  unmoved line has movement 0.
- **ZONE-GEO-2** Line direction turn: angle between `p2 - p1` and `q2 - q1`, 0°–180°.
- **ZONE-GEO-3** Polygon: centroid of the vertex list (mean of vertices) and shoelace area, both normalized.
  Area change = `|new - old| / old`.
- Identical geometry (all coordinates equal) produces no geometry change.

## Placement and visibility
- **ZONE-PLC-1** The owner sets a counting point's placement: `lat`, `lon`, `in_bearing_deg` (0 ≤ x < 360, compass
  bearing of the "in" arrow; "out" is the opposite), optional `in_label`, `out_label` (≤ 60 characters). Setting it
  clears `needs_check`.
- **ZONE-PLC-2** "Flip arrow" sets `in_bearing_deg = (in_bearing_deg + 180) % 360` and swaps the labels; it also
  clears `needs_check`.
- **ZONE-VIS-1** A counting point is public only if its device is public and not blocked, it is placed, and
  `needs_check` is false. Unpublished counting points still receive buckets.
- Replace key (PAIR-RPL-1) sets `needs_check` on every counting point of the device.

## Merge
A rename on a device, a deleted and redrawn zone, a re-flashed SD card or a replaced zone file all show up as zones
ending and new zones starting. The owner joins them back by merging counting points.
- **ZONE-MRG-1** Merging counting point S into T moves all zones of S to T and deletes S. Allowed only if S and T
  belong to the same device, all their zones have the same type, and no zone of S overlaps in time with a zone of
  T. Otherwise `409` with the reason.
- **ZONE-MRG-2** After a merge T keeps its placement and gets `needs_check` (the owner confirms the arrow against
  the snapshot); T's `ended_at` is the latest `ended_at` of its zones, or empty if one is still alive.
- **ZONE-MRG-3** Merge candidates for S: the device's other counting points that satisfy ZONE-MRG-1.
- **ZONE-MRG-4** Split: a zone of a counting point with more than one zone gets a new unplaced counting point of its
  own. Buckets are never changed by merge or split, so split fully undoes a merge (except T's placement check).
- **ZONE-MRG-5** Only the owner and staff merge or split.

## Bucket resolution
- **ZONE-RES-1** A bucket `(device, zone_name, start)` belongs to the zone of that device with that name whose
  lifetime `[active_from, ended_at)` overlaps the window `[start, start + duration_s)`; if several do (the name was
  gone and came back within one window), the one with the latest `active_from`. No such zone → `400
  invalid_field`.
- **ZONE-RES-2** Queries per counting point sum the buckets of all its zones per window; when two zones of one
  counting point have a bucket for the same window (rename in the middle of a window), counts are added and
  `observed_s` is added and capped at `duration_s`.

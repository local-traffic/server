# Decisions

Each entry: what was decided, why, and what was rejected. New decisions are appended; a reversed decision gets a
new entry that names the old one.

| # | decision | why | rejected |
|---|---|---|---|
| D1 | Separate repo, deployed on its own schedule | edge and server versions drift; the contract handles it | server inside the edge repo |
| D2 | Django + Django Ninja + django-allauth | admin screen for the operator's manual verification and OAuth / account deletion come ready-made; Ninja gives typed, versioned endpoints; same language as the edge | FastAPI (auth and admin to build), self-hosted Supabase (~10 containers, signature checks awkward in edge functions) |
| D3 | PostgreSQL, no TimescaleDB, no PostGIS | ~6 M bucket rows/year is small; TimescaleDB's useful features are under the non-permissive Timescale License; point-in-polygon over a few hundred points runs in Python | SQLite (less room to grow), QuestDB / InfluxDB (second database for little gain) |
| D4 | MapLibre GL JS + OpenFreeMap tiles | vector maps, free without a key, handles traffic-flow lines later | Leaflet (slow for animated lines), OpenLayers (steeper), Mapy.cz (key and limits; maybe later as a second style) |
| D5 | Website is static files talking JSON to the API; only the API touches the database | presentation can be rebuilt or moved without touching data | server-rendered pages |
| D6 | Devices sign requests with their own Ed25519 key; the server stores raw signed bodies | outsiders can't report; stored data can be re-verified; no shared secrets | API tokens (can't re-verify, stealable from logs), DB credentials on devices (the edge's old `PostgresHandler` model) |
| D7 | 5-minute buckets, aligned to the clock, never corrected | public data is counts only (GDPR), aligned buckets line up across cameras; late events are an accepted loss | per-vehicle events (privacy, volume), revisable buckets (complexity) |
| D8 | Devices know zones by name only; no rename detection; the owner merges | simplest reliable rule; any guess (rename vs. new zone) can be wrong, a merge by the owner can't | zone UUIDs on the device (not stable today, lost with the zone file anyway), automatic rename matching |
| D9 | Badge by manual operator review | ~20 devices; representativeness through a visible trust level | automatic trust scoring (later, as plausibility checks) |
| D10 | Only the latest snapshot is stored, owner and operator only | GDPR: street images are personal data; one image is enough to check the camera | snapshot history |
| D11 | Private devices report too | switching to public shows the full history | reporting only when public |
| D12 | Podman for Postgres (and the Django image) locally, Quadlet on the VPS | Podman is installed, no compose tool needed for two containers | system Postgres, Docker |
| D13 | Pairing by one-time code pasted into the device | no typing of server URLs or keys; the link carries the server | device shows a code to type on the website |
| D14 | Own ray casting for local view areas (replaces the shapely part of D3) | one function, no dependency | shapely |
| D16 | Accounts are linked by provider-verified email (allauth email authentication, auto connect) | Google and GitHub of one person become one account without a signup form, which a headless site can't show | separate accounts per provider; asking the user to confirm the link |
| D15 | Report endpoints are plain Django views, the website API is Django Ninja | signatures need the raw body bytes and a fixed error format; the website API profits from schemas | Ninja for both |
| D17 | Speed and noise as per-bucket histograms with fixed 5 km/h and 5 dB(A) bins, part of `report/1.0` (no devices in the field yet, so v1 changed in place instead of a minor version or `/v2/`) | still counts only, no per-vehicle data (D7); fixed bins add up across buckets and devices; optional per field because not every device can measure speed or noise | a `/v2/` endpoint or `report/1.1` (compatibility nobody needs yet), averages per bucket (can't be combined into a distribution), per-vehicle speeds (privacy, volume) |

# localtraffic.live server: specification

Requirements, designs and decisions (with the rejected alternatives) are nodes in the knowledge graph of the umbrella
repository `local-traffic/` (`../knowledge_graph/`, `wl outline`); the code is the source of truth for how things work, the data model
is `*/models.py`. These documents hold the detailed rules of the server that the SR nodes cite by ID, and the runbook. The
device ↔ server contracts and the terms are in the umbrella's [docs/](../../docs/README.md).

## Reading order
What the product is, for whom, and what it must and must not do: the user and system requirements in the
knowledge graph of the umbrella repository (`../knowledge_graph/`, `wl outline`).

| # | document | answers |
|---|---|---|
| 1 | [architecture.md](architecture.md) | components and stack |
| 2 | [report_api_v1.md](../../docs/report_api_v1.md) (umbrella) | the device → server contract: authentication, endpoints, bodies, errors, versions |
| 3 | [pairing.md](../../docs/pairing.md) (umbrella) | how a device joins an owner, and how it leaves |
| 4 | [zone_lifecycle.md](../../docs/zone_lifecycle.md) (umbrella) | how zone changes on a device map onto public counting points; merge |
| 5 | [website_api.md](website_api.md) | `/api/v1` for the browser, website pages, operator admin |
| 6 | [operations.md](operations.md) | running locally with Podman, later on a VPS |

## Rule IDs
Rules keep their ID in bold, e.g. **RPT-AUTH-2**; the SR node that the rule details cites it in its text
(`wl show SR-61`). Tests name the SR they prove: `@pytest.mark.spec("SR-61")`. Rule IDs are never reused.

| prefix | document |
|---|---|
| `REQ-` | *withdrawn*, now SR nodes in the knowledge graph |
| `RPT-` | report_api_v1.md (umbrella `docs/`) |
| `PAIR-` | pairing.md (umbrella `docs/`) |
| `ZONE-` | zone_lifecycle.md (umbrella `docs/`) |
| `DATA-` | *withdrawn*, now SR-76, SR-81, SR-90, SR-133 |
| `WEB-` | website_api.md |
| `DEV-` | *withdrawn*, DEV-CONTRACT-1 is SR-68 |
| `ADMIN-` | website_api.md (operator admin) |

## Terms
Device, owner, zone, zone set, bucket, counting point and the other shared terms: the umbrella's
[docs/README.md](../../docs/README.md#terms).

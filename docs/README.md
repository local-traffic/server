# localtraffic.live server: specification

Requirements, designs and decisions (with the rejected alternatives) are nodes in the knowledge graph of the edge
repository (`knowledge_graph/`, `wl outline`); the code is the source of truth for how things work, the data model
is `*/models.py`. These documents hold the rule-ID specs that have not moved into the graph yet, and the runbooks.

## Reading order
What the product is, for whom, and what it must and must not do: the user and system requirements in the
knowledge graph of the edge repository (`knowledge_graph/`, `wl outline`).

| # | document | answers |
|---|---|---|
| 1 | [architecture.md](architecture.md) | components, stack, boundaries, why each choice was made |
| 2 | [report_api_v1.md](report_api_v1.md) | the device → server contract: signing, endpoints, bodies, errors, versions |
| 3 | [pairing.md](pairing.md) | how a device joins an owner, and how it leaves |
| 4 | [zone_lifecycle.md](zone_lifecycle.md) | how zone changes on a device map onto public counting points; merge |
| 5 | [website_api.md](website_api.md) | `/api/v1` for the browser, website pages, operator admin |
| 6 | [operations.md](operations.md) | running locally with Podman, later on a VPS |
| 7 | [development.md](development.md) | TDD workflow, rule IDs ↔ tests, checks, order of work |

## Rule IDs
Tests name the requirement they prove: `@pytest.mark.spec("SR-90")`. Rules not yet moved into the graph keep their
ID in bold here, e.g. **RPT-SIG-2**, and tests name that ID until the rule becomes an SR. Rule IDs are never reused.

| prefix | document |
|---|---|
| `REQ-` | *withdrawn*, now SR nodes in the knowledge graph |
| `RPT-` | report_api_v1.md |
| `PAIR-` | pairing.md |
| `ZONE-` | zone_lifecycle.md |
| `DATA-` | *withdrawn*, now SR-76, SR-81, SR-90, SR-133 |
| `WEB-` | website_api.md |
| `DEV-` | development.md |
| `ADMIN-` | website_api.md (operator admin) |

## Terms
| term | meaning |
|---|---|
| **device** | one edge camera (Raspberry Pi running the `local-traffic` edge app), identified by `device_id` |
| **owner** | the signed-in user a device is paired to |
| **operator** | the person running the server (Django staff user) |
| **zone** | a counting line or polygon drawn on a device's camera image, identified by its name on that device |
| **zone set** | all zones of a device at one moment, identified by its hash |
| **bucket** | counts of one zone over one 5-minute window |
| **counting point** | the public unit: one place on a road, placed on the map, holding one or more zones over time |
| **badge** | trust level of a device shown publicly: *new*, *verified*, *flagged* |
| **local view** | a named map area (`/kodanska-group`) showing the public counting points inside it |

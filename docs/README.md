# localtraffic.live server: specification

These documents are the source of truth for the server. They are written so that an agent (or a person) with no
access to earlier conversations can rebuild the server from them alone. Code follows the docs; when the code needs
to differ, the docs change first, in the same commit.

## Reading order
| # | document | answers |
|---|---|---|
| 1 | [requirements.md](requirements.md) | what the product is, for whom, what it must and must not do |
| 2 | [architecture.md](architecture.md) | components, stack, boundaries, why each choice was made |
| 3 | [report_api_v1.md](report_api_v1.md) | the device → server contract: signing, endpoints, bodies, errors, versions |
| 4 | [pairing.md](pairing.md) | how a device joins an owner, and how it leaves |
| 5 | [zone_lifecycle.md](zone_lifecycle.md) | how zone changes on a device map onto public counting points; merge |
| 6 | [data_model.md](data_model.md) | tables, keys, cascades |
| 7 | [website_api.md](website_api.md) | `/api/v1` for the browser, website pages, operator admin |
| 8 | [operations.md](operations.md) | running locally with Podman, later on a VPS |
| 9 | [development.md](development.md) | TDD workflow, rule IDs ↔ tests, checks, order of work |
| - | [decisions.md](decisions.md) | decisions with the alternatives that were rejected and why |

## Rule IDs
Every testable rule has an ID in bold, e.g. **RPT-SIG-2**. Tests name the rule they prove
(`@pytest.mark.spec("RPT-SIG-2")`), so `scripts/spec_coverage.py` can list rules without a test. Rule IDs are never
reused or renumbered; a dropped rule stays listed as *withdrawn*.

| prefix | document |
|---|---|
| `REQ-` | requirements.md |
| `RPT-` | report_api_v1.md |
| `PAIR-` | pairing.md |
| `ZONE-` | zone_lifecycle.md |
| `DATA-` | data_model.md |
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

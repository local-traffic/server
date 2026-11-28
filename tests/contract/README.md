Example request bodies of the reporting API, one per endpoint. The server tests post them
(`tests/reporting/test_contract_fixtures.py`); the edge copies this folder into its own tests, so both sides
agree on the wire format. Placeholders in angle brackets are filled in by the tests. `reported_classes.json` is the list of
class names a device may report: road users by their COCO name, everything else as `unknown` (RPT-CLS-1).

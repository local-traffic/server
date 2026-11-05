import pytest

from scripts.spec_coverage import find_documented_rule_ids, find_tested_rule_ids, find_untested_rule_ids

SPEC_MARKER_START = "@pytest.mark." + "spec("


@pytest.mark.spec("DEV-SPEC-1")
def test_documented_rule_ids_are_the_bold_ids(tmp_path):
    (tmp_path / "rules.md").write_text("- **RPT-SIG-2** a rule\n- **ZONE-MRG-1** another\n- RPT-SIG-9 not bold\n")

    assert find_documented_rule_ids(tmp_path) == {"RPT-SIG-2", "ZONE-MRG-1"}


@pytest.mark.spec("DEV-SPEC-1")
def test_tested_rule_ids_come_from_spec_markers(tmp_path):
    (tmp_path / "test_x.py").write_text(
        f'{SPEC_MARKER_START}"RPT-SIG-2")\ndef test_a(): pass\n# RPT-SIG-3 in a comment\n'
    )

    assert find_tested_rule_ids(tmp_path) == {"RPT-SIG-2"}


@pytest.mark.spec("DEV-SPEC-2")
def test_requirement_rules_need_no_test_of_their_own():
    untested_rule_ids = find_untested_rule_ids({"REQ-ACC-1", "RPT-SIG-2", "PAIR-REQ-1"}, {"PAIR-REQ-1"})

    assert untested_rule_ids == {"RPT-SIG-2"}

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCUMENTED_RULE_PATTERN = re.compile(r"\*\*([A-Z]+(?:-[A-Z]+)*-\d+)\*\*")
TESTED_RULE_PATTERN = re.compile(r"""@pytest\.mark\.spec\(["']([A-Z]+(?:-[A-Z]+)*-\d+)["']\)""")
REQUIREMENT_RULE_PREFIX = "REQ-"


def find_documented_rule_ids(docs_dir: Path) -> set[str]:
    return {rule_id for doc in docs_dir.rglob("*.md") for rule_id in DOCUMENTED_RULE_PATTERN.findall(doc.read_text())}


def find_tested_rule_ids(tests_dir: Path) -> set[str]:
    return {rule_id for test in tests_dir.rglob("*.py") for rule_id in TESTED_RULE_PATTERN.findall(test.read_text())}


def find_untested_rule_ids(documented_rule_ids: set[str], tested_rule_ids: set[str]) -> set[str]:
    return {
        rule_id for rule_id in documented_rule_ids - tested_rule_ids if not rule_id.startswith(REQUIREMENT_RULE_PREFIX)
    }


def main() -> int:
    documented_rule_ids = find_documented_rule_ids(REPO_ROOT / "docs")
    tested_rule_ids = find_tested_rule_ids(REPO_ROOT / "tests")
    undocumented_rule_ids = tested_rule_ids - documented_rule_ids
    untested_rule_ids = find_untested_rule_ids(documented_rule_ids, tested_rule_ids)
    print(f"rules: {len(documented_rule_ids)}, tested: {len(documented_rule_ids & tested_rule_ids)}")
    if untested_rule_ids:
        print("without test: " + " ".join(sorted(untested_rule_ids)))
    if undocumented_rule_ids:
        print("tests name undocumented rules: " + " ".join(sorted(undocumented_rule_ids)), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Documents that quote the code must not drift from it."""

from __future__ import annotations

from standard_work.cli import main
from standard_work.rules import rules_table
from tests.paths import REPO_ROOT, SEED_DIR

POLICY = REPO_ROOT / "docs" / "change-control-policy.md"


def test_the_policy_embeds_the_current_rule_table():
    text = POLICY.read_text(encoding="utf-8")
    embedded = text.split("<!-- rules:start -->\n")[1].split("\n<!-- rules:end -->")[0]
    assert embedded == rules_table()


def test_the_policy_example_is_what_the_command_prints(capsys):
    args = [
        "classify",
        str(SEED_DIR / "SW-LAP-010.rev-B.yaml"),
        str(SEED_DIR / "SW-LAP-010.rev-C.yaml"),
        "--model-class",
        "minor",
    ]
    assert main(args) == 0
    printed = capsys.readouterr().out.rstrip("\n")
    assert printed in POLICY.read_text(encoding="utf-8")

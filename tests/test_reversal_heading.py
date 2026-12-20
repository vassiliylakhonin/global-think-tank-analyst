import pytest

from gtta.discipline import check_contract


@pytest.mark.parametrize("mode", ["B", "E", "G"])
@pytest.mark.parametrize(("reversal", "should_warn"), [
    ("### What Would Change This Judgment / Что изменит суждение\nПри отмене S3 отложить запуск.", False),
    ("**What Could Change the Judgment:**\nПри отмене S3 отложить запуск.", False),
    ("### Indicators to Watch\nWhat would change this judgment: отмена S3.", True),
    ("```md\n### What Would Change This Judgment\nExample only\n```", True),
    ("> ### What Would Change This Judgment\nЦитата.", True),
])
def test_change_condition_requires_its_own_heading(mode, reversal, should_warn):
    memo = "### Main Assessment\n[analyst-judgment] По S3 запуск допустим.\n" + reversal
    findings = check_contract(memo, mode=mode).findings
    assert ("GTTA007" in {finding.rule_id for finding in findings}) is should_warn


def test_quick_brief_does_not_need_a_separate_reversal_heading():
    report = check_contract("### Bottom line\n[analyst-judgment] Ждать.", mode="A")
    assert "GTTA007" not in {finding.rule_id for finding in report.findings}

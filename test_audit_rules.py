import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from audit_rules import audit_plan_against_rules, format_audit_feedback


class AuditRulesTest(unittest.TestCase):
    def test_risk_three_requires_buffer_and_escalation(self):
        violations = audit_plan_against_rules(
            business_context="Weather policy says risk score 3 requires escalation.",
            weather_risk={"risk_score_0_3": 3},
            dispatch_plan="Dispatch all shipments on the normal schedule.",
        )

        self.assertTrue(any(v["rule_id"] == "WR-03" for v in violations))

    def test_playbook_requirements_can_pass_deterministic_audit(self):
        business_context = (
            "Cold-chain items require temperature-controlled trucks. "
            "Dispatch plans violating SLA must be flagged. "
            "All excluded rows must be counted, logged, and reported with reason codes."
        )
        dispatch_plan = (
            "Apply a +40% travel-time buffer and escalate to the duty manager. "
            "Use temperature-controlled trucks for cold-chain shipments. "
            "Include SLA risk flags. "
            "Report excluded rows with reason codes."
        )

        violations = audit_plan_against_rules(
            business_context=business_context,
            weather_risk={"risk_score_0_3": 3},
            dispatch_plan=dispatch_plan,
        )

        self.assertEqual(violations, [])

    def test_feedback_lists_required_fixes(self):
        feedback = format_audit_feedback([{
            "rule_id": "SLA-01",
            "severity": "high",
            "evidence": "SLA rule present.",
            "required_fix": "Add SLA risk flags.",
        }])

        self.assertIn("SLA-01", feedback)
        self.assertIn("Add SLA risk flags", feedback)


if __name__ == "__main__":
    unittest.main()

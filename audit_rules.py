from __future__ import annotations

from typing import Any, Dict, List


AuditViolation = Dict[str, str]


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _contains_any(text: str, needles: List[str]) -> bool:
    return any(needle in text for needle in needles)


def audit_plan_against_rules(
    business_context: str,
    weather_risk: Dict[str, Any],
    dispatch_plan: str,
) -> List[AuditViolation]:
    """Deterministic checks for high-priority playbook constraints.

    The LLM AuditAgent still performs the broader review. These checks make the
    loop reliably testable for the explicit project rules.
    """
    context = (business_context or "").lower()
    plan = (dispatch_plan or "").lower()
    violations: List[AuditViolation] = []

    risk_score = _as_int((weather_risk or {}).get("risk_score_0_3"))
    if risk_score == 3:
        has_buffer = _contains_any(plan, ["40%", "+40", "40 percent", "forty percent"])
        has_escalation = _contains_any(plan, ["escalat", "manager", "supervisor", "ops lead", "leadership"])
        if not (has_buffer and has_escalation):
            violations.append({
                "rule_id": "WR-03",
                "severity": "critical",
                "rule": "risk_score_0_3=3 requires a +40% travel-time buffer and escalation.",
                "evidence": "weather_risk.risk_score_0_3 is 3.",
                "required_fix": "Add the +40% travel-time buffer and a named manager escalation step.",
            })
    elif risk_score == 2 and not _contains_any(plan, ["25%", "+25", "25 percent", "twenty-five percent"]):
        violations.append({
            "rule_id": "WR-02",
            "severity": "high",
            "rule": "risk_score_0_3=2 requires a +25% travel-time buffer.",
            "evidence": "weather_risk.risk_score_0_3 is 2.",
            "required_fix": "Add the +25% travel-time buffer to the dispatch plan.",
        })
    elif risk_score == 1 and not _contains_any(plan, ["10%", "+10", "10 percent", "ten percent"]):
        violations.append({
            "rule_id": "WR-01",
            "severity": "medium",
            "rule": "risk_score_0_3=1 requires a +10% travel-time buffer.",
            "evidence": "weather_risk.risk_score_0_3 is 1.",
            "required_fix": "Add the +10% travel-time buffer to the dispatch plan.",
        })

    cold_chain_rule_present = (
        "cold-chain items require" in context
        or ("cold-chain" in context and "temperature-controlled" in context)
    )
    if cold_chain_rule_present and not _contains_any(
        plan,
        ["temperature-controlled", "temperature controlled", "temp-controlled", "reefer", "cold-chain", "cold chain"],
    ):
        violations.append({
            "rule_id": "CC-01",
            "severity": "critical",
            "rule": "Cold-chain items require temperature-controlled trucks.",
            "evidence": "The business context includes a cold-chain truck constraint.",
            "required_fix": "Specify how cold-chain shipments will receive temperature-controlled capacity.",
        })

    sla_rule_present = (
        "dispatch plans violating sla must be flagged" in context
        or "sla risk flags" in context
        or "max time-in-transit" in context
    )
    if sla_rule_present and "sla" not in plan:
        violations.append({
            "rule_id": "SLA-01",
            "severity": "high",
            "rule": "Dispatch plans violating SLA must be flagged.",
            "evidence": "The business context includes SLA flagging requirements.",
            "required_fix": "Add SLA risk flags and identify any plan elements that could breach time-in-transit limits.",
        })

    exclusion_rule_present = (
        "all excluded rows must be" in context
        or "valid vs excluded shipment counts" in context
        or "reason codes" in context
    )
    if exclusion_rule_present and not _contains_any(
        plan,
        ["excluded", "exclude", "reason code", "invalid row", "dq-"],
    ):
        violations.append({
            "rule_id": "DQ-EXCLUDE",
            "severity": "medium",
            "rule": "Invalid or excluded rows must be counted, logged, and reported with reason codes.",
            "evidence": "The business context includes data quality exception handling requirements.",
            "required_fix": "Add a data-quality section with excluded shipment counts and reason-code reporting.",
        })

    return violations


def format_audit_feedback(
    violations: List[Dict[str, Any]],
    llm_feedback: str = "",
) -> str:
    if not violations and not llm_feedback:
        return "Audit passed. No required revisions."

    lines = ["AuditAgent found required revisions. Update the dispatch plan before reporting:"]
    for idx, violation in enumerate(violations, start=1):
        rule_id = violation.get("rule_id", f"RULE-{idx}")
        severity = violation.get("severity", "unknown")
        required_fix = violation.get("required_fix", "Revise the plan to satisfy this rule.")
        evidence = violation.get("evidence", "")
        line = f"{idx}. [{severity}] {rule_id}: {required_fix}"
        if evidence:
            line += f" Evidence: {evidence}"
        lines.append(line)

    if llm_feedback:
        lines.append(f"AuditAgent narrative feedback: {llm_feedback}")

    return "\n".join(lines)

from __future__ import annotations
import json
import re
from typing import Dict, Any
from langchain_openai import ChatOpenAI
from prompts import PDF_CONTEXT_PROMPT, OPS_ANALYSIS_PROMPT, PLANNER_PROMPT, AUDIT_PROMPT, REPORT_PROMPT

llm = ChatOpenAI(
    model="gpt-4.1-mini",
    temperature=0.2,
    tags=["msba-demo", "multi-agent"],
    metadata={"repo": "MSBA_AI_Agents_Demo"}
)


def run_context_agent(snippets: str) -> str:
    return llm.invoke(PDF_CONTEXT_PROMPT.format_messages(snippets=snippets)).content

def run_ops_agent(summary: Dict[str, Any], kpis: Dict[str, Any], anomalies_md: str) -> str:
    return llm.invoke(OPS_ANALYSIS_PROMPT.format_messages(
        summary=summary, kpis=kpis, anomalies_md=anomalies_md
    )).content

def run_planner_agent(
    business_context: str,
    ops_insights: str,
    weather_risk: Dict[str, Any],
    audit_feedback: str = "",
    prior_dispatch_plan: str = "",
) -> str:
    return llm.invoke(PLANNER_PROMPT.format_messages(
        business_context=business_context,
        ops_insights=ops_insights,
        weather_risk=weather_risk,
        audit_feedback=audit_feedback,
        prior_dispatch_plan=prior_dispatch_plan,
    )).content


def parse_audit_response(raw_response: str) -> Dict[str, Any]:
    raw_response = raw_response or ""
    candidates = [raw_response.strip()]
    match = re.search(r"\{.*\}", raw_response, flags=re.DOTALL)
    if match:
        candidates.append(match.group(0))

    parsed: Dict[str, Any] | None = None
    for candidate in candidates:
        if not candidate:
            continue
        try:
            loaded = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(loaded, dict):
            parsed = loaded
            break

    if parsed is None:
        return {
            "passed": False,
            "violations": [{
                "rule_id": "AUDIT_PARSE",
                "severity": "high",
                "evidence": "AuditAgent response was not valid JSON.",
                "required_fix": "Rerun the audit or revise the audit prompt to return the required JSON schema.",
            }],
            "feedback": "AuditAgent returned an unparseable response.",
            "raw_response": raw_response,
        }

    violations = parsed.get("violations") or []
    if isinstance(violations, str):
        violations = [{
            "rule_id": "AUDIT_TEXT",
            "severity": "medium",
            "evidence": violations,
            "required_fix": violations,
        }]
    elif not isinstance(violations, list):
        violations = []

    normalized_violations = []
    for violation in violations:
        if isinstance(violation, dict):
            normalized_violations.append(violation)
        else:
            normalized_violations.append({
                "rule_id": "AUDIT_TEXT",
                "severity": "medium",
                "evidence": str(violation),
                "required_fix": str(violation),
            })

    passed = parsed.get("passed", False)
    if isinstance(passed, str):
        passed = passed.strip().lower() in {"true", "pass", "passed", "approved", "yes"}
    else:
        passed = bool(passed)

    return {
        "passed": passed and len(normalized_violations) == 0,
        "violations": normalized_violations,
        "feedback": str(parsed.get("feedback", "")),
        "raw_response": raw_response,
    }


def run_audit_agent(
    business_context: str,
    ops_insights: str,
    weather_risk: Dict[str, Any],
    dispatch_plan: str,
) -> Dict[str, Any]:
    raw_response = llm.invoke(AUDIT_PROMPT.format_messages(
        business_context=business_context,
        ops_insights=ops_insights,
        weather_risk=weather_risk,
        dispatch_plan=dispatch_plan,
    )).content
    return parse_audit_response(raw_response)


def run_report_agent(
    business_context: str,
    kpis: Dict[str, Any],
    anomaly_highlights: str,
    weather_risk: Dict[str, Any],
    dispatch_plan: str,
    audit_result: Dict[str, Any],
) -> str:
    return llm.invoke(REPORT_PROMPT.format_messages(
        business_context=business_context,
        kpis=kpis,
        anomaly_highlights=anomaly_highlights,
        weather_risk=weather_risk,
        dispatch_plan=dispatch_plan,
        audit_result=audit_result,
    )).content

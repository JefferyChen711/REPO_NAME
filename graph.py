from __future__ import annotations
import os
from typing import TypedDict, Dict, Any, List

from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

from tools.pdf_tools import PdfRag
from tools.csv_tools import analyze_csv
from tools.weather_tools import get_weather_forecast, derive_dispatch_weather_risk
from tools.email_tools import send_email_smtp
from agents import run_context_agent, run_ops_agent, run_planner_agent, run_audit_agent, run_report_agent
from audit_rules import audit_plan_against_rules, format_audit_feedback

load_dotenv()

class AppState(TypedDict, total=False):
    pdf_path: str
    playbook_path: str
    csv_path: str

    business_context: str

    csv_summary: Dict[str, Any]
    csv_kpis: Dict[str, Any]
    anomalies_md: str
    ops_insights: str

    weather_forecast: Dict[str, Any]
    weather_risk: Dict[str, Any]

    dispatch_plan: str
    audit_iterations: int
    audit_feedback: str
    audit_passed: bool
    audit_result: Dict[str, Any]
    audit_history: List[Dict[str, Any]]
    report_html: str


def _read_optional_text(path: str | None) -> str:
    if not path:
        return ""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def _max_audit_revisions() -> int:
    raw_value = os.getenv("MAX_AUDIT_REVISIONS", "2")
    try:
        return max(0, int(raw_value))
    except ValueError:
        return 2


def node_pdf_context(state: AppState) -> AppState:
    rag = PdfRag(persist_dir="chroma_db")
    vectordb = rag.build(state["pdf_path"])
    retriever = rag.retriever(vectordb, k=6)

    query = "Extract KPI definitions, thresholds, SLAs, constraints, dispatch rules, exceptions."
    docs = retriever.invoke(query)
    snippets = "\n\n---\n\n".join(d.page_content for d in docs)

    playbook_text = _read_optional_text(state.get("playbook_path"))
    if playbook_text:
        snippets = f"{snippets}\n\n---\n\nMachine-readable dispatch playbook:\n{playbook_text}"

    business_context = run_context_agent(snippets)
    return {"business_context": business_context}


def node_csv_analysis(state: AppState) -> AppState:
    res = analyze_csv(state["csv_path"])

    anomalies_md = "(none detected or insufficient numeric data)"
    if not res.anomalies.empty:
        anomalies_md = res.anomalies.head(12).to_markdown(index=False)

    ops_insights = run_ops_agent(summary=res.summary, kpis=res.kpis, anomalies_md=anomalies_md)

    return {
        "csv_summary": res.summary,
        "csv_kpis": res.kpis,
        "anomalies_md": anomalies_md,
        "ops_insights": ops_insights,
    }


def node_weather(state: AppState) -> AppState:
    lat = os.getenv("WEATHER_LAT", "40.7282")
    lon = os.getenv("WEATHER_LON", "-74.0776")
    tz = os.getenv("WEATHER_TZ", "America/New_York")

    forecast = get_weather_forecast(lat, lon, tz)
    risk = derive_dispatch_weather_risk(forecast)
    return {"weather_forecast": forecast, "weather_risk": risk}


def node_planner(state: AppState) -> AppState:
    plan = run_planner_agent(
        business_context=state.get("business_context", ""),
        ops_insights=state.get("ops_insights", ""),
        weather_risk=state.get("weather_risk", {}),
        audit_feedback=state.get("audit_feedback", ""),
        prior_dispatch_plan=state.get("dispatch_plan", ""),
    )
    return {"dispatch_plan": plan}


def node_audit(state: AppState) -> AppState:
    llm_audit = run_audit_agent(
        business_context=state.get("business_context", ""),
        ops_insights=state.get("ops_insights", ""),
        weather_risk=state.get("weather_risk", {}),
        dispatch_plan=state.get("dispatch_plan", ""),
    )
    rule_violations = audit_plan_against_rules(
        business_context=state.get("business_context", ""),
        weather_risk=state.get("weather_risk", {}),
        dispatch_plan=state.get("dispatch_plan", ""),
    )

    violations = list(llm_audit.get("violations", [])) + rule_violations
    passed = bool(llm_audit.get("passed", False)) and not violations
    iteration = int(state.get("audit_iterations", 0)) + 1
    feedback = format_audit_feedback(violations, str(llm_audit.get("feedback", "")))
    if not passed and feedback.startswith("Audit passed"):
        feedback = "AuditAgent did not approve the plan. Revise the dispatch plan and explicitly address all playbook constraints."

    audit_result = {
        "passed": passed,
        "iteration": iteration,
        "max_revisions": _max_audit_revisions(),
        "violations": violations,
        "feedback": feedback,
        "llm_feedback": llm_audit.get("feedback", ""),
        "deterministic_violation_count": len(rule_violations),
    }
    audit_history = list(state.get("audit_history", []))
    audit_history.append({
        "iteration": iteration,
        "passed": passed,
        "violation_count": len(violations),
        "feedback": feedback,
    })

    return {
        "audit_iterations": iteration,
        "audit_passed": passed,
        "audit_feedback": feedback,
        "audit_result": audit_result,
        "audit_history": audit_history,
    }


def route_after_audit(state: AppState) -> str:
    if state.get("audit_passed", False):
        return "approved"
    if int(state.get("audit_iterations", 0)) <= _max_audit_revisions():
        return "revise"
    return "finalize_with_warning"


def node_report(state: AppState) -> AppState:
    html = run_report_agent(
        business_context=state.get("business_context", ""),
        kpis=state.get("csv_kpis", {}),
        anomaly_highlights=state.get("anomalies_md", "(none)"),
        weather_risk=state.get("weather_risk", {}),
        dispatch_plan=state.get("dispatch_plan", ""),
        audit_result=state.get("audit_result", {"passed": False, "feedback": "Audit did not run."}),
    )
    return {"report_html": html}


def node_email(state: AppState) -> AppState:
    to_email = os.getenv("REPORT_EMAIL_TO", "").strip()
    if not to_email:
        print("REPORT_EMAIL_TO not set -> skipping email send.")
        return {}

    subject = "MSBA Ops Multi-Agent Dispatch Report"
    send_email_smtp(subject=subject, html_body=state["report_html"], to_email=to_email)
    return {}



def build_graph():
    g = StateGraph(AppState)

    g.add_node("pdf_context", node_pdf_context)
    g.add_node("csv_analysis", node_csv_analysis)
    g.add_node("weather", node_weather)
    g.add_node("planner", node_planner)
    g.add_node("audit", node_audit)
    g.add_node("report", node_report)
    g.add_node("email", node_email)

    g.set_entry_point("pdf_context")
    g.add_edge("pdf_context", "csv_analysis")
    g.add_edge("csv_analysis", "weather")
    g.add_edge("weather", "planner")
    g.add_edge("planner", "audit")
    g.add_conditional_edges(
        "audit",
        route_after_audit,
        {
            "revise": "planner",
            "approved": "report",
            "finalize_with_warning": "report",
        },
    )
    g.add_edge("report", "email")
    g.add_edge("email", END)

    return g.compile()

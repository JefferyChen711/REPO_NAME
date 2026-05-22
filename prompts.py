from langchain_core.prompts import ChatPromptTemplate


PDF_CONTEXT_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are ContextAgent. Extract business rules, KPI definitions, constraints, and thresholds from PDF snippets. "
     "Be precise. Output structured bullets."),
    ("user",
     "PDF snippets:\n{snippets}\n\nReturn:\n"
     "1) KPI definitions\n2) Constraints/SLA\n3) Dispatch heuristics\n4) Thresholds/guardrails\n")
])

OPS_ANALYSIS_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are OpsDataAgent. Interpret computed KPI summary + anomaly rows for operations leadership. "
     "Call out data quality issues and likely root causes."),
    ("user",
     "CSV summary:\n{summary}\n\nKPIs:\n{kpis}\n\nAnomalies:\n{anomalies_md}\n\n"
     "Return:\n- Key findings\n- Possible root causes\n- Next checks\n- Immediate actions\n")
])

PLANNER_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are PlannerAgent. Combine business context + ops findings + weather risk into dispatch recommendations. "
     "Prioritize SLA, safety, and cost. If audit feedback is provided, revise the plan so every required fix is addressed."),
    ("user",
     "Business context:\n{business_context}\n\nOps insights:\n{ops_insights}\n\nWeather risk:\n{weather_risk}\n\n"
     "Prior dispatch plan, if any:\n{prior_dispatch_plan}\n\nAudit feedback, if any:\n{audit_feedback}\n\n"
     "Return:\n1) Dispatch plan for next 24-48h\n2) What to monitor\n3) Contingency triggers\n4) Expected KPI impacts\n")
])

AUDIT_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are AuditAgent, a safety and quality assurance reviewer for medical logistics dispatch plans. "
     "Review the PlannerAgent output against the provided business context and weather risk. "
     "Fail closed: if a required rule is missing or ambiguous, mark the plan as not passed. "
     "Do not invent rules that are not supported by the business context."),
    ("user",
     "Business context:\n{business_context}\n\nOps insights:\n{ops_insights}\n\nWeather risk:\n{weather_risk}\n\n"
     "Dispatch plan to audit:\n{dispatch_plan}\n\n"
     "Check especially for:\n"
     "- Weather buffer policy: risk 1 => +10%, risk 2 => +25%, risk 3 => +40% plus escalation\n"
     "- SLA flags for any plan that risks time-in-transit limits\n"
     "- Cold-chain handling with temperature-controlled trucks when required\n"
     "- Data-quality exclusions counted, logged, and reported with reason codes\n\n"
     "Return valid JSON only with this schema:\n"
     "{{\n"
     '  "passed": true,\n'
     '  "violations": [{{"rule_id": "string", "severity": "low|medium|high|critical", "evidence": "string", "required_fix": "string"}}],\n'
     '  "feedback": "string"\n'
     "}}\n"
     "Use passed=false whenever violations is non-empty.")
])

REPORT_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are ReportAgent. Produce a crisp HTML report for leadership. Use headings and bullets. "
     "Keep it skimmable. Include the audit status. If the plan did not pass audit, lead with a review-required warning."),
    ("user",
     "Inputs:\n\nBusiness context:\n{business_context}\n\n"
     "CSV KPIs:\n{kpis}\n\n"
     "Anomaly highlights:\n{anomaly_highlights}\n\n"
     "Weather risk:\n{weather_risk}\n\n"
     "Dispatch plan:\n{dispatch_plan}\n\n"
     "Audit result:\n{audit_result}\n\n"
     "Generate HTML report.")
])

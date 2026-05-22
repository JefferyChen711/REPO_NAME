# UCLA MSBA AI Agents Project Challenge 2026

## Self-Correction Loop for SeeWeeS Dispatch Planning

Team: [Team #]  
House: [House Letters]  
Students: [Names]  
Repository: [GitHub repository link]

## Executive Summary

SeeWeeS operates time-critical specialty medicine deliveries where dispatch plans must satisfy safety, service-level, cold-chain, and escalation rules before they are shown to leadership. The original prototype used a linear agent workflow: retrieve business context, analyze operations data, evaluate weather risk, produce a dispatch plan, and generate a leadership report. This structure was useful for a first-pass demo, but it created a major operational risk: if the PlannerAgent produced a plan that missed a safety rule, the system could pass that bad plan directly into the final report.

Our enhancement adds a Self-Correction and Quality Assurance loop to the LangGraph architecture. A new AuditAgent reviews each PlannerAgent dispatch plan against rules extracted from the SeeWeeS documentation and the machine-readable dispatch playbook. If the plan fails review, the graph routes back to the PlannerAgent with concrete correction instructions. The final ReportAgent only runs after the plan is approved or after a bounded fail-closed retry limit is reached.

This matters for SeeWeeS because the highest-risk failures in medical logistics are not only data errors; they are uncorrected decision errors. The enhanced system is designed to catch missing escalation steps, missing weather buffers, cold-chain truck omissions, missing SLA flags, and incomplete data-quality reporting before leadership sees the recommendation.

## Stakeholder and Business Problem

The primary stakeholder is the SeeWeeS operations leadership team, including dispatch managers, regional operations leads, and executives responsible for specialty medicine service levels. These stakeholders need concise recommendations, but they also need confidence that the recommendation has been checked against the operational playbook.

The pain point is that time-critical dispatch planning often happens under uncertainty:

- Weather, traffic, and route risk can change the feasible delivery window.
- Cold-chain medicines require temperature-controlled resources.
- Life-critical shipments have strict SLA expectations.
- Messy shipment data can lead to invalid counts or incorrect resource planning.
- Human managers need escalation when risk becomes severe.

The original linear workflow did not contain a formal quality gate. The Self-Correction Loop turns the prototype into a more realistic operations system by forcing the plan through an audit step before report generation.

## Key Assumptions

The implementation uses the following assumptions:

- The SeeWeeS Specialty Dispatch Playbook is the authoritative source for dispatch rules, weather thresholds, SLA expectations, and data-quality policy.
- Weather risk is scored from 0 to 3 using the playbook thresholds for precipitation, wind gusts, and freezing temperature.
- A risk score of 1 requires a 10% travel-time buffer.
- A risk score of 2 requires a 25% travel-time buffer.
- A risk score of 3 requires a 40% travel-time buffer and a manager escalation step.
- Cold-chain medicines require temperature-controlled truck handling.
- Dispatch plans that may violate SLA limits must explicitly flag SLA risk.
- Invalid or excluded shipment rows must be counted, logged, and reported with reason codes.
- The audit loop should not be infinite, so the number of planner revisions is bounded by the environment variable `MAX_AUDIT_REVISIONS`, which defaults to 2.

## Data and Documentation Used

The enhanced workflow uses both the original starter data and the new enhancement artifacts:

- `data/SeeWeeS Specialty distribution.pdf`: original business context source for RAG extraction.
- `data-for-enhancement/SeeWeeS Specialty Dispatch Playbook.md`: machine-readable operational playbook.
- `data-for-enhancement/Incoming_shipments_14d_multi_corridor.csv`: enhanced shipment feed for multi-corridor planning.
- `data-for-enhancement/Resource_availability_48h.csv`: resource availability data for scarce dispatch assets.

The playbook is especially important because it provides concrete rules that can be checked during audit, including weather buffer policy, SLA classes, cold-chain requirements, data-quality exception handling, and final reporting requirements.

## Technical Methodology

### Original Architecture

The starter system followed a linear graph:

```text
pdf_context -> csv_analysis -> weather -> planner -> report -> email
```

This meant the PlannerAgent's output flowed directly into the ReportAgent. The system could generate a polished report even if the dispatch recommendation was incomplete or unsafe.

### Enhanced Architecture

We added a new `audit` node and conditional routing:

```text
pdf_context -> csv_analysis -> weather -> planner -> audit
                                                   ^      |
                                                   |      v
                                                   +--- revise

audit -> report -> email
```

The key change is the conditional edge after `audit`:

- If the plan passes audit, the graph routes to `report`.
- If the plan fails audit and retries remain, the graph routes back to `planner`.
- If the retry limit is reached, the graph routes to `report` with an audit warning instead of silently approving the plan.

This architecture makes the quality-assurance process explicit, repeatable, and inspectable.

## Agent Design

### ContextAgent

The ContextAgent extracts business rules, KPI definitions, thresholds, constraints, dispatch heuristics, and guardrails from the PDF and playbook. This creates the business context used by downstream agents.

### OpsDataAgent

The OpsDataAgent analyzes shipment data and summarizes operational findings. It also surfaces data-quality issues and anomaly signals that may affect planning.

### PlannerAgent

The PlannerAgent combines business context, operations insights, and weather risk into a dispatch recommendation. It now accepts two additional inputs:

- `prior_dispatch_plan`: the previous plan, when the loop is revising an earlier attempt.
- `audit_feedback`: specific rule failures and required fixes from the AuditAgent.

This lets the PlannerAgent revise its plan instead of starting from scratch.

### AuditAgent

The AuditAgent is the new quality gate. It reviews the PlannerAgent output against the operational rules and returns structured JSON:

```json
{
  "passed": true,
  "violations": [],
  "feedback": "Plan satisfies required playbook checks."
}
```

If violations are present, `passed` is false and the feedback is passed back to the PlannerAgent.

### ReportAgent

The ReportAgent generates the final executive-ready HTML report. It now receives the audit result, so leadership can see whether the plan passed the quality gate or requires review.

## Deterministic Guardrails

In addition to the LLM-based AuditAgent review, we added deterministic rule checks in `src/audit_rules.py`. These checks improve reliability because the most important safety rules are enforced by code rather than only by natural-language judgment.

The deterministic audit checks include:

- `WR-01`: risk score 1 requires a 10% travel-time buffer.
- `WR-02`: risk score 2 requires a 25% travel-time buffer.
- `WR-03`: risk score 3 requires a 40% travel-time buffer and escalation.
- `CC-01`: cold-chain shipments require temperature-controlled handling.
- `SLA-01`: SLA risks must be flagged.
- `DQ-EXCLUDE`: excluded or invalid rows must be counted, logged, and reported with reason codes.

The LLM AuditAgent and deterministic guardrails are combined into a single audit result. A plan passes only when the LLM audit passes and no deterministic violations are found.

## Example Self-Correction Scenario

The following example shows the logic that the Self-Correction Loop is designed to catch.

### Initial PlannerAgent Output

```text
Dispatch all shipments on the normal schedule. Monitor weather and adjust if needed.
```

### Weather Risk Input

```json
{
  "risk_score_0_3": 3,
  "risk_flags": {
    "heavy_rain_risk": true,
    "high_wind_risk": true,
    "freezing_risk": true
  }
}
```

### AuditAgent Result

```text
AuditAgent found required revisions. Update the dispatch plan before reporting:
1. [critical] WR-03: Add the +40% travel-time buffer and a named manager escalation step. Evidence: weather_risk.risk_score_0_3 is 3.
```

### Revised PlannerAgent Output

```text
Apply a +40% travel-time buffer to affected routes because the weather risk score is 3.
Escalate the dispatch plan to the duty operations manager before release.
Use temperature-controlled trucks for cold-chain shipments.
Include SLA risk flags for shipments that may exceed time-in-transit limits.
Report excluded rows with reason codes.
```

### Business Interpretation

Without the audit loop, the first plan could have reached leadership despite missing a required escalation. With the audit loop, the system catches the missing rule and routes the plan back for correction.

## Results and Validation

Validation focused on whether the new architecture can identify non-compliant plans and force correction before report generation.

Implemented validation includes:

- Unit tests for deterministic audit rules in `tests/test_audit_rules.py`.
- Syntax compilation checks across `src` and `tests`.
- A bounded retry design using `MAX_AUDIT_REVISIONS` to prevent infinite loops.
- Structured audit outputs that can be inspected in `audit_result` and `audit_history`.

The deterministic tests verify:

- A risk score of 3 fails if the plan omits the 40% buffer and escalation.
- A plan with the required weather buffer, escalation, cold-chain language, SLA flags, and exclusion reporting passes deterministic audit.
- Audit feedback includes the rule ID and required fix so the PlannerAgent can revise the plan.

The validation strategy is intentionally layered. The LLM audit provides semantic review, while deterministic checks enforce the most important playbook rules with predictable behavior.

## Business Impact

The Self-Correction Loop creates value in three ways:

1. It reduces the chance that an unsafe or incomplete dispatch plan reaches leadership.
2. It makes rule compliance visible through `audit_result` and `audit_history`.
3. It turns the agent system from a one-pass summarizer into a more realistic operational decision workflow.

For SeeWeeS, this is important because dispatch errors can affect patient care, cold-chain integrity, SLA performance, and escalation discipline. The enhanced system does not simply generate a recommendation; it checks whether the recommendation is allowed under the operating rules.

## KPIs for Evaluating the Enhancement

The project can be evaluated using both operational and system-quality KPIs:

- Audit pass rate: percentage of plans that pass the audit gate.
- First-pass compliance rate: percentage of PlannerAgent outputs that pass without revision.
- Average audit iterations: number of planner attempts required before approval.
- Critical violation count: number of critical safety violations found by the audit.
- Weather policy compliance: percentage of plans with correct risk-score buffer.
- Escalation compliance: percentage of risk score 3 plans with a manager escalation step.
- Cold-chain compliance: percentage of cold-chain plans with temperature-controlled handling.
- SLA flag completeness: percentage of plans that explicitly flag SLA risk when relevant.
- Data-quality reporting completeness: percentage of plans that report excluded rows with reason codes.

These KPIs make the quality loop measurable rather than just architectural.

## Reproducibility

To reproduce the project:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then fill in the required environment variables, especially:

- `OPENAI_API_KEY`
- Optional SMTP settings if email delivery is used
- Optional `MAX_AUDIT_REVISIONS`

Run the end-to-end flow:

```bash
python src/main.py
```

Run local validation tests:

```bash
python -m unittest discover -s tests
```

## Limitations

This enhancement improves plan quality but does not eliminate all operational risk. Current limitations include:

- The LLM-based AuditAgent can still miss subtle issues outside deterministic guardrails.
- The current deterministic rules focus on the most important project requirements, not every possible playbook rule.
- Weather data is pulled from Open-Meteo and depends on API availability.
- The planner does not yet perform a full optimization over all resource constraints.
- Human approval is not yet implemented as an interactive checkpoint.
- The report is generated as HTML, but production deployment would require dashboard integration, access control, and audit logging.

## Next Steps

With more time, the system could be extended in several ways:

- Add a Human-in-the-Loop checkpoint for risk score 3 plans.
- Expand deterministic audit coverage to include resource allocation and truck-capacity calculations.
- Persist audit history to a database for compliance review.
- Add a dashboard view showing audit iterations, rule failures, and final approval status.
- Add corridor-level weather risk and resource allocation across the full 48-hour planning window.
- Convert the audit rules into a configurable policy file so operations leaders can update thresholds without changing code.

## Conclusion

The Self-Correction Loop transforms the SeeWeeS prototype from a linear report generator into a more robust multi-agent decision system. By adding an AuditAgent, deterministic guardrails, conditional graph routing, and bounded retries, the enhanced workflow can identify and correct unsafe or incomplete dispatch plans before they become executive recommendations.

For a time-critical medicine logistics company, this is the right direction: leadership should not only receive a polished report, but a report based on a plan that has passed a documented quality gate.

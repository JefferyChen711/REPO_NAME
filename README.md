# MSBA AI Agents Demo (LangGraph + LangChain)

Multi-agent system for operations/dispatch planning:
- Reads business context & KPI definitions from a PDF (RAG)
- Analyzes ops data from CSV (KPIs + anomaly detection)
- Pulls weather forecast and derives dispatch risk
- Runs a Self-Correction / QA Audit Loop over the dispatch plan
- Produces a leadership-ready report
- Emails the report via Gmail SMTP (app password)

## Self-Correction Loop
The graph now routes:

```text
pdf_context -> csv_analysis -> weather -> planner -> audit
                                                   ^      |
                                                   |      v
                                                   +--- revise
audit -> report -> email
```

`AuditAgent` reviews the PlannerAgent output against the extracted business rules and the machine-readable dispatch playbook. If the plan misses a required rule, the graph loops back to `PlannerAgent` with concrete revision feedback before allowing the report step to run.

The audit includes deterministic guardrails for the project-critical rules:
- Weather risk score 1/2/3 requires +10%/+25%/+40% travel buffers.
- Risk score 3 also requires escalation.
- Cold-chain items require temperature-controlled truck handling.
- SLA risks must be flagged.
- Excluded/invalid rows must be counted, logged, and reported with reason codes.

To avoid infinite loops, the retry count is bounded by `MAX_AUDIT_REVISIONS` and defaults to `2`.

## Project Structure
- `data/` base input PDF + CSV
- `data-for-enhancement/` multi-corridor CSV, resource availability, and dispatch playbook
- `src/` application code
- `chroma_db/` local vector store (not committed)
- `.env` secrets (not committed)

## Setup
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# fill OPENAI_API_KEY and Gmail app password
```

Optional:

```bash
export MAX_AUDIT_REVISIONS=2
```

Run the end-to-end flow:

```bash
python src/main.py
```

The default run uses:
- `data/SeeWeeS Specialty distribution.pdf`
- `data-for-enhancement/SeeWeeS Specialty Dispatch Playbook.md`
- `data-for-enhancement/Incoming_shipments_14d_multi_corridor.csv`

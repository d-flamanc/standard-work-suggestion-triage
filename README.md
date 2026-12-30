# Standard Work Suggestion Triage

[![CI](https://github.com/d-flamanc/standard-work-suggestion-triage/actions/workflows/ci.yml/badge.svg)](https://github.com/d-flamanc/standard-work-suggestion-triage/actions/workflows/ci.yml)

People in a manufacturing plant suggest changes to **standard work** (the controlled, step-by-step
instructions for each operation) by email or from a QR-code form at their station. An LLM reads each
suggestion, triages it and drafts a redline of the affected steps. The change then goes through change
control: the right people approve it, process changes are trialed, a new revision is released, and
operators sign off on it.

Builds on the evaluation harness, tool-server framework and durable-run orchestrator from [llm-support-triage-agent](https://github.com/d-flamanc/llm-support-triage-agent).

## The design rule

**The LLM reads, classifies and drafts. Code decides who must approve, and only the orchestrator can
publish a revision.** A policy written in a prompt is a request, not a control, so everything safety-
or quality-relevant is enforced in code and tested.

| The model may | Code alone decides |
|---|---|
| Extract the document, steps, reason and evidence | Which fields a redline touches (`diff`) |
| Propose an action and a change class | The final class: the more severe of the model's and the code's, never lowered |
| Draft a redline of the target steps | Required approver roles, trial, takt and reference warnings |
| Fill the "what we understood" summary | Recipients, subjects and links; the submitter's identity; who approved; publishing |

## Architecture

```mermaid
flowchart LR
    op["Operator"] -->|email| mailbox["Shared mailbox"]
    op -->|"QR code at the station"| form["Station form"]
    mailbox --> intake["Intake<br/>parse, thread, submitter from sign-in or sender"]
    form --> intake
    intake --> triage["Triage call (LLM)<br/>extract fields, classify, draft redline"]
    triage --> tools["Tool servers (MCP)<br/>standard_work: read<br/>changes: draft, request_info, duplicate, redirect"]
    tools --> rules["standard-work (code)<br/>diff, classify, takt check,<br/>references to update, safety backstop"]
    rules --> approvals[("Approvals<br/>authenticated, first decision wins")]
    approvals --> trial["Trial<br/>process and above"]
    trial --> publish["publish_revision<br/>orchestrator only"]
    publish --> signoff["Training sign-off<br/>one row per operator"]
    triage -. "urgent_safety" .-> page["Page area supervisor and EHS"]
```

More detail: [docs/architecture.md](docs/architecture.md).

## Status

| Milestone | Scope | State |
|---|---|---|
| 1. Foundation | Layout, uv projects, CI | done |
| 2. Standard work template | Schema, models, 8 synthetic documents with pictures, tools, gauges and BOM pins, validator, renderer | done |
| 3. Change classification | `diff`, `classify`, takt, references, safety backstop | done |
| 4. Intake and triage call | Email parsing, form, LLM extraction and triage | planned |
| 5. Communication | Roster, templates, mail adapters, signed links | planned |
| 6. Offline evaluation | Golden set, scorers, judge, context experiment | planned |
| 7. Workflow agent | Tool servers, orchestrator, release gate | planned |
| 8. Service and AWS | Routes, Lambda, DynamoDB, SES, deploy scripts | planned |
| 9. Live evaluation | Agreement and KPI reports from production records | planned |
| 10. Docs and README | Final architecture and results | planned |

## Results

Nothing below has been measured yet. Every number in this README and in `docs/` will come from a run
committed to the repository. Until then each row says **not yet run** and gives the exact command.

| Stage | Question | Result | Command |
|---|---|---|---|
| Offline evaluation | Does the model pick the right action and class on about 80 synthetic suggestions? | not yet run | `cd offline-eval && uv run score.py context-full-document` |
| Offline evaluation | Does giving the model only the target steps beat the full document? | not yet run | `cd offline-eval && uv run score.py context-full-document context-target-steps` |
| Workflow suite | Does the release gate pass on the 20-case suite? | not yet run | `cd workflow && uv run run_suite.py --replay` then `uv run score.py <results file>` |
| Live evaluation | How often does the model agree with the approver's final class? | not yet run | `cd live-eval && uv run score.py --day <YYYY-MM-DD>` |

The classification rules in `standard-work/` are deterministic and are covered by tests that run in CI.

## Quick start (no keys, no AWS)

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
cd standard-work
uv sync
uv run pytest -q

# validate the synthetic documents, their pictures and their parts data, then print a sheet
uv run sw validate ../data/seed/documents --check-assets ../data/seed/documents \
                   --parts ../data/seed/parts --strict
uv run sw render ../data/seed/documents/SW-LAP-010.rev-C.yaml

# which materials does an operation consume, and where is a part used?
uv run sw bom SW-ASM-010
uv run sw where-used EX-1001

# what does a proposed revision touch, how severe is it, who must approve it?
uv run sw classify ../data/seed/documents/SW-LAP-010.rev-B.yaml \
                   ../data/seed/documents/SW-LAP-010.rev-C.yaml --model-class minor

# the urgent-safety keyword backstop
uv run sw urgent "the guard is missing on the lap plate"
```

The stages that call a model will run locally with `PROVIDER=fake`, SQLite and the local mail
adapter. Copy `.env.example` to `.env` only if you want to use a real model.

Documentation: [standard work template](docs/standard-work-template.md) ·
[change-control policy](docs/change-control-policy.md) · [architecture](docs/architecture.md)

## Repository layout

```
standard-work/   schema, Pydantic models, validator, renderer, parts and BOM, diff + classify (no LLM)
offline-eval/    golden suggestions, recorder, judge, scorers, per-slice reports, recorded fixtures
service/         intake (email, form), triage call, mail adapters, approvals API, Lambda handler, deploy
workflow/        tool servers, orchestrator, durable runs, suite, release gate
live-eval/       scoring from production records, KPIs
docs/            architecture, template, change-control policy, communication, evaluation reports
data/seed/       synthetic documents and pictures, parts and bills of material (Example Plant; EX- part numbers)
```

## Tech stack

Python 3.12 · uv (one project per folder) · Pydantic v2 · PyYAML · Jinja2 · FastAPI · Mangum · boto3 ·
google-genai (Gemini, pinned through `GEMINI_MODEL`) · pytest · GitHub Actions

All data is synthetic: "Example Plant", `EX-` part numbers, invented people.

## License

MIT. See [LICENSE](LICENSE).

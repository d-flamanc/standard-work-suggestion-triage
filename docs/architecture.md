# Architecture

People in the plant suggest changes to standard work. An LLM reads each suggestion and drafts a
redline. Code decides what the redline touches, how severe it is and who must approve it. Only the
orchestrator can publish a revision.

## Who decides what

A policy written in a prompt is a request, not a control. Everything safety- or quality-relevant is
enforced in code.

| Decision | Made by | Enforced where |
|---|---|---|
| What the suggestion is about, and a draft redline | LLM | `service/` triage call, `workflow/` `changes` tool server |
| Which fields a redline touches | Code | `standard-work/` `diff.py` |
| Change class (`minor`, `process`, `quality_critical`, `safety`) | Code, floored by the model | `standard-work/` `rules.py` and `analyze.py`; final class is the more severe of the two and code never lowers it ([policy](change-control-policy.md)) |
| Which roles must approve | Code | `rules.py` (`classify`) and `analyze.py`; roles come from the class, people come from the roster |
| Urgent safety page | Model **or** keyword backstop (OR) | `standard-work/` `safety.py` |
| Who receives each email | Roster and role table | `service/` mail layer; never the model |
| Who submitted a suggestion | Form sign-in or verified mailbox sender | `service/` intake; never the model |
| Whether a change is approved | Authenticated approvers, first decision wins | `workflow/` approvals (conditional write) |
| Publishing a revision | Orchestrator only | `workflow/` `publish_revision`, never declared to the model |

## System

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
    approvals --> notify["Notifications<br/>recipients from roster and roles"]
    publish --> notify
```

## Lifecycle of a suggestion

```mermaid
stateDiagram-v2
    [*] --> received
    received --> triaged
    triaged --> needs_info
    needs_info --> triaged: reply threaded as a comment
    triaged --> drafted
    triaged --> duplicate
    triaged --> redirected
    drafted --> in_review
    in_review --> trial: process and above
    in_review --> approved: minor
    trial --> approved
    in_review --> declined
    trial --> declined
    approved --> released
    released --> [*]
    declined --> [*]
    duplicate --> [*]
    redirected --> [*]
```

Email can create a suggestion and add comments. It can never change state, because sender addresses
can be spoofed. State changes come from authenticated approvers and from the orchestrator.

## Components

| Folder | Contents | Milestone |
|---|---|---|
| `standard-work/` | Template (JSON Schema and Pydantic v2), validator, renderer, parts and BOM reference data (`bom.py`), `diff`, `classify`, takt and reference checks, safety backstop. No LLM | 2, 3 |
| `service/` | Intake (email, form), triage call, mail adapters (local, SES, Graph), approvals API, Lambda handler, deploy scripts | 4, 5, 8 |
| `workflow/` | `standard_work` and `changes` tool servers, durable runs, approvals, trial, publish, training sign-off, suite and release gate | 7 |
| `offline-eval/` | Golden suggestions, recorder, judge, scorers, per-slice reports, recorded fixtures | 6 |
| `live-eval/` | Scoring from production records, agreement and KPI reports | 9 |
| `data/seed/` | Synthetic documents and their pictures, parts and bills of material, and, later, the roster | 2, 5 |

Each folder is its own uv project. `standard-work` is a path dependency of the others, so the same
`diff` and `classify` run in the service, the workflow and the evaluation.

## Reused from llm-support-triage-agent

| Pattern | Used for |
|---|---|
| Record every model call once as a fixture, then score many times | Offline evaluation, per-slice noise floors, verdicts of helped / hurt / cannot tell |
| FastAPI on Lambda through Mangum, one DynamoDB record per inference | Service and live evaluation |
| Minimal MCP (JSON-RPC) tool servers with allow-listed declarations | `standard_work` and `changes` servers |
| Durable runs, checkpoint every step, conditional writes, crash switch, release gate with Wilson intervals | Workflow orchestrator and release gate |

## Out of scope

Real single sign-on. Locally, `approve.py --as <user>` stands in for sign-in; deployed, each approver
uses a per-user token. SSO is the production requirement and is documented, not built.

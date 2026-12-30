# Standard Work Suggestion Triage

People on the shop floor suggest changes to standard work by email or from a QR-code form at their
station. An LLM reads each suggestion, triages it and drafts a redline of the affected steps.
The change then goes through change control: the right people approve it, process changes are
trialed, a new revision is released, and operators sign off on it.

The core design rule: **the LLM reads, classifies and drafts. Code decides who must approve, and only
the orchestrator can publish a revision.**

This repository is being built milestone by milestone; the full README lands with the first pull request.

Builds on the evaluation harness, tool-server framework and durable-run orchestrator from [llm-support-triage-agent](https://github.com/d-flamanc/llm-support-triage-agent).

## License

MIT. See [LICENSE](LICENSE).

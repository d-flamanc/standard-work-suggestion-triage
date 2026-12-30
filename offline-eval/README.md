# offline-eval

Offline evaluation of the triage call: a golden set of synthetic suggestions, a recorder that saves
every model call as a fixture, scorers, an LLM judge and per-slice noise floors. Scoring never calls
a model. Planned in milestone 6.

`standard-work` is a path dependency (`../standard-work`).

```bash
uv sync
uv run pytest
```

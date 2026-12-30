# standard-work

The standard work template and the change-control rules. No LLM, no cloud.

| Module | Purpose |
|---|---|
| `models.py` | Pydantic v2 models for a standard work document (TWI Job Instruction breakdown) and revision letters |
| `yamlio.py` | Strict YAML load and dump (duplicate keys are an error) |
| `schema.py` | The JSON Schema generated from the models, committed in `schema/` |
| `validate.py` | Validator: models, JSON Schema, lint advice, and cross-file rules |
| `library.py` | A directory of documents, found by document and revision |
| `render.py` | Printable standard work sheet (Markdown and HTML), English and Spanish |
| `metrics.py` | Operator cycle time and the takt check |
| `diff.py` | Every field path a proposed revision touches |
| `rules.py` | The change-class rule table, `classify`, and the approver roles it implies |
| `classes.py` | `ChangeClass`, approver roles by class, trial requirement |
| `analyze.py` | The entry point: final class, raised-by-code flag, cycle time vs takt, references to update |
| `safety.py` | Urgent-safety keyword backstop (English and Spanish) |
| `cli.py` | `sw validate`, `render`, `schema`, `diff`, `classify`, `urgent`, `rules` |

See [`docs/standard-work-template.md`](../docs/standard-work-template.md) and
[`docs/change-control-policy.md`](../docs/change-control-policy.md).

```bash
uv sync
uv run pytest -q
uv run sw --help
```

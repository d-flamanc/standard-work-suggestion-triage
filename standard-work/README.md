# standard-work

The standard work template and the change-control rules. No LLM, no cloud.

| Module | Purpose |
|---|---|
| `models.py` | Pydantic v2 models for a standard work document (TWI Job Instruction breakdown) |
| `validate.py` | Validator: JSON Schema, Pydantic and cross-field rules |
| `render.py` | Printable standard work sheet (Markdown and HTML) |
| `diff.py` | Every field path a proposed revision touches |
| `classify.py` | Change class, required approver roles, final class |
| `impact.py` | Cycle time against takt, references that need updating |
| `safety.py` | Urgent-safety keyword backstop |

See [`docs/standard-work-template.md`](../docs/standard-work-template.md) and
[`docs/change-control-policy.md`](../docs/change-control-policy.md).

```bash
uv sync
uv run pytest
```

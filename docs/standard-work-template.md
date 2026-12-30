# Standard work template

A standard work document is one YAML file per revision. The format follows the TWI Job Instruction
breakdown (important step, key points, reason) and adds time per step, a built-in-quality check per
step, and revision control. The models in `standard-work/src/standard_work/models.py` are the source
of truth. The JSON Schema in `standard-work/schema/standard-work.schema.json` is generated from them
and committed for editors; CI fails if the two drift apart.

## A document

```yaml
doc_id: SW-LAP-010
title: Lap and inspect seal face
area: Finishing
cell: Lapping 2
operation: 40
part_numbers: [EX-1001, EX-1002]
revision: C
status: released            # draft | in_review | trial | released | obsolete
effective: 2026-11-02
owner_role: process_engineer
takt_s: 95
standard_wip: 4
ppe: [safety glasses, cut-resistant gloves]
hazards: [pinch point at lap plate, slurry splash]
tools:
  - {id: FX-221, name: ring carrier}
  - {id: GA-0457, name: optical flat, gauge: true}
references: {pfmea: PF-118, control_plan: CP-118, drawing: EX-1001}
steps:
  - n: 6
    id: S06
    what: Check flatness                       # important step
    key_points:                                # how
      - {text: "No more than 2 light bands", type: quality, kc: true}
      - {text: "Wipe face with lint-free cloth first", type: technique}
    why: Out-of-flat faces leak in the field   # reason
    time_s: {manual: 18, auto: 0, walk: 3}
    check:                                     # built-in quality
      characteristic: face flatness
      gauge: GA-0457
      frequency: every 5th ring
      reaction: Stop, quarantine back to last good check, call lead
    image: img/sw-lap-010-06.svg
history:
  - {rev: C, date: 2026-11-02, change: Added slurry splash hazard, suggestion: SW-2026-0098}
```

The full document is `data/seed/documents/SW-LAP-010.rev-C.yaml`. Quote key-point text in flow
mappings: a comma inside an unquoted scalar ends the value.

## Fields

| Field | Type | Meaning |
|---|---|---|
| `doc_id` | `SW-` + 2-4 capitals + `-` + 3 digits | Stable identity of the document across revisions. |
| `title`, `area`, `cell` | text | What the operation is and where it runs. |
| `operation` | integer | Routing operation number. |
| `part_numbers` | list, at least one | Parts the document covers. Synthetic data uses `EX-` numbers only. |
| `revision` | one or two capitals | `A`, `B`, ... `Z`, `AA`. The next letter comes from `next_revision`. |
| `status` | enum | `draft`, `in_review`, `trial`, `released`, `obsolete`. |
| `effective` | date | Required once the status is `released` or `obsolete`. |
| `owner_role` | role | One of `area_lead`, `process_engineer`, `quality_engineer`, `ehs`. |
| `takt_s`, `standard_wip` | number, integer | Takt (greater than zero) and standard work in process. |
| `ppe`, `hazards` | lists of text | Unique entries. |
| `tools` | list | `id` (`FX-221`), `name`, and `gauge: true` for measuring equipment. Ids are unique. |
| `references` | mapping | `pfmea`, `control_plan`, `drawing`. |
| `steps` | list, at least one | See below. |
| `history` | list | One entry per revision: `rev`, `date`, `change`, and the `suggestion` ID that caused it. |
| `translations` | mapping by language | See below. |

Every model forbids unknown fields, so a typo is an error and not a silently ignored key.

### Steps

| Field | Meaning |
|---|---|
| `n` | The number printed on the sheet. Numbers must strictly increase down the list; they need not start at 1. |
| `id` | Optional stable step id (`S06`). Give every step an id or none. Ids are unique. |
| `what` | The important step. |
| `key_points` | How to do it. Each has `text`, `type` and optionally `kc: true`. |
| `why` | The reason. |
| `time_s` | `manual`, `auto`, `walk` in seconds. `auto` and `walk` default to 0. |
| `check` | Optional built-in quality check: `characteristic`, `gauge`, `frequency`, `reaction`. |
| `image` | Optional path relative to the document directory. |

A key point type is one of `safety`, `quality`, `technique`, `ergonomic`. `kc: true` marks a key
characteristic, a requirement that traces to a PFMEA or control plan item.

**Step identity.** The diff in the next stage compares revisions by step identity. That is the step
`id` when the document has ids, otherwise the number `n`. With ids, renumbering or reordering steps
is a reorder, not a rewrite of every step. Prefer ids in every document you write.

**Cycle time.** Operator cycle time is the sum of `manual` and `walk` over all steps. Machine
(`auto`) time is not operator time. `sw render` and the validator compare it with `takt_s`.

### Translations

```yaml
translations:
  es:
    title: Lapear e inspeccionar la cara del sello
    hazards: [punto de atrapamiento en el plato de lapeado, salpicaduras de pasta abrasiva]
    ppe: [lentes de seguridad, guantes resistentes a cortes]
    steps:
      - step: S06
        what: Verificar la planitud
        why: Las caras que no son planas tienen fugas en campo
        key_points: [No más de 2 bandas de luz, Limpie la cara con un paño sin pelusa primero]
```

A translation is keyed by a two-letter language code (never `en`; the document is the English text).
It holds text only, so it cannot change a type, a time, a check or a key characteristic. Key-point
texts are positional: entry `i` translates key point `i`. Lengths of `hazards`, `ppe` and `key_points`
must match the English lists when given. A sheet in a translated language falls back to the English
text field by field, so a partial translation still prints.

## Validation

```bash
cd standard-work
uv run sw validate ../data/seed/documents --check-assets ../data/seed/documents
```

Validation runs three layers and reports all of them:

1. **Models.** Types, patterns and the cross-field rules in `Document.integrity_problems`:
   all-or-none and unique step ids, increasing step numbers, unique tool ids, `check.gauge` must name
   a tool with `gauge: true`, unique `ppe`, `hazards` and `part_numbers`, `effective` required for
   released and obsolete revisions, history revisions unique and not later than the document, and the
   translation rules above.
2. **JSON Schema.** The published schema must accept what the models accept. A failure here means
   the committed schema is stale and is reported as `schema drift`.
3. **Cross-file rules** over a directory: the file is named `<doc_id>.rev-<revision>.yaml`, each
   revision appears once, a document has at most one released revision, and with `--check-assets`
   each step image exists.

Errors fail a document. Warnings are advice and fail only with `--strict`: operator cycle time over
takt, steps not numbered 1..N, a step with no key points or zero time, `kc` on a technique or
ergonomic key point, a gauge no check uses, a translation that does not cover every step, and a
released revision with no history entry. The seed documents validate with no warnings.

`sw validate` exits 0 when every file is valid and 1 otherwise, so CI can gate on it.

### Invalid examples

`standard-work/examples/invalid/` holds twelve documents, each broken in one way. The first line of
each file is `# expect: <message>`, the error the validator must report. A test runs all of them, so
a rule cannot be removed without a failing test.

| File | Rule it breaks |
|---|---|
| `unknown-field` | an undeclared field |
| `bad-doc-id` | document ID pattern |
| `missing-reason` | a step with no `why` |
| `bad-key-point-type` | key point type outside the four |
| `check-gauge-not-a-gauge` | a check that names a tool that is not a gauge |
| `released-without-effective-date` | released with no effective date |
| `steps-out-of-order` | step numbers that do not increase |
| `mixed-step-ids` | some steps with ids and some without |
| `negative-time` | a negative time |
| `duplicate-key` | the same YAML key twice (a silent overwrite in most loaders) |
| `translation-key-point-count` | a translation with the wrong number of key points |
| `zero-takt` | takt of zero |

## Rendering

```bash
uv run sw render ../data/seed/documents/SW-LAP-010.rev-C.yaml                 # Markdown to stdout
uv run sw render ../data/seed/documents/SW-LAP-010.rev-C.yaml --format html > sheet.html
uv run sw render ../data/seed/documents --format both --lang all --out rendered
```

The renderer turns a document into a printable standard work sheet: header block, PPE, hazards,
tools, the step table with key points (marked by type, and `KC` for key characteristics), reasons,
time, built-in-quality checks, references, revision history, and a sign-off block in HTML. It uses
fixed Jinja2 templates and never calls a model. HTML is autoescaped; Markdown table cells escape
`|` and newlines. `--image-base` prefixes step image URLs in HTML.

## Seed documents

`data/seed/documents/` holds eight synthetic documents across six areas, plus one obsolete revision.
Everything in them is invented for this project: the plant is "Example Plant", part numbers are
`EX-` numbers, and the steps describe generic seal-ring operations.

| Document | Area | Revisions |
|---|---|---|
| SW-LAP-010 | Finishing | B (obsolete), C (released, with Spanish) |
| SW-TRN-010 | Machining | B |
| SW-GRD-010 | Machining | A |
| SW-HTT-010 | Heat Treat | B |
| SW-ASM-010 | Assembly | D (with Spanish) |
| SW-TST-010 | Assembly | A |
| SW-MET-010 | Metrology | C |
| SW-PKG-010 | Packaging | A |

A test asserts that every part number in the seed data starts with `EX-`.

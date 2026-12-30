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
  - {id: FX-221, name: ring carrier, image: img/tools/fx-221.svg}
  - {id: TL-032, name: monochromatic light, image: img/tools/tl-032.svg}
  - {id: GA-0457, name: optical flat, gauge: true, image: img/tools/ga-0457.svg}
references:
  pfmea: PF-118
  control_plan: CP-118
  drawing: EX-1001
  bom: {EX-1001: B, EX-1002: A}              # BOM revision this document was written against
steps:
  - n: 6
    id: S06
    what: Check flatness                       # important step
    key_points:                                # how
      - {text: "No more than 2 light bands", type: quality, kc: true}
      - {text: "Wipe face with lint-free cloth first", type: technique}
    why: Out-of-flat faces leak in the field   # reason
    time_s: {manual: 18, auto: 0, walk: 3}
    tools: [TL-032]                            # non-gauge tools, by catalog id
    gauges: [GA-0457]                          # gauges, by catalog id
    check:                                     # built-in quality
      characteristic: face flatness
      gauge: GA-0457
      frequency: every 5th ring
      reaction: Stop, quarantine back to last good check, call lead
    images:                                    # one or more pictures, each with a caption
      - {src: img/sw-lap-010/s06-1.svg, caption: Wipe the face}
      - {src: img/sw-lap-010/s06-2.svg, caption: Place the flat on the face}
      - {src: img/sw-lap-010/s06-3.svg, caption: Count the light bands}
history:
  - {rev: C, date: 2026-11-02, change: Added slurry splash hazard, suggestion: SW-2026-0098}
```

The full document is `data/seed/documents/SW-LAP-010.rev-C.yaml`. Quote key-point text and
captions in flow mappings: a comma inside an unquoted scalar ends the value.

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
| `tools` | list | The document's catalog of tools, fixtures and gauges: `id` (`FX-221`), `name`, `gauge: true` for measuring equipment, and an optional photo `image`. Ids are unique. Steps refer to catalog entries by id. |
| `references` | mapping | `pfmea`, `control_plan`, `drawing`, and `bom`: the BOM revision pinned for each part number (see [Parts and bills of material](#parts-and-bills-of-material)). |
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
| `tools` | Zero or more catalog ids of **non-gauge** tools and fixtures the step uses. |
| `gauges` | Zero or more catalog ids of **gauges** the step uses. A check's own gauge counts as one of them even when it is not listed. |
| `images` | Zero or more pictures, each `src` (a path relative to the document directory) and a required `caption`. A picture may appear once per step. |

A key point type is one of `safety`, `quality`, `technique`, `ergonomic`. `kc: true` marks a key
characteristic, a requirement that traces to a PFMEA or control plan item.

### Pictures, tools and gauges

A step often needs several pictures, several tools and several gauges, and the same tool is usually
used in more than one step. So the document keeps one **catalog** (`tools`) and each step lists the
catalog ids it uses (`tools` for ordinary tools and fixtures, `gauges` for gauges). The catalog
entry holds the name and a **photo of the tool or gauge** once; every step that uses it shows the
same photo. A step's `images` are separate: pictures of the work itself, each with a caption.

- A picture path is relative, has no `..`, no scheme and no leading slash, and ends in
  `jpg`, `jpeg`, `png`, `svg`, `webp` or `gif`. `sw validate --check-assets DIR` checks that every
  picture and tool photo exists.
- A step may list only catalog ids: a tool id under `tools` must be a non-gauge entry, and a gauge id
  under `gauges` must have `gauge: true`. The validator says which list to move it to.
- The earlier single `image:` field on a step is gone. Use `images`, which needs a caption.
- Change class follows what the field does: pictures and tool photos are `minor`; the tools a step
  uses are `process`; adding or removing a gauge in a step is `quality_critical`. See
  [change-control-policy.md](change-control-policy.md).

### Parts and bills of material

A document names the parts it covers (`part_numbers`) and **pins the BOM revision** it was written
against (`references.bom`, one revision per part). What those parts are made of is not typed into
the document. It lives beside the documents as reference data, and everything else is derived:

```text
data/seed/parts/
  parts.yaml                  part master: part_no, description, make | buy, unit of measure
  bom/EX-2001.rev-A.yaml      one revision of a single-level bill of material
  bom/EX-2001.rev-B.yaml
```

Each BOM line is `component`, `qty`, `uom`, the `operation` that consumes it, and an optional
`note`. Because every line carries its operation, the "materials at operation 40" table on a sheet
is a filter of the BOM, not a second copy.

```bash
uv run sw bom SW-ASM-010          # the materials at the document's operation, from its pinned BOM
uv run sw where-used EX-1001      # documents for a part, and the parents that consume it
uv run sw validate ../data/seed/documents --parts ../data/seed/parts
```

The validator links the two sides:

- Every part number on a document must be in the part master. A part with BOM lines at the
  document's operation must have its BOM revision pinned, and the pin must exist.
- A pin behind the current BOM revision is a **warning** on a live document (not on an obsolete
  one). A pin whose revision has no lines at the document's operation is also a warning.
- BOM files must validate: no component equal to its parent, no component listed twice for one
  operation, positive quantities, every part in the master, the file named
  `<part>.rev-<revision>.yaml`, and no cycle among the current revisions.

Changing a BOM pin is a `quality_critical` change to the document. Changing the BOM itself is not
document change control; it is engineering's reference data, and the stale-pin warning is how a
document learns that it needs a new revision.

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
    tools: {FX-221: portaanillos}
    steps:
      - step: S06
        what: Verificar la planitud
        why: Las caras que no son planas tienen fugas en campo
        key_points: [No más de 2 bandas de luz, Limpie la cara con un paño sin pelusa primero]
        captions: [Limpie la cara, Coloque el plano sobre la cara, Cuente las bandas de luz]
```

A translation is keyed by a two-letter language code (never `en`; the document is the English text).
It holds text only, so it cannot change a type, a time, a check or a key characteristic. Key-point
texts are positional: entry `i` translates key point `i`, and `captions` likewise translate the
step's pictures in order. `tools` maps a catalog id to its translated name. Lengths of `hazards`,
`ppe`, `key_points` and `captions` must match the English lists when given, and a translated tool id
must exist in the catalog. A sheet in a translated language falls back to the English text field by
field, so a partial translation still prints.

## Validation

```bash
cd standard-work
uv run sw validate ../data/seed/documents --check-assets ../data/seed/documents \
  --parts ../data/seed/parts --strict
```

Validation runs three layers and reports all of them:

1. **Models.** Types, patterns and the cross-field rules in `Document.integrity_problems`:
   all-or-none and unique step ids, increasing step numbers, unique tool ids, `check.gauge` must name
   a tool with `gauge: true`, each step's `tools`, `gauges` and pictures unique and present in the
   catalog under the right list, every `references.bom` key in `part_numbers`, unique `ppe`,
   `hazards` and `part_numbers`, `effective` required for released and obsolete revisions, history
   revisions unique and not later than the document, and the translation rules above.
2. **JSON Schema.** The published schema must accept what the models accept. A failure here means
   the committed schema is stale and is reported as `schema drift`.
3. **Cross-file rules** over a directory: the file is named `<doc_id>.rev-<revision>.yaml`, each
   revision appears once, a document has at most one released revision, with `--check-assets` each
   step picture and tool photo exists, and with `--parts` the document links to the parts data as
   described above.

Errors fail a document. Warnings are advice and fail only with `--strict`: operator cycle time over
takt, steps not numbered 1..N, a step with no key points or zero time, `kc` on a technique or
ergonomic key point, a tool or gauge no step uses, a translation that does not cover every step, a
released revision with no history entry, and a stale BOM pin. The seed documents validate with no
warnings.

`sw validate` exits 0 when every file is valid and 1 otherwise, so CI can gate on it.

### Invalid examples

`standard-work/examples/invalid/` holds fifteen documents, each broken in one way. The first line of
each file is `# expect: <message>`, the error the validator must report. A test runs all of them, so
a rule cannot be removed without a failing test.

| File | Rule it breaks |
|---|---|
| `unknown-field` | an undeclared field |
| `bad-doc-id` | document ID pattern |
| `missing-reason` | a step with no `why` |
| `bad-key-point-type` | key point type outside the four |
| `check-gauge-not-a-gauge` | a check that names a tool that is not a gauge |
| `step-gauge-listed-as-tool` | a gauge listed under a step's `tools` |
| `picture-path-escapes-folder` | a picture path that climbs out with `..` |
| `bom-pin-for-uncovered-part` | a BOM pin for a part the document does not cover |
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

The renderer turns a document into a printable standard work sheet in a classic job-instruction
layout: header block, PPE and hazards, a **tools and gauges catalog with photos** (each entry shows
the steps that use it), a **materials table** for the document's operation, then the step table.
Each step row has the important step with its tools and gauges (small photo chips, gauges marked
`check` when they are the check's gauge) and its built-in-quality check under the step name, then the
key points (marked by type, and `KC` for key characteristics), the reason, the time, and a
**pictures column** on the right with every picture and its caption. After the table come references
(including the pinned BOM revisions), the revision history and, in HTML, a sign-off block. A tool
without a photo shows a neutral placeholder.

The materials table is shown only when the document pins BOM revisions and the parts data is found:
`--parts DIR` (default `SW_PARTS_DIR`, else `data/seed/parts`); `--no-parts` leaves it out. It uses
fixed Jinja2 templates and never calls a model. HTML is autoescaped; Markdown table cells escape `|`
and newlines. `--image-base` prefixes picture URLs in both formats; a missing trailing slash is added.

## Seed documents

`data/seed/documents/` holds eight synthetic documents across six areas, plus one obsolete revision.
Everything in them is invented for this project: the plant is "Example Plant", part numbers are
`EX-` numbers, and the steps describe generic seal-ring operations. The pictures and tool photos
under `data/seed/documents/img/` are simple placeholder drawings, written by
`standard-work/scripts/make_seed_images.py` (`--check` fails if one is missing or stale, and CI runs
it), so the repository carries no photographs. The parts data is in `data/seed/parts/`.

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

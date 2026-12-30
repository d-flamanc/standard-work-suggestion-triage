# Standard work template

A standard work document is one YAML file per revision. The format follows the TWI Job Instruction
breakdown (important step, key points, reason) and adds time per step, a built-in-quality check per
step, and revision control. The models in `standard-work/src/standard_work/models.py` are the source
of truth. The JSON Schema in `standard-work/schema/standard-work.schema.json` is generated from them
and committed for editors; CI fails if the two drift apart.

## A document

```yaml
doc_id: SW-LAP-010
title: Flat lap and inspect seal rings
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
hazards:
  high_energy:
    - {hazard: pinch point at lap plate, category: mechanical}
  low_energy: [slurry splash]
tools:
  - {id: FX-221, name: ring carrier, image: img/tools/fx-221.svg}
  - {id: TL-032, name: monochromatic light, image: img/tools/tl-032.svg}
  - {id: GA-0457, name: optical flat, gauge: true, image: img/tools/ga-0457.svg}
references:
  pfmea: PF-118
  control_plan: CP-118
  drawing: EX-1001
  bom: BM-118                                # link to the controlled bill of materials
steps:
  - n: 8
    id: S08
    what: Check flatness                       # important step
    key_points:                                # how
      - {text: "No more than 2 light bands", type: quality, kc: true}
      - {text: "Set the flat on a clean, dry face and press lightly", type: technique}
    why: Out-of-flat faces leak in the field   # reason
    time_s: {manual: 11, auto: 0, walk: 3}
    tools: [TL-032]                            # non-gauge tools, by catalog id
    gauges: [GA-0457]                          # gauges, by catalog id
    check:                                     # built-in quality
      characteristic: face flatness
      gauge: GA-0457
      frequency: every 5th ring
      reaction: Stop, quarantine back to last good check, call lead
    images:                                    # one or more pictures, each with a caption
      - {src: img/sw-lap-010/s08-1.svg, caption: Set the flat on the face}
      - {src: img/sw-lap-010/s08-2.svg, caption: Count the light bands}
history:
  - {rev: C, date: 2026-11-02, change: Added slurry splash hazard, suggestion: SW-2026-0098}
```

The full document is `data/seed/documents/SW-LAP-010.rev-C.yaml`, eight steps that follow a flat
lapping cycle: enable the machine, check the slurry flow, load and set separators, run the cycle,
turn the marked rings, unload and rinse, wipe and inspect, check flatness. Quote key-point text and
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
| `ppe` | list of text | Unique entries. |
| `hazards` | mapping | `high_energy` (each entry a `hazard` and one energy `category`) and `low_energy` (a list of text), each with unique entries. A hazard is on one list only. See [Hazards](#hazards). |
| `tools` | list | The document's catalog of tools, fixtures and gauges: `id` (`FX-221`), `name`, `gauge: true` for measuring equipment, and an optional photo `image`. Ids are unique. Steps refer to catalog entries by id. |
| `references` | mapping | `pfmea`, `control_plan`, `drawing` and `bom`: the IDs of the controlled documents this one links to. The bill of materials is linked, not listed (see [Bill of materials](#bill-of-materials)). |
| `steps` | list, at least one | See below. |
| `history` | list | One entry per revision: `rev`, `date`, `change`, and the `suggestion` ID that caused it. |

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
| `ppe` | Zero or more PPE entries the step needs **on top of** the document's `ppe`. Unique entries. |
| `reference` | Optional. The controlled document the step defers to for detail, such as an SOP or the part routing (`SOP-118`, `Part routing`). |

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

### Bill of materials

A document names the parts it covers (`part_numbers`) and links to the bill of materials for them
with `references.bom`, the ID of the controlled BOM document (`BM-118`), the same way it links the
PFMEA and the control plan. A sheet cannot list every part and component, so it does not try: the
BOM is owned and controlled elsewhere, and the sheet carries the link and nothing else. This system
holds no parts or BOM data.

Changing the link is a `quality_critical` change, like any other change to `references`.

### Hazards

Hazards are listed by energy: `hazards.high_energy` and `hazards.low_energy`. A hazard goes on one
list only, and either list may be empty (the sheet prints "None"). The sheet shows them as two boxes,
HIGH ENERGY and LOW ENERGY, side by side with PPE.

Each high-energy hazard also names the kind of energy it can release, in a `category`:

| `category` | Typically |
|---|---|
| `gravity` | dropped or suspended loads, falls |
| `motion` | moving vehicles and mobile equipment |
| `mechanical` | rotating machinery, stored spring or mechanical energy |
| `temperature` | hot surfaces, steam, fire |
| `pressure` | pressurized systems, explosions |
| `electrical` | electrical contact, arc flash |
| `chemical_radiation` | hazardous chemicals, radiation |
| `other` | a high-energy hazard that fits none of the above |

Low-energy hazards are plain text with no category. A high-energy entry with no category is an
error.

Where the line between high and low energy falls is the plant's EHS standard for high-energy work:
a hazard that can release enough energy to cause a serious injury or fatality, judged against the
plant's thresholds. The template does not define it and no code decides it; the author of the
document records the call and EHS reviews it, because any change to either list, or to a category,
is a `safety` change. The hazards and categories in the seed documents are invented for this
project and have not been reviewed by EHS.

### Step identity and cycle time

**Step identity.** The diff in the next stage compares revisions by step identity. That is the step
`id` when the document has ids, otherwise the number `n`. With ids, renumbering or reordering steps
is a reorder, not a rewrite of every step. Prefer ids in every document you write.

**Cycle time.** Operator cycle time is the sum of `manual` and `walk` over all steps. Machine
(`auto`) time is not operator time. `sw render` and the validator compare it with `takt_s`.

## Validation

```bash
cd standard-work
uv run sw validate ../data/seed/documents --check-assets ../data/seed/documents --strict
```

Validation runs three layers and reports all of them:

1. **Models.** Types, patterns and the cross-field rules in `Document.integrity_problems`:
   all-or-none and unique step ids, increasing step numbers, unique tool ids, `check.gauge` must name
   a tool with `gauge: true`, each step's `tools`, `gauges` and pictures unique and present in the
   catalog under the right list, unique `ppe` (document and step) and `part_numbers`, unique entries in each hazard list
   and no hazard on both lists, `effective` required for released and obsolete revisions, and
   history revisions unique and not later than the document.
2. **JSON Schema.** The published schema must accept what the models accept. A failure here means
   the committed schema is stale and is reported as `schema drift`.
3. **Cross-file rules** over a directory: the file is named `<doc_id>.rev-<revision>.yaml`, each
   revision appears once, a document has at most one released revision, and with `--check-assets`
   each step picture and tool photo exists.

Errors fail a document. Warnings are advice and fail only with `--strict`: operator cycle time over
takt, steps not numbered 1..N, a step with no key points or zero time, `kc` on a technique or
ergonomic key point, a tool or gauge no step uses, and a
released revision with no history entry. The seed documents validate with no warnings.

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
| `released-without-effective-date` | released with no effective date |
| `steps-out-of-order` | step numbers that do not increase |
| `mixed-step-ids` | some steps with ids and some without |
| `negative-time` | a negative time |
| `duplicate-key` | the same YAML key twice (a silent overwrite in most loaders) |
| `hazard-on-both-energy-lists` | one hazard listed as both high energy and low energy |
| `high-energy-without-category` | a high-energy hazard with no energy category |
| `zero-takt` | takt of zero |

## Rendering

```bash
uv run sw render ../data/seed/documents/SW-LAP-010.rev-C.yaml                 # Markdown to stdout
uv run sw render ../data/seed/documents/SW-LAP-010.rev-C.yaml --format html > sheet.html
uv run sw render ../data/seed/documents --format both --out rendered
```

The renderer turns a document into a printable standard work sheet in the classic job-instruction
layout. The top is the document title above one row of identifying fields:

| Document | Revision | Status | Effective | Area | Cell | Operation | Owner role | Takt | Standard WIP |
|---|---|---|---|---|---|---|---|---|---|

followed by a banner with the high-energy and low-energy hazards, PPE and the document's tools and gauges,
and then the step table, with the columns

| # | Important step | Key points | Reason | Time | Tools / gauges | Quality check |
|---|---|---|---|---|---|---|

A step's **pictures sit inside its Important step cell**, as small captioned thumbnails under the
step text; there is no picture section above the steps. A step's extra PPE and reference, when it
has them, print as short "Extra PPE" and "See" lines under the step text. The **Tools / gauges column** lists the tools
and the gauges the step uses, each with its photo, gauges highlighted and marked `check` when they
are the check's gauge. Key points are marked by type, and `KC` for key characteristics. After the
table come the cycle time against takt (with a warning when it is exceeded), the references (the
part numbers, PFMEA, control plan, drawing and the bill-of-materials link), the revision
history and, in HTML, a sign-off block. A tool without a photo shows a neutral placeholder.

The templates are fixed Jinja2 and never call a model. HTML is autoescaped; Markdown table cells
escape `|` and newlines. `--image-base` prefixes picture URLs in both formats; a missing trailing
slash is added.

### One-page PDF

The HTML sheet has a compact print layout (`@media print`, Letter landscape). `scripts/sheet_pdf.py`
prints a document to a PDF with headless Edge or Chrome and picks the largest zoom at which the whole
sheet still fits on one page:

```bash
uv run python scripts/sheet_pdf.py ../data/seed/documents/SW-LAP-010.rev-C.yaml --out ../SW-LAP-010.rev-C.pdf
uv run python scripts/sheet_pdf.py ../data/seed/documents/SW-LAP-010.rev-C.yaml --paper ledger --out ../SW-LAP-010.rev-C.ledger.pdf
```

`--paper` is one of `letter` (default), `legal`, `ledger`, `a4` or `a3`, always landscape. A sheet with
many steps and pictures fits a Letter page only at a small text size, so use `ledger` or `a3` when it
must be read at arm's length. The script needs a browser and is not part of CI; set `BROWSER` to use
one that is not installed in the usual place.

## Seed documents

`data/seed/documents/` holds eight synthetic documents across six areas, plus one obsolete revision.
Everything in them is invented for this project: the plant is "Example Plant", part numbers are
`EX-` numbers, and the steps describe generic seal-ring operations. The pictures and tool photos
under `data/seed/documents/img/` are simple placeholder drawings, written by
`standard-work/scripts/make_seed_images.py` (`--check` fails if one is missing or stale, and CI runs
it), so the repository carries no photographs.

| Document | Area | Revisions |
|---|---|---|
| SW-LAP-010 | Finishing | B (obsolete), C (released) |
| SW-TRN-010 | Machining | B |
| SW-GRD-010 | Machining | A |
| SW-HTT-010 | Heat Treat | B |
| SW-ASM-010 | Assembly | D |
| SW-TST-010 | Assembly | A |
| SW-MET-010 | Metrology | C |
| SW-PKG-010 | Packaging | A |

A test asserts that every part number in the seed data starts with `EX-`.

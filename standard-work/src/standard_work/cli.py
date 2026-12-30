"""``sw``: validate, render, diff and classify standard work documents.

sw validate data/seed/documents --check-assets data/seed/documents
sw render data/seed/documents/SW-LAP-010.rev-C.yaml --format html > sheet.html
sw render data/seed/documents --format both --lang all --out rendered
sw diff base.yaml proposed.yaml
sw classify base.yaml proposed.yaml --model-class minor
sw urgent "the guard is missing on the lap plate"
sw rules
sw schema --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyze import analyze
from .diff import diff
from .models import next_revision
from .render import render_html, render_markdown
from .rules import classify_change, rules_table
from .safety import urgent_safety
from .schema import SCHEMA_PATH, schema_text
from .validate import expand_paths, validate_paths
from .yamlio import load_document


def _print_report(rep, strict: bool) -> bool:
    bad = bool(rep.errors) or (strict and bool(rep.warnings))
    note = f"  ({len(rep.warnings)} warning(s))" if rep.warnings else ""
    print(f"{'FAIL' if bad else 'OK  '}  {rep.source}{note}")
    for e in rep.errors:
        print(f"      error: {e}")
    for w in rep.warnings:
        print(f"      warn:  {w}")
    return bad


def _validate(args: argparse.Namespace) -> int:
    asset_root = Path(args.check_assets) if args.check_assets else None
    reports = validate_paths(args.paths, asset_root)
    if not reports:
        print("no YAML documents found", file=sys.stderr)
        return 1
    failed = sum(_print_report(rep, args.strict) for rep in reports)
    print(f"\n{len(reports)} document file(s), {failed} failing")
    return 1 if failed else 0


def _languages(doc, lang: str) -> list[str]:
    return ["en", *sorted(doc.translations)] if lang == "all" else [lang]


def _render(args: argparse.Namespace) -> int:
    files = expand_paths([args.path])
    formats = ["md", "html"] if args.format == "both" else [args.format]
    out = Path(args.out) if args.out else None
    if out is None and (len(files) != 1 or args.format == "both" or args.lang == "all"):
        print("rendering several files, formats or languages needs --out DIR", file=sys.stderr)
        return 2
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
    for path in files:
        doc = load_document(path)
        for lang in _languages(doc, args.lang):
            for fmt in formats:
                text = (
                    render_markdown(doc, lang, image_base=args.image_base)
                    if fmt == "md"
                    else render_html(doc, lang, image_base=args.image_base)
                )
                if out is None:
                    sys.stdout.write(text)
                else:
                    suffix = "" if lang == "en" else f".{lang}"
                    target = out / f"{doc.doc_id}.rev-{doc.revision}{suffix}.{fmt}"
                    target.write_text(text, encoding="utf-8", newline="\n")
                    print(f"wrote {target}")
    return 0


def _load_pair(args: argparse.Namespace):
    return load_document(args.base), load_document(args.proposed)


def _diff(args: argparse.Namespace) -> int:
    base, proposed = _load_pair(args)
    changes = diff(base, proposed)
    if args.json:
        print(json.dumps([c.to_dict() for c in changes], indent=2, ensure_ascii=False))
        return 0
    for change in changes:
        print(f"{change.kind:<10} {classify_change(change).label:<17} {change.path}")
    print(f"\n{len(changes)} touched field path(s)")
    return 0


def _classify(args: argparse.Namespace) -> int:
    base, proposed = _load_pair(args)
    result = analyze(base, proposed, model_class=args.model_class)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        return 0
    label = result.final_class.label if result.final_class else "no change"
    print(f"{base.doc_id}: rev {base.revision} -> {next_revision(base.revision)}")
    print(f"class:        {label}")
    if result.model_class is not None:
        note = " (code raised the model's class)" if result.raised_by_code else ""
        code = result.code_class.label if result.code_class else "none"
        print(f"model class:  {result.model_class.label}; code class: {code}{note}")
    print(f"approvers:    {', '.join(result.roles) or 'none'}")
    print(f"trial:        {'required before release' if result.trial_required else 'not required'}")
    cycle = f"{result.cycle_before_s:g} s -> {result.cycle_after_s:g} s"
    print(f"cycle time:   {cycle} (takt {result.takt_after_s:g} s)")
    if result.takt_warning:
        print(f"warning:      {result.takt_warning}")
    for ref in result.references:
        print(f"update:       {ref.kind} {ref.reference or '(none on file)'}")
    print(f"touched:      {len(result.changes)} field path(s)")
    return 0


def _urgent(args: argparse.Namespace) -> int:
    text = Path(args.file).read_text(encoding="utf-8") if args.file else args.text
    decision = urgent_safety(text or "", model_says_urgent=args.model_urgent)
    if args.json:
        print(json.dumps(decision.to_dict(), indent=2, ensure_ascii=False))
    else:
        print("URGENT" if decision.urgent else "not urgent")
        for hit in decision.hits:
            print(f"  {hit.pattern} ({hit.language}): {hit.matched!r}")
    return 0


def _rules(args: argparse.Namespace) -> int:
    print(rules_table())
    return 0


def _schema(args: argparse.Namespace) -> int:
    text = schema_text()
    if args.write:
        SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
        SCHEMA_PATH.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {SCHEMA_PATH}")
        return 0
    if args.check:
        current = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else ""
        if current != text:
            print(f"{SCHEMA_PATH} is out of date: run `sw schema --write`", file=sys.stderr)
            return 1
        print(f"{SCHEMA_PATH} is current")
        return 0
    sys.stdout.write(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sw", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="validate document files or directories")
    v.add_argument("paths", nargs="+")
    v.add_argument(
        "--check-assets",
        metavar="DIR",
        help="also require step pictures and tool photos to exist under DIR",
    )
    v.add_argument("--strict", action="store_true", help="treat warnings as failures")
    v.set_defaults(func=_validate)

    r = sub.add_parser("render", help="render a printable sheet")
    r.add_argument("path", help="a document file, or a directory of them (needs --out)")
    r.add_argument("--format", choices=["md", "html", "both"], default="md")
    r.add_argument("--lang", default="en", help="en, a translated language code, or all")
    r.add_argument("--out", metavar="DIR")
    r.add_argument("--image-base", default="", help="prefix for picture URLs on the sheet")
    r.set_defaults(func=_render)

    s = sub.add_parser("schema", help="print, write or check the published JSON Schema")
    group = s.add_mutually_exclusive_group()
    group.add_argument(
        "--write", action="store_true", help="write schema/standard-work.schema.json"
    )
    group.add_argument("--check", action="store_true", help="fail if the committed schema is stale")
    s.set_defaults(func=_schema)

    d = sub.add_parser("diff", help="list every field path a proposed revision touches")
    d.add_argument("base")
    d.add_argument("proposed")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=_diff)

    c = sub.add_parser(
        "classify", help="class, approvers, trial, cycle time and references to update"
    )
    c.add_argument("base")
    c.add_argument("proposed")
    c.add_argument(
        "--model-class", metavar="CLASS", help="the class a model proposed; code never lowers it"
    )
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=_classify)

    u = sub.add_parser("urgent", help="run the urgent-safety keyword backstop on some text")
    u.add_argument("text", nargs="?", default="")
    u.add_argument("--file", metavar="PATH", help="read the text from a file instead")
    u.add_argument(
        "--model-urgent", action="store_true", help="pretend the model flagged it urgent"
    )
    u.add_argument("--json", action="store_true")
    u.set_defaults(func=_urgent)

    sub.add_parser("rules", help="print the change-class rule table as Markdown").set_defaults(
        func=_rules
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

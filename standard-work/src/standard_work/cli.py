"""``sw``: validate, render and inspect standard work documents.

sw validate data/seed/documents
sw render data/seed/documents/SW-LAP-010.rev-C.yaml --format html > sheet.html
sw render data/seed/documents --format both --lang all --out rendered
sw schema --check
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .render import render_html, render_markdown
from .schema import SCHEMA_PATH, schema_text
from .validate import expand_paths, validate_paths
from .yamlio import load_document


def _validate(args: argparse.Namespace) -> int:
    asset_root = Path(args.check_assets) if args.check_assets else None
    reports = validate_paths(args.paths, asset_root)
    if not reports:
        print("no YAML documents found", file=sys.stderr)
        return 1
    failed = 0
    for rep in reports:
        bad = bool(rep.errors) or (args.strict and bool(rep.warnings))
        failed += bad
        note = f"  ({len(rep.warnings)} warning(s))" if rep.warnings else ""
        print(f"{'FAIL' if bad else 'OK  '}  {rep.source}{note}")
        for e in rep.errors:
            print(f"      error: {e}")
        for w in rep.warnings:
            print(f"      warn:  {w}")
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
                    render_markdown(doc, lang)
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
        "--check-assets", metavar="DIR", help="also require step images to exist under DIR"
    )
    v.add_argument("--strict", action="store_true", help="treat warnings as failures")
    v.set_defaults(func=_validate)

    r = sub.add_parser("render", help="render a printable sheet")
    r.add_argument("path", help="a document file, or a directory of them (needs --out)")
    r.add_argument("--format", choices=["md", "html", "both"], default="md")
    r.add_argument("--lang", default="en", help="en, a translated language code, or all")
    r.add_argument("--out", metavar="DIR")
    r.add_argument("--image-base", default="", help="prefix for step image URLs in HTML")
    r.set_defaults(func=_render)

    s = sub.add_parser("schema", help="print, write or check the published JSON Schema")
    group = s.add_mutually_exclusive_group()
    group.add_argument(
        "--write", action="store_true", help="write schema/standard-work.schema.json"
    )
    group.add_argument("--check", action="store_true", help="fail if the committed schema is stale")
    s.set_defaults(func=_schema)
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

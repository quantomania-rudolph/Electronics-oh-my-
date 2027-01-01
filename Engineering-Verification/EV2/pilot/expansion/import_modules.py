"""Compile exact module limits from pinned manufacturer PDFs or specification pages."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "manufacturer"))
from import_sources import compile_packs, fetch, pdf_page

INVENTORY = json.loads((ROOT / "sources.json").read_bytes())


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ignore = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignore += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.ignore:
            self.ignore -= 1

    def handle_data(self, data):
        if not self.ignore and data.strip():
            self.parts.append(data.strip())


def read_page(path, page):
    if path.suffix != ".html":
        return pdf_page(path, page)
    if page != 1:
        raise ValueError("HTML sources use document locator 1")
    parser = Text()
    parser.feed(path.read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", " ".join(parser.parts))


def generate(ev1, cache):
    prior = (ROOT.parent / "manufacturer/packs/variant.json").read_bytes()
    return compile_packs(ev1, cache, INVENTORY, base=500001, read_page=read_page, prior_blobs=(prior,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ev1", "manufacturer", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch(args.manufacturer, INVENTORY)
    result = generate(args.ev1, args.manufacturer)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, blob in result.items():
        (args.out / name).write_bytes(blob)


if __name__ == "__main__":
    main()

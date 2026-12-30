#!/usr/bin/env python3
"""Retrieve the pinned manufacturer PDFs into private local staging; do not execute them."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlsplit

MANIFEST = Path(__file__).with_name("manifest.json")
DEFAULT_DIR = Path.home() / ".cache" / "electronics-oh-my" / "ev1-datasheets"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--list", action="store_true", help="Show pinned sources without downloads")
    parser.add_argument("--include-review-required", action="store_true",
                        help="Include two PDFs flagged for stale external file references; passive offline inspection only")
    args = parser.parse_args()
    rows = json.loads(MANIFEST.read_text(encoding="utf-8"))["entries"]
    if args.list:
        for r in rows:
            print(r["archive_path"], r["source_url"], r["sha256"],
                  "(review required)" if r["pdf_flagged_for_review"] else "")
        return 0
    root = args.output_dir.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    failures = 0
    for r in rows:
        if r["pdf_flagged_for_review"] and not args.include_review_required:
            print("SKIP flagged for review:", r["archive_path"])
            continue
        target = (root / r["archive_path"]).resolve()
        if root not in target.parents or target.suffix.lower() != ".pdf":
            raise ValueError("Invalid manifest path")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.stat().st_size == r["bytes"] and digest(target) == r["sha256"]:
                print("VERIFIED existing:", target)
            else:
                failures += 1
                print("FAIL existing file does not match; left unchanged:", target)
            continue
        source = urlsplit(r["source_url"])
        if source.scheme != "https" or not source.hostname or source.username or source.password:
            raise ValueError("Invalid manufacturer HTTPS URL")
        try:
            with tempfile.TemporaryDirectory(dir=target.parent) as temp:
                candidate = Path(temp) / "payload.pdf"
                proc = subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                                      "--proto", "=https", "--proto-redir", "=https", "--max-time", "90",
                                      "--max-filesize", str(r["bytes"] + 65536),
                                      "--output", str(candidate), "--write-out", "%{url_effective}",
                                      r["source_url"]], capture_output=True, text=True, check=True)
                final = urlsplit(proc.stdout.strip())
                expected = urlsplit(r["resolved_url"])
                if final.scheme != "https" or final.hostname != expected.hostname:
                    raise ValueError("Unexpected redirect host")
                with candidate.open("rb") as f:
                    if f.read(5) != b"%PDF-":
                        raise ValueError("Wrong file signature")
                if candidate.stat().st_size != r["bytes"] or digest(candidate) != r["sha256"]:
                    raise ValueError("Pinned size/hash mismatch; source may have changed")
                candidate.rename(target)
            print("VERIFIED", target)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            failures += 1
            print("FAIL", r["archive_path"], str(exc))
    return int(bool(failures))

if __name__ == "__main__":
    raise SystemExit(main())

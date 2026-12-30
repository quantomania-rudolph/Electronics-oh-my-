"""Literal-evidence gate; not a semantic datasheet extractor or review."""
from hashlib import sha256
from pathlib import Path
from decimal import Decimal
import json
import re
import subprocess
import unicodedata

def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).translate(
        str.maketrans({"−": "-", "–": "-", "µ": "μ"})).split())

def verify_row(pdf, expected_sha, page, quote, cells):
    # PDF trust comes from a separately maintained manifest, never the author.
    pdf = Path(pdf)
    if sha256(pdf.read_bytes()).hexdigest() != expected_sha:
        raise ValueError("untrusted document hash")
    if type(page) is not int or page < 1 or not quote.strip() or not cells:
        raise ValueError("invalid locator or empty evidence")
    # Passive parser, no embedded link following. Isolate untrusted PDFs.
    result = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page),
                             "-layout", str(pdf), "-"], capture_output=True,
                            text=True, check=True, timeout=30)
    snippet = normalize(quote)
    # Match a complete normalized line; no substring match against a longer row.
    if [normalize(line) for line in result.stdout.splitlines()].count(snippet) != 1:
        raise ValueError("cited row not found on page")
    # Narrow support for literal decimals (including signs and attached units).
    tokens = re.findall(r"(?<![\w.])[+-]?\d+(?:\.\d+)?(?![\d.])", snippet)
    seen = set()
    for index, value in cells:
        if type(index) is not int or not 0 <= index < len(tokens) or index in seen:
            raise ValueError("invalid or duplicate numeric cell")
        if Decimal(tokens[index]) != Decimal(value):
            raise ValueError(f"numeric mismatch at cell {index}")
        seen.add(index)
    return sha256(json.dumps([expected_sha, page, snippet, cells],
                             ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

def verify_registry_range(pdf, trusted_sha, page, registry, fact_id, cell_indices):
    """Bind the literal check to the actual B1 endpoints, not author-supplied repeats."""
    fact = registry["facts"][fact_id]
    doc = registry["documents"][fact["document_id"]]
    if doc["sha256"] != trusted_sha:
        raise ValueError("registry document does not match trusted manifest")
    q = registry["quantities"][fact["quantity_id"]]
    return verify_row(pdf, trusted_sha, page, fact["original_text"],
                      [(cell_indices[0], q["lower"]), (cell_indices[1], q["upper"])])

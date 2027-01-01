"""Rebuildable SQLite discovery index. Catalog execution uses validated Git packs."""
from collections import defaultdict
from contextlib import closing
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
import unicodedata

from catalog import TABLES, _canonical, _normalized, import_packs, load_pack


def token_key(token):
    return " ".join(unicodedata.normalize("NFC", token).casefold().split())


def digest(payload):
    return sha256(_canonical(payload).encode("utf-8")).hexdigest()


def semantic_rule(record):
    """Normalize binding names and exact thresholds without algebraic rewriting."""
    expr = record["expression"]
    limit = expr["limit"]
    if "binding" in limit:
        limit = {"slot": record["bindings"][limit["binding"]]}
    else:
        limit = dict(limit, lo=str(Fraction(limit["lo"])), hi=str(Fraction(limit["hi"])))
    expression = dict(expr, demand=record["bindings"][expr["demand"]], limit=limit)
    fields = ("activation", "selector", "severity", "quantifier", "missing", "policy")
    return _normalized({key: record[key] for key in fields if key in record} | {"expression": expression})


class Catalog:
    """Validated pack snapshot. Layer provenance stays available for every record."""

    def __init__(self, blobs, *, allow_synthetic=False):
        blobs = tuple(blobs)
        self.summary = import_packs(blobs, allow_synthetic=allow_synthetic)
        self.packs = {}
        self.records = {name: {} for tables in TABLES.values() for name in tables}
        self.owners = {}
        for blob in blobs:
            pack = _normalized(load_pack(blob))
            self.packs[pack["pack"]] = pack
            for table in TABLES[pack["library"]]:
                for record in pack[table]:
                    self.records[table][record["pin"]] = record
                    self.owners[record["pin"]] = pack["pack"]
        self.aliases = defaultdict(set)
        for pin, concept in self.records["concepts"].items():
            for alias in concept["aliases"]:
                self.aliases[(token_key(alias["token"]), alias["language"])].add(pin)
        self.duplicate_groups, self.soft_candidates = self._duplicates()

    def _duplicates(self):
        structural = defaultdict(list)
        near = defaultdict(set)
        for pin, record in sorted(self.records["rules"].items()):
            semantic = semantic_rule(record)
            pack = self.packs[self.owners[pin]]
            namespace = pack["purpose"]
            signature = digest([namespace, semantic])
            structural[signature].append(pin)
            expr = semantic["expression"]
            slot = expr["demand"]
            limit = expr["limit"]
            limit_concept = limit["slot"]["concept"] if "slot" in limit else limit["concept"]
            family = [namespace, semantic["selector"], semantic.get("policy"), expr["op"],
                      slot["concept"], slot["subject_role"], limit_concept]
            near[digest(family)].add(signature)
        groups = {signature: tuple(pins) for signature, pins in sorted(structural.items())}
        return groups, tuple(
            {"family": key, "groups": sorted(signatures), "disposition": "review_required"}
            for key, signatures in sorted(near.items()) if len(signatures) > 1
        )


_SCHEMA = """
CREATE TABLE packs(pin TEXT PRIMARY KEY, library TEXT NOT NULL, sha256 TEXT NOT NULL);
CREATE TABLE records(pin TEXT PRIMARY KEY, kind TEXT NOT NULL, pack TEXT NOT NULL,
                     scope TEXT, body TEXT NOT NULL);
CREATE INDEX facet ON records(kind, scope, pin);
CREATE TABLE aliases(token TEXT, language TEXT, pin TEXT, PRIMARY KEY(token, language, pin));
CREATE TABLE facets(name TEXT, value TEXT, pin TEXT, PRIMARY KEY(name, value, pin));
CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE VIRTUAL TABLE suggestions USING fts5(pin UNINDEXED, content, tokenize='unicode61');
"""


def rebuild(path, catalog):
    """Replace an index atomically after successful deterministic rebuild."""
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, prefix=".ev2-", delete=False) as handle:
        staged = Path(handle.name)
    try:
        with closing(sqlite3.connect(staged)) as db, db:
            db.executescript(_SCHEMA)
            db.execute("INSERT INTO metadata VALUES (?, ?)", ("catalog_sha256", catalog.summary["semantic_sha256"]))
            for pin, info in sorted(catalog.summary["packs"].items()):
                db.execute("INSERT INTO packs VALUES (?, ?, ?)", (pin, info["library"], info["sha256"]))
            for kind, records in sorted(catalog.records.items()):
                for pin, record in sorted(records.items()):
                    selector = record.get("selector", {})
                    db.execute("INSERT INTO records VALUES (?, ?, ?, ?, ?)",
                               (pin, kind, catalog.owners[pin], selector.get("scope"), _canonical(record)))
                    words = [record[key] for key in ("label", "title", "name", "rationale", "token") if key in record]
                    aliases = [alias["token"] for alias in record.get("aliases", ())]
                    db.execute("INSERT INTO suggestions VALUES (?, ?)", (pin, " ".join([pin, *words, *aliases])))
                    facets = {key: selector.get(key, ()) for key in ("classes", "roles", "variants", "scenario_modes")}
                    for field in ("activation", "severity", "dimension", "semantic_role", "state"):
                        if field in record:
                            facets[field] = (record[field],)
                    facets["source"] = sorted({source["uri"] for source in record["sources"]})
                    for field, values in facets.items():
                        db.executemany("INSERT INTO facets VALUES (?, ?, ?)", ((field, value, pin) for value in values))
            for (token, language), pins in sorted(catalog.aliases.items()):
                db.executemany("INSERT INTO aliases VALUES (?, ?, ?)", ((token, language, pin) for pin in sorted(pins)))
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def search(path, *, pin=None, kind=None, scope=None, alias=None, language=None,
           facet=None, text=None, limit=20):
    """Exact filters with optional FTS suggestions. Search cannot activate a rule."""
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError("limit must be an integer between 1 and 200")
    sql = "SELECT r.body FROM records AS r"
    clauses, parameters = [], []
    for column, value in (("pin", pin), ("kind", kind), ("scope", scope)):
        if value is not None:
            clauses.append(f"r.{column} = ?")
            parameters.append(value)
    if alias is not None:
        clauses.append("EXISTS (SELECT 1 FROM aliases a WHERE a.pin = r.pin AND a.token = ?"
                       + (" AND a.language = ?" if language else "") + ")")
        parameters.append(token_key(alias))
        if language:
            parameters.append(language)
    if facet:
        clauses.append("EXISTS (SELECT 1 FROM facets f WHERE f.pin = r.pin AND f.name = ? AND f.value = ?)")
        parameters.extend(facet)
    if text is not None:
        terms = re.findall(r"\w+", text, re.UNICODE)
        if not terms:
            return []
        sql += " JOIN suggestions ON suggestions.pin = r.pin"
        clauses.append("suggestions MATCH ?")
        parameters.append(" AND ".join(f'"{term}"' for term in terms))
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY " + ("bm25(suggestions), " if text is not None else "") + "r.pin LIMIT ?"
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return [json.loads(row[0]) for row in db.execute(sql, [*parameters, limit])]
    finally:
        db.close()

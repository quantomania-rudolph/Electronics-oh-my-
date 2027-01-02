"""Bounded agent discovery over Git-canonical EV2 packs."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import NamedTemporaryFile

from catalog_text import canonical as _canonical, digest, token_key

TAXONOMY = Path(__file__).with_name("taxonomy.json")
VIEWS = {"rules": "invariant", "dependencies": "dependency", "variants": "variant",
         "concepts": "vocabulary", "terms": "vocabulary", "policies": "component"}
SCHEMA = """
CREATE TABLE cards(pin TEXT PRIMARY KEY, view TEXT, scope TEXT, maturity TEXT,
                   summary TEXT, detail TEXT);
CREATE INDEX view_pins ON cards(view, pin);
CREATE INDEX scope_pins ON cards(scope, pin);
CREATE INDEX maturity_pins ON cards(maturity, pin);
CREATE TABLE categories(id TEXT PRIMARY KEY, body TEXT);
CREATE TABLE category_alias(term TEXT, id TEXT, PRIMARY KEY(term,id));
CREATE TABLE membership(category TEXT, pin TEXT, direct INTEGER, PRIMARY KEY(category,pin));
CREATE INDEX direct_members ON membership(category, direct, pin);
CREATE TABLE aliases(token TEXT, language TEXT, pin TEXT, PRIMARY KEY(token,language,pin));
CREATE TABLE variant_keys(term TEXT, variant TEXT, PRIMARY KEY(term,variant));
CREATE TABLE variant_rules(variant TEXT, pin TEXT, PRIMARY KEY(variant,pin));
CREATE TABLE relationships(pin TEXT, related TEXT, PRIMARY KEY(pin,related));
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT);
CREATE VIRTUAL TABLE words USING fts5(pin UNINDEXED, body, tokenize='unicode61');
"""


def taxonomy(path=TAXONOMY):
    data = json.loads(Path(path).read_bytes())
    if data["version"] != "ev2.taxonomy@1":
        raise ValueError("unsupported taxonomy version")
    nodes = data["categories"]
    closure = {}

    def parents(key, stack):
        if key in stack or key not in nodes:
            raise ValueError(f"cyclic or unknown taxonomy category: {key}")
        if key not in closure:
            ancestors = {key}
            for parent in nodes[key]["parents"]:
                ancestors.update(parents(parent, stack | {key}))
            closure[key] = ancestors
        return closure[key]

    for category in nodes:
        parents(category, set())
    for categories in [*data["classification"].values(), *data.get("artifact_classification", {}).values(),
                       *data["category_hints"].values()]:
        if set(categories) - nodes.keys():
            raise ValueError("unknown taxonomy reference")
    if set(data.get("entrypoints", ())) - nodes.keys():
        raise ValueError("unknown taxonomy entrypoint")
    if data["category_hints"].keys() - nodes.keys():
        raise ValueError("unknown taxonomy hint owner")
    return data, closure


def _card(kind, record, category_ids):
    pin = record["pin"]
    selector = record.get("selector", {})
    title = next((record[key] for key in ("title", "label", "variant", "token", "name") if key in record), pin)
    conditions = sorted({key for binding in record.get("bindings", {}).values() for key in binding.get("conditions", {})})
    return {"pin": pin, "view": ("reference" if kind == "terms" and record["state"] == "out_of_scope" else VIEWS[kind]), "title": title,
            "description": record.get("rationale", record.get("reason", title))[:150],
            "maturity": record.get("review", {}).get("state", record.get("state", "reference")),
            "scope": selector.get("scope"), "context": selector, "condition_keys": conditions,
            "categories": sorted(category_ids), "source": [
                {key: source[key] for key in ("uri", "revision", "sha256", "locator")} for source in record["sources"][:2]
            ]}


def sku_words(value):
    return re.findall(r"\w+", token_key(value))


def write_index(path, cards, data, closure, *, dataset, pin):
    """Write a derived database. Synthetic benchmarks call this without pack ingestion."""
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, prefix=".library-", delete=False) as file:
        staged = Path(file.name)
    try:
        with closing(sqlite3.connect(staged)) as db, db:
            db.executescript(SCHEMA)
            db.executemany("INSERT INTO metadata VALUES (?,?)", [("dataset", dataset), ("snapshot", pin)])
            for key, node in sorted(data["categories"].items()):
                children = sorted(item for item, entry in data["categories"].items() if key in entry["parents"])
                priority = data.get("entrypoints", ())
                body = {"id": key, **node, "children": children,
                        "entrypoint_order": priority.index(key) if key in priority else None,
                        "related_categories": data["category_hints"].get(key, [])}
                db.execute("INSERT INTO categories VALUES (?,?)", (key, _canonical(body)))
                db.executemany("INSERT INTO category_alias VALUES (?,?)",
                               [(item, key) for item in sorted({token_key(alias) for alias in (key, node["title"], *node["aliases"])})])
            present = set()
            for card, detail, aliases in cards:
                record_pin = card["pin"]
                present.add(record_pin)
                if card["view"] == "variant":
                    keys = {tuple(sku_words(detail[field])) for field in ("part", "variant")}
                    db.executemany("INSERT INTO variant_keys VALUES (?,?)", [
                        (" ".join(parts), record_pin) for parts in sorted(keys)
                        if 1 <= len(parts) <= 8 and any(char.isdigit() for part in parts for char in part)
                    ])
                elif card["view"] == "invariant":
                    db.executemany("INSERT INTO variant_rules VALUES (?,?)", [
                        (variant, record_pin) for variant in card["context"].get("variants", ())
                    ])
                memberships = set().union(*(closure[key] for key in card["categories"]))
                db.execute("INSERT INTO cards VALUES (?,?,?,?,?,?)",
                           (record_pin, card["view"], card["scope"], card["maturity"], _canonical(card), _canonical(detail)))
                db.executemany("INSERT INTO membership VALUES (?,?,?)",
                               [(key, record_pin, key in card["categories"]) for key in sorted(memberships)])
                words = [record_pin, card["title"], card["description"], *card["condition_keys"],
                         *[data["categories"][key]["title"] for key in sorted(card["categories"])],
                         *[alias[0] for alias in aliases]]
                db.execute("INSERT INTO words VALUES (?,?)", (record_pin, " ".join(words)))
                db.executemany("INSERT INTO aliases VALUES (?,?,?)",
                               [(term, language, record_pin) for term, language in
                                sorted({(token_key(token), language) for token, language in aliases})])
            for left, right in data["related_rules"]:
                if left in present and right in present:
                    db.execute("INSERT INTO relationships VALUES (?,?)", (left, right))
                    db.execute("INSERT INTO relationships VALUES (?,?)", (right, left))
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def build(path, catalog, taxonomy_path=TAXONOMY):
    data, closure = taxonomy(taxonomy_path)
    snapshot = digest(["ev2.library@3", catalog.summary, data])
    rules = catalog.records["rules"]
    if any(pin in catalog.owners and pin not in rules for pin in data["classification"]):
        raise ValueError("taxonomy classifications must point to exact invariant pins")
    artifact_categories = data.get("artifact_classification", {})
    if any(pin in rules for pin in artifact_categories):
        raise ValueError("invariant pins use invariant classifications")
    if any("@" not in pin for pin in data["classification"].keys() | artifact_categories.keys()):
        raise ValueError("taxonomy classifications require versioned rule pins")

    def rows():
        for kind, records in sorted(catalog.records.items()):
            for pin, record in sorted(records.items()):
                categories = data["classification"].get(pin, artifact_categories.get(pin, ()))
                if not categories and kind in ("dependencies", "variants"):
                    fallback = VIEWS[kind]
                    categories = (fallback,) if fallback in closure else ()
                aliases = [(item["token"], item["language"]) for item in record.get("aliases", ())]
                if kind == "terms":
                    aliases.append((record["token"], record["language"]))
                yield _card(kind, record, categories), record, aliases

    dataset = ("catalog-with-synthetic" if any(pack["purpose"] == "synthetic" for pack in catalog.packs.values())
               else "catalog")
    write_index(path, rows(), data, closure, dataset=dataset, pin=snapshot)
    return {"snapshot": snapshot, "catalog": catalog.summary, "dataset": dataset}


class Library:
    def __init__(self, path):
        self.db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
        self.metadata = dict(self.db.execute("SELECT key,value FROM metadata"))

    def close(self):
        self.db.close()

    def find(self, *, pin=None, view=None, scope=None, maturity=None, category=None, exact=False,
             text=None, alias=None, language=None, related=None, limit=20, offset=0):
        if type(limit) is not int or not 1 <= limit <= 50 or type(offset) is not int or not 0 <= offset <= 1000:
            raise ValueError("limit 1–50 and offset 0–1000 required")
        joins, where, args = [], [], []
        for name, value in (("pin", pin), ("view", view), ("scope", scope), ("maturity", maturity)):
            if value is not None:
                where.append(f"c.{name}=?")
                args.append(value)
        if category is not None:
            joins.append("JOIN membership m ON m.pin=c.pin")
            where.append("m.category=?")
            args.append(category)
            if exact:
                where.append("m.direct=1")
        if related is not None:
            joins.append("JOIN relationships r ON r.related=c.pin")
            where.append("r.pin=?")
            args.append(related)
        if alias is not None:
            condition = "a.pin=c.pin AND a.token=?"
            args.append(token_key(alias))
            if language is not None:
                condition += " AND a.language=?"
                args.append(language)
            where.append(f"EXISTS (SELECT 1 FROM aliases a WHERE {condition})")
        if text is not None:
            if len(text) > 256:
                raise ValueError("search text exceeds 256 characters")
            terms = re.findall(r"\w+", text)
            if not terms:
                return self.metadata | {"items": [], "next_offset": None}
            match = " AND ".join(f'"{term}"' for term in terms)
            if not where:
                rows = self.db.execute(
                    "SELECT c.summary FROM (SELECT pin FROM words WHERE words MATCH ? ORDER BY rank LIMIT ? OFFSET ?) "
                    "AS ranked JOIN cards c ON ranked.pin=c.pin", (match, limit + 1, offset)).fetchall()
                return self._page(rows, limit, offset)
            joins.append("JOIN words ON words.pin=c.pin")
            where.append("words MATCH ?")
            args.append(match)
        sql = "SELECT c.summary FROM cards c " + " ".join(joins)
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY " + ("bm25(words), " if text is not None else "") + "c.pin LIMIT ? OFFSET ?"
        rows = self.db.execute(sql, [*args, limit + 1, offset]).fetchall()
        return self._page(rows, limit, offset)

    def _page(self, rows, limit, offset):
        return self.metadata | {"items": [json.loads(row[0]) for row in rows[:limit]],
                                "next_offset": offset + limit if len(rows) > limit and offset + limit <= 1000 else None}

    def detail(self, pin):
        row = self.db.execute("SELECT detail FROM cards WHERE pin=?", (pin,)).fetchone()
        return self.metadata | {"record": json.loads(row[0]) if row else None}

    def browse(self, term=None):
        if term is None:
            rows = self.db.execute("SELECT body FROM categories ORDER BY id")
        else:
            rows = self.db.execute("SELECT c.body FROM category_alias a JOIN categories c ON c.id=a.id "
                                   "WHERE a.term=? ORDER BY c.id", (token_key(term),))
        categories = [json.loads(row[0]) for row in rows]
        if term is None:
            categories.sort(key=lambda node: (node["entrypoint_order"] is None, node["entrypoint_order"], node["id"]))
        for node in categories:
            counts = dict(self.db.execute("SELECT c.maturity,count(*) FROM membership m JOIN cards c ON c.pin=m.pin "
                                         "WHERE m.category=? GROUP BY c.maturity", (node["id"],)))
            node["records"] = counts
            node["executable_coverage"] = ("review_required" if counts.get("reviewed") else
                                           "candidate_only" if counts.get("candidate") else "missing")
        return self.metadata | {"categories": categories}

    def discover(self, intent, *, families=(), selected=(), subject=None, scenario=None, limit=12,
                 named=False, per_family=3, family_offset=0):
        from discovery import discover
        return discover(self, intent, families=families, selected=selected, subject=subject, scenario=scenario, limit=limit,
                        named=named, per_family=per_family, family_offset=family_offset)

    def batch(self, queries):
        if type(queries) is not list or not 1 <= len(queries) <= 25:
            raise ValueError("batch accepts 1–25 queries")
        return self.metadata | {"results": [self.find(**query) for query in queries]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("build")
    create.add_argument("database")
    create.add_argument("--pack", action="append", required=True)
    create.add_argument("--taxonomy", type=Path, default=TAXONOMY)
    create.add_argument("--allow-synthetic", action="store_true")
    find = sub.add_parser("find")
    find.add_argument("database")
    for key in ("pin", "view", "scope", "maturity", "category", "text", "alias", "language", "related"):
        find.add_argument("--" + key)
    find.add_argument("--exact", action="store_true")
    find.add_argument("--limit", type=int, default=20)
    find.add_argument("--offset", type=int, default=0)
    for command, field in (("detail", "pin"), ("browse", "term"), ("batch", "queries")):
        entry = sub.add_parser(command)
        entry.add_argument("database")
        entry.add_argument(field, nargs="?" if command == "browse" else None)
    discover = sub.add_parser("discover")
    discover.add_argument("database")
    discover.add_argument("intent")
    discover.add_argument("--family", action="append", default=[], dest="families")
    discover.add_argument("--select", action="append", default=[], dest="selected")
    discover.add_argument("--subject")
    discover.add_argument("--scenario")
    discover.add_argument("--limit", type=int, default=12)
    discover.add_argument("--named", action="store_true")
    discover.add_argument("--per-family", type=int, default=3)
    discover.add_argument("--family-offset", type=int, default=0)
    args = vars(parser.parse_args(argv))
    operation, database = args.pop("command"), args.pop("database")
    try:
        if operation == "build":
            from catalog import _read
            from index import Catalog

            catalog = Catalog(map(_read, args["pack"]), allow_synthetic=args["allow_synthetic"])
            result = build(database, catalog, args["taxonomy"])
        else:
            if operation == "batch":
                with Path(args["queries"]).open("rb") as source:
                    payload = source.read(64 * 1024 + 1)
                if len(payload) > 64 * 1024:
                    raise ValueError("query file exceeds 64 KiB")
                args["queries"] = json.loads(payload)
            with closing(Library(database)) as library:
                result = getattr(library, operation)(**args)
        print(_canonical(result))
    except (TypeError, ValueError, OSError, KeyError, sqlite3.Error) as error:
        print(_canonical({"error": str(error)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

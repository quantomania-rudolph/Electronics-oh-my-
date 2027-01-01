"""Compact discovery and inert application scaffolds."""
import json
import re

from catalog_text import token_key


def _terms(intent):
    return list(dict.fromkeys(re.findall(r"\w+", token_key(intent))))[:16]


def _category_hits(db, words):
    terms = {" ".join(words[start:end])
             for start in range(len(words)) for end in range(start + 1, min(start + 4, len(words)) + 1)}
    if not terms:
        return []
    values = sorted(terms)
    params = ",".join("?" for _ in values)
    return [row[0] for row in db.execute(
        f"SELECT DISTINCT id FROM category_alias WHERE term IN ({params}) ORDER BY id", values)]


def _family(db, family, chosen):
    row = db.execute("SELECT body FROM categories WHERE id=?", (family,)).fetchone()
    if row is None:
        raise ValueError(f"unknown discovery family: {family}")
    body = json.loads(row[0])
    rows = db.execute("SELECT m.direct,c.maturity,count(*) FROM membership m JOIN cards c ON c.pin=m.pin "
                      "WHERE m.category=? AND c.view='invariant' GROUP BY m.direct,c.maturity", (family,)).fetchall()
    direct = sum(count for exact, _, count in rows if exact)
    inherited = sum(count for exact, _, count in rows if not exact)
    proposed = sum(count for _, maturity, count in rows if maturity == "candidate")
    reviewed = sum(count for _, maturity, count in rows if maturity == "reviewed")
    shortlisted = []
    if chosen:
        params = ",".join("?" for _ in chosen)
        shortlisted = [{"pin": pin, "membership": "direct" if exact else "inherited"}
                       for pin, exact in db.execute(
                           f"SELECT pin,direct FROM membership WHERE category=? AND pin IN ({params}) ORDER BY pin",
                           (family, *chosen))]
    return {"id": family, "title": body["title"], "direct": direct, "inherited": inherited,
            "candidates": proposed, "reviewed_records": reviewed, "admission": "requires_application_review",
            "missing_direct_rule": direct == 0, "missing_candidate": proposed + reviewed == 0,
            "shortlisted": shortlisted}


def _scaffold(library, pin, subject, scenario):
    record = library.detail(pin)["record"]
    if record is None or "bindings" not in record:
        raise ValueError(f"scaffold requires an exact rule or dependency pin: {pin}")
    slots = {}
    for name, slot in sorted((record["bindings"] | record.get("outputs", {})).items()):
        concept = library.detail(slot["concept"])["record"]
        slots[name] = {"role": slot["subject_role"], "concept": slot["concept"], "unit": concept["unit"],
                       "scope": slot["scope"], "origin": slot["origin"], "context": concept["context"],
                       "conditions": slot.get("conditions", {}), "evidence": None, "lineage_sha256": None}
        if "variant" in slot:
            slots[name]["variant"] = slot["variant"]
    return {"application": {"pin": pin, "scope": record["selector"]["scope"], "subject": subject,
                            "scenario": scenario, "bindings": dict.fromkeys(slots)},
            "slots": slots, "receipts": dict.fromkeys(("rule", "observation", "overlay", "census", "application"))}


def _named(library, families, words, size, offset):
    db = library.db
    match = " OR ".join(f'"{term}"' for term in words)
    ranked, summaries = {}, []
    for family in dict.fromkeys(families):
        summary = _family(db, family, {})
        if match:
            join = "LEFT JOIN (SELECT pin,rank AS score FROM words WHERE words MATCH ?) hit ON hit.pin=c.pin"
            order = "m.direct DESC,hit.score IS NULL,hit.score,m.pin"
            args = [match]
        else:
            join, order, args = "", "m.direct DESC,m.pin", []
        rows = db.execute(
            f"SELECT c.summary,m.direct FROM membership m JOIN cards c ON c.pin=m.pin {join} "
            f"WHERE m.category=? AND c.view='invariant' ORDER BY {order} LIMIT ? OFFSET ?",
            [*args, family, size + 1, offset]).fetchall()
        listed = []
        for payload, direct in rows[:size]:
            card = json.loads(payload)
            ranked.setdefault(card["pin"], card | {"match": "named_family"})
            listed.append({"pin": card["pin"], "membership": "direct" if direct else "inherited"})
        summary["shortlisted"] = listed
        summary["next_offset"] = offset + size if len(rows) > size and offset + size <= 1000 else None
        summaries.append(summary)
    return ranked, summaries


def _result(library, shortlist, families, selected, subject, scenario):
    return library.metadata | {
        "cards": [dict(card, description=card["description"][:110], source=card["source"][:1])
                  for card in shortlist.values()],
        "families": families,
        "scaffolds": [_scaffold(library, pin, subject, scenario) for pin in dict.fromkeys(selected)],
        "unclassified_pins": [pin for pin, card in shortlist.items() if not card["categories"]],
        "admission": "advisory_discovery",
    }


def discover(library, intent, *, families=(), selected=(), subject=None, scenario=None, limit=12,
             named=False, per_family=3, family_offset=0):
    if type(intent) is not str or len(intent) > 256 or type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("discovery requires intent up to 256 characters and limit 1–20")
    if len(families) > 20 or len(selected) > 5:
        raise ValueError("at most 20 families and five explicit scaffold requests")
    db = library.db
    words = _terms(intent)
    if named:
        if (not families or type(per_family) is not int or not 1 <= per_family <= 4
                or type(family_offset) is not int or not 0 <= family_offset <= 1000):
            raise ValueError("named discovery requires families, per-family size 1–4 and offset 0–1000")
        cards, summaries = _named(library, families, words, per_family, family_offset)
        return _result(library, cards, summaries, selected, subject, scenario)
    detected = _category_hits(db, words)[:12]
    aliases = []
    if intent.strip():
        aliases = db.execute("SELECT DISTINCT c.summary FROM aliases a JOIN cards c ON c.pin=a.pin "
                             "WHERE a.token=? ORDER BY c.pin LIMIT ?", (token_key(intent), limit)).fetchall()
    cards = {}
    for row in aliases:
        item = json.loads(row[0])
        cards[item["pin"]] = item | {"match": "alias"}
    quoted = [f'"{word}"' for word in words]
    searches = [
        ("phrase", '"' + " ".join(words) + '"'),
        ("all_terms", " AND ".join(quoted)),
        ("any_term", " OR ".join(quoted)),
    ] if words else []
    for match, terms in searches:
        if len(cards) >= limit:
            break
        rows = db.execute("SELECT c.summary FROM words JOIN cards c ON c.pin=words.pin "
                          "WHERE words MATCH ? AND c.view='invariant' ORDER BY bm25(words),c.pin LIMIT ?",
                          (terms, limit)).fetchall()
        for row in rows:
            item = json.loads(row[0])
            cards.setdefault(item["pin"], item | {"match": match})
            if len(cards) == limit:
                break
    # Include exact family candidates first when a family was explicitly asked for.
    # Ordered interleaving keeps a broad branch from exhausting the whole budget.
    family_items = []
    for family in dict.fromkeys((*families, *detected)):
        exact_items = library.find(category=family, exact=True, view="invariant", limit=limit)["items"]
        broader = library.find(category=family, view="invariant", limit=min(2, limit))["items"] if not exact_items else []
        family_items.append(exact_items or broader)
    preferred = {}
    for index in range(limit):
        for items in family_items:
            if index < len(items):
                item = items[index]
                preferred.setdefault(item["pin"], cards.get(item["pin"], item | {"match": "category"}))
    exact_aliases = {pin: item for pin, item in cards.items() if item["match"] == "alias"}
    ranked = exact_aliases | preferred | {pin: item for pin, item in cards.items() if pin not in preferred}
    shortlist = dict(list(ranked.items())[:limit])
    covered = list(dict.fromkeys((*families, *detected, *(key for card in shortlist.values() for key in card["categories"]))))
    return _result(library, shortlist, [_family(db, key, shortlist) for key in covered], selected, subject, scenario)

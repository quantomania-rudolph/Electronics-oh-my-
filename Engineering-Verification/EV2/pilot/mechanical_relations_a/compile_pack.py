"""Compile source-pinned Track A reference cards and standard dependencies."""
import argparse
import hashlib
from html import unescape
import json
from pathlib import Path
import re
from fractions import Fraction
import subprocess

ROOT = Path(__file__).resolve().parent
BASE = 520000
DIMENSIONS = {"N": "force", "m": "length", "1": "dimensionless"}


def read(name):
    return json.loads((ROOT / name).read_bytes())


def render(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def article_text(blob):
    # Compare heading text across intervening OpenStax markup.
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", blob.decode())).split())


def exact(cache, source):
    blob = (cache / source["file"]).read_bytes()
    if (len(blob), hashlib.sha256(blob).hexdigest()) != (source["bytes"], source["sha256"]):
        raise ValueError(f"source pin mismatch: {source['file']}")
    return blob


def check_pdf(path, source):
    with path.open("rb") as stream:
        pin = hashlib.file_digest(stream, "sha256").hexdigest()
    if (path.stat().st_size, pin) != (source["bytes"], source["sha256"]):
        raise ValueError(f"source pin mismatch: {path.name}")


def pdf_page(path, page):
    return subprocess.check_output(
        ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(path), "-"],
        timeout=60,
    ).decode()


def verify_projections(cache, thomson_cache, facts):
    """Compare structured claims with independently parsed headings and row tokens."""
    source = facts["thomson"]["source"]
    path = thomson_cache / source["file"]
    check_pdf(path, source)
    page = pdf_page(path, 19)
    span = page.split("Max. dynamic load (Fx)", 1)[1].split("Speed @ no load", 1)[0]
    matches = re.findall(r"^\s+HDxx-B017\s+([0-9.]+) \(382\)", span, re.M)
    if "[kN (lbs)]" not in span or len(matches) != 1:
        raise ValueError("Thomson dynamic-load row or unit ambiguous")
    if (facts["thomson"]["part"], facts["thomson"]["page"]) != ("HD24-B017", 19):
        raise ValueError("Thomson exact part/page mismatch")
    prior = next(row for row in json.loads((ROOT.parent / "expansion/sources.json").read_bytes())["rules"]
                 if row["number"] == 500066)
    expected = Fraction(matches[0]) * 1000
    if Fraction(facts["thomson"]["dynamic_axial_force_N"]) != expected or prior["bounds"] != ["0", str(expected)]:
        raise ValueError("Thomson dynamic-load numeric projection mismatch")

    bearing = facts["nsk"]
    source = read("sources.json")[bearing["source"]]
    path = cache / source["file"]
    check_pdf(path, source)
    page = pdf_page(path, 177)
    if (bearing["part"], bearing["page"]) != ("6204 (open type, no suffix)", 177):
        raise ValueError("NSK exact part/page mismatch")
    if not all(label in page for label in ("Boundary Dimensions", "Basic Load Ratings", "Shielded")):
        raise ValueError("NSK bearing table columns missing")
    row = re.findall(r"^\s+(\d+)\s+(\d+)\s+1\s+(\d+ \d+)\s+(\d+ \d+)\s+[^\n]*?\b6204\s+ZZ\b", page, re.M)
    if len(row) != 1:
        raise ValueError("NSK 6204 bearing row ambiguous")
    od, width, dynamic, static = row[0]
    expected = {"outer_diameter_m": Fraction(int(od), 1000), "width_m": Fraction(int(width), 1000),
                "dynamic_radial_rating_N": Fraction(dynamic.replace(" ", "")),
                "static_radial_rating_N": Fraction(static.replace(" ", ""))}
    for field, value in expected.items():
        if Fraction(bearing[field]) != value:
            raise ValueError(f"NSK 6204 numeric projection mismatch: {field}")


def pack(library, index, groups, rejections=()):
    trace = [
        {"source": row["sources"][0], "decision": "accepted",
         "reason": "Catalog discovery only; execution admission is separate.", "target": row["pin"]}
        for rows in groups.values() for row in rows
    ]
    return dict(schema_version="ev2.catalog@1", pack=f"EOM-P-{BASE + index}@1", library=library,
                purpose="catalog", import_={"adapter": f"EOM-A-{BASE + 1}@1", "revision": "1",
                                           "trace": trace + list(rejections)}, **groups)


def generate(cache):
    sources = read("sources.json")
    articles = {key: article_text(exact(cache, source)) for key, source in sources.items()
                if source["file"].endswith(".html")}
    pages = {}
    for key, source in sources.items():
        if source["file"].endswith(".pdf"):
            check_pdf(cache / source["file"], source)
    terms, concepts, dependencies, rejected = [], [], [], []
    taxonomy = {"categories": {}, "artifact_classification": {}, "category_hints": {}}
    family_names = {
        "statics": ("Mechanical statics and load paths", "mechanical.strength", ["statics", "reaction", "load path"]),
        "joints": ("Joint and linkage kinematics", "mechanical.geometry", ["pin joint", "lever", "linkage"]),
        "mounts": ("Mounting and section deformation", "mechanical.strength", ["mount", "stiffness", "shear"]),
        "dynamics": ("Inertial, contact and energy loads", "mechanical.dynamics", ["inertia", "friction", "energy"]),
    }
    for key, (title, parent, aliases) in family_names.items():
        taxonomy["categories"]["mechanical.a." + key] = dict(title=title, parents=[parent], aliases=aliases,
                                                               description="Track A mechanical relationships.")
    for index, row in enumerate(read("relations.json"), 1):
        key, anchor = row["source"], row["anchor"]
        if "page" in row:
            page_key = (key, row["page"])
            if page_key not in pages:
                pages[page_key] = " ".join(pdf_page(cache / sources[key]["file"], row["page"]).split())
            text = pages[page_key]
            locator = f"Physical PDF page {row['page']}, {anchor}"
        else:
            text, locator = articles[key], anchor
        if anchor.casefold() not in text.casefold():
            raise ValueError(f"source locator missing: {key}: {anchor}")
        source = sources[key]
        cite = {field: source[field] for field in ("uri", "revision", "sha256", "license")}
        cite.update(locator=locator, native_id=f"mech-a-{index}", method="manual")
        basis = row["basis"]
        if "operator" in row:
            pin = f"EOM-D-{BASE + index}@1"
            expect = {"scope_basis": row["scope_basis"]}
            groups = {"bindings": {}, "outputs": {}}
            for serial, (role, unit, kind, direction) in enumerate(row["roles"], 1):
                concept = f"EOM-Q-{BASE + 10 * index + serial}@1"
                context = dict(kind=kind, rating="model_derived", time_basis="steady_state", conditions=expect)
                concepts.append(dict(pin=concept, dimension=DIMENSIONS[unit], unit=unit, semantic_role=role,
                                     label=role.replace("_", " "), aliases=[], context=context,
                                     sources=[cite | {"native_id": f"mech-a-{index}:{role}"}]))
                groups[direction][role] = dict(scope="relation", concept=concept, subject_role=role,
                                               origin="reviewed_derived", conditions=expect)
            dependencies.append(dict(pin=pin, title=row["title"], sources=[cite], rationale=basis,
                                     selector={"scope": "relation"}, definition=f"mech_a_relation_{index}@1",
                                     operator=row["operator"], review={"state": "candidate",
                                     "reason": "Scenario, incidence, signs and supplied inputs require review."}, **groups))
        else:
            pin = f"EOM-T-{BASE + index}@1"
            terms.append(dict(pin=pin, token=row["title"], language="en", source_unit="reference-only",
                              state="out_of_scope", candidates=[], reason=basis, sources=[cite],
                              reviewer="Builder scope disposition; reference only."))
            rejected.append(dict(source=cite | {"native_id": f"mech-a-{index}:execution"},
                                 decision="rejected", reason="No exact standard adapter and reviewed configuration. " + basis))
        taxonomy["artifact_classification"][pin] = ["mechanical.a." + row["family"]]
    packs = {
        "references.json": pack("vocabulary", 1, {"terms": terms, "concepts": concepts}, rejected),
        "dependency.json": pack("dependency", 2, {"dependencies": dependencies}),
    }
    for payload in packs.values():
        payload["import"] = payload.pop("import_")
    return {name: render(payload) for name, payload in packs.items()}, render(taxonomy)


def merge_taxonomy(base, extension):
    for key, value in extension.items():
        target = base.setdefault(key, {})
        if target.keys() & value.keys():
            raise ValueError(f"taxonomy extension conflicts: {key}")
        target.update(value)
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--thomson-cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT)
    args = parser.parse_args()
    verify_projections(args.cache, args.thomson_cache, read("part-facts.json"))
    packs, taxonomy = generate(args.cache)
    (args.out / "packs").mkdir(parents=True, exist_ok=True)
    for name, contents in packs.items():
        (args.out / "packs" / name).write_bytes(contents)
    (args.out / "taxonomy-extension.json").write_bytes(taxonomy)


if __name__ == "__main__":
    main()

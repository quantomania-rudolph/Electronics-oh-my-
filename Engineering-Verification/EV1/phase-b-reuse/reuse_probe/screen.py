"""Independent fixed-window diagnostic, not a circuit or safety verifier."""
from decimal import Decimal, InvalidOperation
from pathlib import Path
import json

def containment(demand, rating):
    """Return PASS/FAIL/UNKNOWN for *numeric containment only*.

    Inputs must be finite decimal strings in the same, already resolved unit.
    Missing, malformed or inverted intervals are not evidence of compliance.
    """
    try:
        if not isinstance(demand, (tuple, list)) or not isinstance(rating, (tuple, list)):
            return "UNKNOWN"
        values = (*demand, *rating)
        if len(demand) != 2 or len(rating) != 2:
            return "UNKNOWN"
        if not all(isinstance(v, str) for v in values):
            return "UNKNOWN"
        a, b, lo, hi = map(Decimal, values)
        if not all(v.is_finite() for v in (a, b, lo, hi)):
            return "UNKNOWN"
        if a > b or lo > hi:
            return "UNKNOWN"
        return "PASS" if lo <= a and b <= hi else "FAIL"
    except (TypeError, ValueError, InvalidOperation):
        return "UNKNOWN"

def corpus_results(directory):
    """Evaluate fixture facts, retaining applicability as unqualified."""
    path = Path(directory)
    facts = json.loads((path / "source_facts.json").read_text())
    models = json.loads((path / "electronic_models.json").read_text())
    for model in models:
        for i, check in enumerate(model["checks"]):
            fact = facts.get(check["fact"])
            label = "UNKNOWN" if fact is None else containment(
                (check.get("low"), check.get("high")),
                (fact.get("lower"), fact.get("upper")))
            yield (model["id"], i, label, check["expected"], "UNQUALIFIED")

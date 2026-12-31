"""Exact, source-scoped translation of reviewed observations into quantity candidates."""
from fractions import Fraction
from hashlib import sha256
import re

from index import digest, token_key
from review import validate_observation

_EXACT = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+|/[1-9][0-9]*)?")
_SCOPE = {"design", "component", "port", "net", "relation"}


def exact(token):
    if type(token) is not str or len(token) > 128 or not _EXACT.fullmatch(token):
        raise ValueError("expected bounded fixed-point or rational string")
    return Fraction(token)


def encloses_context(observed, expected):
    """Extra explicit conditions are allowed only where the expected record permits them."""
    for name, value in expected.items():
        supplied = observed.get(name)
        if name == "conditions":
            if not isinstance(supplied, dict) or any(supplied.get(k) != v for k, v in value.items()):
                return False
        elif supplied != value:
            return False
    return True


def artifact_verified(source, artifacts):
    pin = source["sha256"]
    content = artifacts.get(pin)
    return type(content) is bytes and sha256(content).hexdigest() == pin


def convert(lo, hi, unit, canonical_unit, kind):
    # Reuse the accepted EV1 unit conversion table including absolute/delta Celsius.
    from registry import _ORIGINAL_UNITS, UNIT_DIMENSIONS

    target, factor = _ORIGINAL_UNITS.get(unit, (unit, "1"))
    if target != canonical_unit or target not in UNIT_DIMENSIONS or (unit == "degC" and kind == "signed"):
        raise ValueError("incompatible source unit or quantity kind")
    first, last = exact(lo), exact(hi)
    if first > last:
        raise ValueError("reversed source bounds")
    offset = Fraction("273.15") if unit == "degC" and kind == "absolute" else Fraction(0)
    return first * Fraction(factor) + offset, last * Fraction(factor) + offset


def observation_pin(term, observation):
    """Digest the precise semantic review subject, including selected numeric cells."""
    return digest(["ev2-term-observation@1", term, observation])


def translate(catalog, observation, *, artifacts, trusted_observations=()):
    """Return a disposition; a literal match never grants semantic authority."""
    validate_observation(observation)
    token = observation["token"]
    language = observation["language"]
    source = observation["source"]
    candidates = sorted(catalog.aliases.get((token_key(token), language), ()))
    result = {"state": "unknown", "token": token, "source": source, "candidates": candidates}
    terms = [entry for entry in catalog.records["terms"].values()
             if entry["token"] == token and entry["language"] == language and source in entry["sources"]]
    if len(terms) != 1:
        return dict(result, state="ambiguous" if len(terms) > 1 or len(candidates) > 1 else "unknown",
                    reason="multimatch" if len(terms) > 1 else "unreviewed_source_token")
    term = terms[0]
    result.update(candidates=term["candidates"], term=term["pin"])
    if term["state"] != "mapped":
        return dict(result, state=term["state"], reason=term["reason"])
    context = observation["context"]
    concept = catalog.records["concepts"][term["candidates"][0]]
    if not encloses_context(context, term["context"]) or not encloses_context(context, concept["context"]):
        return dict(result, reason="semantic_context_mismatch")
    scope = observation["scope"]
    if scope not in _SCOPE or not observation.get("subject") or not observation.get("scenario"):
        return dict(result, reason="missing_scope")
    if observation["unit"] != term["source_unit"]:
        return dict(result, reason="original_unit_mismatch")
    if observation.get("uncertainty") != "enclosed":
        return dict(result, reason="unresolved_uncertainty")
    try:
        bounds = convert(observation["lo"], observation["hi"], observation["unit"],
                         concept["unit"], context["kind"])
    except ValueError:
        return dict(result, reason="invalid_quantity")
    if source["method"] == "synthetic" or not artifact_verified(source, artifacts):
        return dict(result, reason="source_unverified")
    receipt = observation_pin(term, observation)
    if receipt not in trusted_observations:
        return dict(result, reason="semantic_review_unverified", review_subject=receipt)
    identity = [concept["pin"], scope, observation["subject"], observation["scenario"], context]
    return dict(result, state="mapped", reason="reviewed_exact_observation",
                review_subject=receipt, quantity_id=digest(["ev2-quantity@1", identity]),
                concept=concept["pin"], scope=scope, subject=observation["subject"],
                scenario=observation["scenario"], context=context, canonical_unit=concept["unit"],
                bounds=[str(value) for value in bounds],
                original={key: observation[key] for key in ("lo", "hi", "unit", "cells", "uncertainty")})

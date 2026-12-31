"""EV1 B4 baseline: explicit numerical adapters over B3 declared relationships.

Exact rational interval endpoints enclose results of these elementary interval
operations; they don't imply exact physical inputs. No implicit wiring model,
automatic inverse, iterative solver, execution of graph-provided code, or safety
verdict. Custom Python callables are trusted, independently reviewed code, not
sandboxed. Cold recomputation is the correctness baseline; an optional bounded
numerical memo reuses only explicitly registered standard-adapter arithmetic.
"""
from collections import OrderedDict, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from heapq import heappop, heappush
import json
import re
from threading import Lock
from types import MappingProxyType

from dependency_graph import DependencyGraph, BLOCKING_EVIDENCE
from registry import RegistrySnapshot, quantity_bounds, quantity_evidence_status, quantity_availability

MAX_ENDPOINT_BITS = 4096
MAX_CACHE_ENTRIES = 4096
MAX_CACHE_ROLES = 128


class DomainError(ValueError):
    """An operation has no valid enclosure under its declared input domain."""


def _bounded_fraction(value):
    if type(value) not in (Fraction, int, Decimal, str):
        raise DomainError("endpoint must be an exact Fraction, int, Decimal or string")
    # Avoid accepting arbitrarily long or exponentially represented literals.
    if type(value) is str and (len(value) > 2600 or "e" in value.lower()):
        raise DomainError("endpoint literal exceeds the exact arithmetic budget")
    if type(value) is Decimal and (not value.is_finite() or abs(value.as_tuple().exponent) > 1250
                                   or len(value.as_tuple().digits) > 1250):
        raise DomainError("endpoint decimal exceeds the exact arithmetic budget")
    try:
        exact = Fraction(value)
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise DomainError("invalid exact endpoint") from exc
    if max(exact.numerator.bit_length(), exact.denominator.bit_length()) > MAX_ENDPOINT_BITS:
        raise DomainError("exact arithmetic endpoint budget exceeded")
    return exact


@dataclass(frozen=True, init=False, slots=True)
class Interval:
    lo: Fraction
    hi: Fraction

    def __init__(self, lo, hi):
        if hasattr(self, "lo"):
            raise TypeError("Interval is already initialized")
        lo, hi = _bounded_fraction(lo), _bounded_fraction(hi)
        if lo > hi:
            raise DomainError("lower endpoint exceeds upper endpoint")
        object.__setattr__(self, "lo", lo)
        object.__setattr__(self, "hi", hi)

    def __add__(self, other):
        if type(other) is not Interval:
            return NotImplemented
        return Interval(self.lo + other.lo, self.hi + other.hi)

    def __sub__(self, other):
        if type(other) is not Interval:
            return NotImplemented
        return Interval(self.lo - other.hi, self.hi - other.lo)

    def __mul__(self, other):
        if type(other) is not Interval:
            return NotImplemented
        corners = (self.lo * other.lo, self.lo * other.hi,
                   self.hi * other.lo, self.hi * other.hi)
        return Interval(min(corners), max(corners))

    def __truediv__(self, other):
        if type(other) is not Interval:
            return NotImplemented
        if other.lo <= 0 <= other.hi:
            raise DomainError("denominator interval includes zero")
        return self * Interval(1 / other.hi, 1 / other.lo)

    def intersection(self, other):
        if type(other) is not Interval:
            raise DomainError("intersection requires interval")
        lo, hi = max(self.lo, other.lo), min(self.hi, other.hi)
        if lo > hi:
            raise DomainError("empty intersection")
        return Interval(lo, hi)


MAX_AFFINE_SYMBOLS = 32


@dataclass(frozen=True, init=False, slots=True)
class AffineForm:
    """Exact affine expression plus an uncorrelated symmetric error enclosure."""

    interval: Interval
    _center: Fraction
    _terms: tuple
    _error: Fraction

    def __init__(self, interval):
        if hasattr(self, "interval"):
            raise TypeError("AffineForm is already initialized")
        if type(interval) is not Interval:
            raise TypeError("AffineForm requires an Interval")
        center = (interval.lo + interval.hi) / 2
        object.__setattr__(self, "interval", interval)
        object.__setattr__(self, "_center", center)
        object.__setattr__(self, "_terms", ())
        object.__setattr__(self, "_error", interval.hi - center)

    @classmethod
    def _build(cls, enclosure, center, terms, error):
        terms = {key: value for key, value in terms.items() if value}
        if len(terms) > MAX_AFFINE_SYMBOLS:
            return cls(enclosure)
        try:
            _bounded_fraction(center)
            _bounded_fraction(error)
            radius = error + sum(abs(_bounded_fraction(value)) for value in terms.values())
            hull = Interval(center - radius, center + radius)
        except DomainError:
            return cls(enclosure)
        form = cls(enclosure.intersection(hull))
        object.__setattr__(form, "_center", center)
        object.__setattr__(form, "_terms", tuple(sorted(terms.items())))
        object.__setattr__(form, "_error", error)
        return form

    @property
    def lo(self):
        return self.interval.lo

    @property
    def hi(self):
        return self.interval.hi

    @staticmethod
    def _coerce(other):
        if type(other) is AffineForm:
            return other
        if type(other) is Interval:
            return AffineForm(other)
        raise TypeError("expected AffineForm or Interval")

    def _linear(self, other, subtract=False):
        other = self._coerce(other)
        sign = -1 if subtract else 1
        terms = dict(self._terms)
        for key, value in other._terms:
            terms[key] = terms.get(key, 0) + sign * value
        enclosure = self.interval - other.interval if subtract else self.interval + other.interval
        return self._build(enclosure, self._center + sign * other._center,
                           terms, self._error + other._error)

    def __add__(self, other):
        return self._linear(other)

    __radd__ = __add__

    def __sub__(self, other):
        return self._linear(other, subtract=True)

    def __rsub__(self, other):
        return self._coerce(other) - self

    def __mul__(self, other):
        other = self._coerce(other)
        enclosure = self.interval * other.interval
        # Expand (a+dx)(b+dy). Keep the first-order shared terms and
        # bound the remaining product by sup|dx| * sup|dy|.
        a, b = self._center, other._center
        terms = {key: b * value for key, value in self._terms}
        for key, value in other._terms:
            terms[key] = terms.get(key, 0) + a * value
        dx = max(abs(self.lo - a), abs(self.hi - a))
        dy = max(abs(other.lo - b), abs(other.hi - b))
        error = abs(b) * self._error + abs(a) * other._error + dx * dy
        return self._build(enclosure, a * b, terms, error)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self._coerce(other)
        if other.lo == other.hi and other.lo:
            divisor = other.lo
            enclosure = self.interval / other.interval
            return self._build(enclosure, self._center / divisor,
                               {key: term / divisor for key, term in self._terms},
                               self._error / abs(divisor))
        return AffineForm(self.interval / other.interval)

    def __rtruediv__(self, other):
        return self._coerce(other) / self

    def intersection(self, other):
        return AffineForm(self.interval.intersection(self._coerce(other).interval))


def _endpoint_key(interval):
    """Immutable exact representation; never retain report Interval objects."""
    return (interval.lo.numerator, interval.lo.denominator,
            interval.hi.numerator, interval.hi.denominator)


class PropagationCache:
    """Optional, in-process bounded LRU for standard-adapter arithmetic only.

    This is deliberately *not* a dependency graph, evidence, applicability or
    report cache. All of those are regenerated on every propagation. The cache
    stores exact primitive endpoint tuples; failures and custom adapters never
    enter it. Individual cache operations are protected for concurrent readers;
    duplicate in-flight evaluations are benign. Eviction is deterministic for
    a fixed sequential request stream; concurrency may change hit statistics.
    No persistence, no public injection interface, not a security sandbox.
    """
    __slots__ = ("_max_entries", "_entries", "_hits", "_misses", "_evictions", "_lock")

    def __init__(self, max_entries=1024):
        if hasattr(self, "_lock"):
            raise TypeError("PropagationCache is already initialized")
        if type(max_entries) is not int or not 1 <= max_entries <= MAX_CACHE_ENTRIES:
            raise ValueError(f"max_entries must be an integer in [1, {MAX_CACHE_ENTRIES}]")
        self._max_entries = max_entries
        self._entries = OrderedDict()
        self._hits = self._misses = self._evictions = 0
        self._lock = Lock()

    def stats(self):
        with self._lock:
            return {"hits": self._hits, "misses": self._misses,
                    "entries": len(self._entries), "evictions": self._evictions,
                    "max_entries": self._max_entries}

    def clear(self):
        """Reset stored arithmetic and counters (quiesce callers if needed)."""
        with self._lock:
            self._entries.clear()
            self._hits = self._misses = self._evictions = 0

    def _get(self, key):
        with self._lock:
            if key not in self._entries:
                self._misses += 1
                return None
            self._hits += 1
            raw = self._entries[key]
            self._entries.move_to_end(key)
        # Materialize fresh intervals. The common output validation path still
        # checks the role set, type, domain and bounds before atomic publication.
        return {role: Interval(Fraction(ln, ld), Fraction(hn, hd))
                for role, ln, ld, hn, hd in raw}

    def _put(self, key, outputs):
        raw = tuple((role, *_endpoint_key(interval)) for role, interval in sorted(outputs.items()))
        with self._lock:
            self._entries[key] = raw
            self._entries.move_to_end(key)
            if len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
                self._evictions += 1


def _canonical(value):
    if isinstance(value, Mapping):
        return {key: _canonical(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return sorted(value)
    return value


def _digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":")).encode("utf-8")).hexdigest()


def _definition(snapshot, definition_id):
    if type(snapshot) is not RegistrySnapshot:
        raise ValueError("adapter requires registry snapshot")
    definition = snapshot.data["definitions"].get(definition_id)
    if not definition or definition["kind"] != "relation":
        raise ValueError("unknown relation definition")
    return definition


def _definition_digest(snapshot, definition_id):
    return _digest({"domain": "ev1-adapter-definition-v1", "id": definition_id,
                    "definition": _canonical(_definition(snapshot, definition_id))})


@dataclass(frozen=True, init=False, slots=True)
class Adapter:
    definition_id: str
    revision: int
    definition_digest: str
    operation: str
    version: int
    source: str
    domain: str
    oracle: str
    digest: str
    implementation_fingerprint: str | None
    manifest: Mapping
    evaluate: object

    def __init__(self, *args, **kwargs):
        raise TypeError("Adapter is factory-only; use standard_adapter or custom_adapter")


def _new_adapter(snapshot, definition_id, operation, evaluate, *, source, domain,
                 oracle, version, manifest, implementation_fingerprint=None):
    definition = _definition(snapshot, definition_id)
    if type(version) is not int or version < 1:
        raise ValueError("adapter version must be a positive integer")
    if not callable(evaluate):
        raise ValueError("adapter requires callable reviewed code")
    if any(type(item) is not str or not item.strip() or len(item) > 4096
           for item in (source, domain, oracle)):
        raise ValueError("adapter source/domain/oracle metadata required")
    definition_digest = _definition_digest(snapshot, definition_id)
    digest = _digest({"domain": "ev1-adapter-v1", "definition": definition_digest,
                      "operation": operation, "version": version, "source": source,
                      "input_domain": domain, "oracle": oracle, "manifest": manifest,
                      "implementation_fingerprint": implementation_fingerprint})
    adapter = object.__new__(Adapter)
    frozen_manifest = MappingProxyType({
        key: MappingProxyType(dict(item)) if isinstance(item, Mapping) else item
        for key, item in manifest.items()
    })
    for key, item in (
        ("definition_id", definition_id), ("revision", definition["revision"]),
        ("definition_digest", definition_digest), ("operation", operation), ("version", version),
        ("source", source), ("domain", domain), ("oracle", oracle), ("digest", digest),
        ("implementation_fingerprint", implementation_fingerprint), ("manifest", frozen_manifest),
        ("evaluate", evaluate),
    ):
        object.__setattr__(adapter, key, item)
    return adapter


def custom_adapter(snapshot, definition_id, *, source, domain, oracle, evaluate,
                   implementation_fingerprint, version=1, affine=False):
    """Register reviewed code, not source text. Caller guarantees purity and domain.

    A reviewer-supplied artifact SHA-256 pins the asserted implementation.
    It is not runtime authentication of arbitrary Python code or closure/global
    state. Use a fresh fingerprint and version for material code changes. This
    API is local trusted code only; no untrusted input becomes a callable.
    """
    if type(implementation_fingerprint) is not str or not re.fullmatch("[0-9a-f]{64}", implementation_fingerprint):
        raise ValueError("reviewed custom implementation SHA-256 fingerprint required")
    manifest = {"callable": f"{getattr(evaluate, '__module__', '?')}.{getattr(evaluate, '__qualname__', '?')}"}
    if type(affine) is not bool:
        raise ValueError("affine must be a bool")
    if affine:
        manifest["affine"] = True
    return _new_adapter(snapshot, definition_id, "custom", evaluate, source=source, domain=domain,
                        oracle=oracle, version=version, manifest=manifest,
                        implementation_fingerprint=implementation_fingerprint)


# Role names are operation-specific and must either match literally or be
# supplied by the author in a bijective explicit role map. No role-name guessing.
_ROLE_DEFAULTS = {
    "difference": ("a", "b", "out"),
    "identity": ("i", "o"),
    "current_sum": ("a", "b", "total"),
    "power_vi": ("v", "i", "p"),
    "reverse_pv": ("p", "v", "i"),
    "converter": ("pin", "eta", "pout", "loss"),
    "intersection": ("a", "b", "out"),
    "thermal_add": ("ambient", "rise", "hot"),
    "fulcrum": ("force", "ratio", "out"),
}
_PRESET_DOMAINS = {
    "difference": "Same typed operands; signed result, or delta for absolute temperature.",
    "identity": "Identical canonical unit dimension and kind; no conversion.",
    "current_sum": "Declared current magnitudes nonnegative, or signed consistently; sum independent bounds.",
    "power_vi": "P=VI, canonical V/A/W; absolute operands are nonnegative; signed allowed.",
    "reverse_pv": "Explicit I=P/V, V interval excludes zero; absolute operands nonnegative.",
    "converter": "Directional input power >=0 and 0<=efficiency<=1; Pout=Pin*eta and loss=Pin*(1-eta).",
    "intersection": "Same dimension and kind; nonempty intersection.",
    "thermal_add": "Absolute Kelvin plus Kelvin difference; absolute inputs/results >=0 K.",
    "fulcrum": "Author-declared force gain ratio >0, force*ratio; statics model, not inferred lever geometry.",
}
_PRESET_ORACLES = {
    "difference": "Exact affine subtraction or outward interval subtraction.",
    "identity": "Endpoints copy exactly.",
    "current_sum": "Independent endpoint sums; e.g. [1,2]+[3,5]=[4,7] A.",
    "power_vi": "All four product corners; 24 V * 2 A = 48 W.",
    "reverse_pv": "Reciprocal endpoints for denominator excluding zero; 12 W/24 V=0.5 A.",
    "converter": "24 W at eta=3/4 gives exactly 18 W and 6 W.",
    "intersection": "[1,4] intersect [3,5] = [3,4].",
    "thermal_add": "300 K + [-5,10] K difference = [295,310] K.",
    "fulcrum": "10 N * dimensionless gain [2,3] = [20,30] N.",
}


def _role_map(definition, operation, roles):
    expected = _ROLE_DEFAULTS[operation]
    if roles is None:
        roles = {role: role for role in expected}
    if not isinstance(roles, Mapping) or any(type(key) is not str or type(value) is not str
                                             for key, value in roles.items()):
        raise ValueError("explicit role mapping must map string names to string names")
    roles = dict(roles)
    if operation == "current_sum":
        if "total" not in roles or len(roles) < 3:
            raise ValueError("current_sum requires at least two explicitly bound inputs and total")
    elif set(roles) != set(expected):
        raise ValueError("preset role mapping does not match operation")
    if len(set(roles.values())) != len(roles) or set(roles.values()) != set(definition["roles"]):
        raise ValueError("preset mapping must cover definition roles bijectively")
    if not all(definition["roles"][role]["required"] for role in roles.values()):
        raise ValueError("standard presets require every role")
    return roles


def _typed_preset(definition, operation, roles):
    specs = {role: definition["roles"][name] for role, name in roles.items()}

    def check(role, dimension, direction, kinds):
        spec = specs[role]
        if (spec["dimension"] != dimension or spec["direction"] != direction
                or spec["kind"] not in kinds):
            raise ValueError(f"preset role type mismatch: {role}")
    absolute_signed = ("absolute", "signed")
    if operation == "identity":
        kind, dimension = specs["i"]["kind"], specs["i"]["dimension"]
        check("i", dimension, "input", (kind,))
        check("o", dimension, "output", (kind,))
    elif operation in ("intersection", "difference"):
        kind, dimension = specs["a"]["kind"], specs["a"]["dimension"]
        for key in ("a", "b"):
            check(key, dimension, "input", (kind,))
        output_kind = kind
        if operation == "difference":
            output_kind = "delta" if dimension == "temperature" and kind in ("absolute", "delta") else "signed"
        check("out", dimension, "output", (output_kind,))
    elif operation == "current_sum":
        kind = specs["total"]["kind"]
        if kind not in absolute_signed:
            raise ValueError("current_sum requires absolute or signed current")
        for key in specs:
            check(key, "current", "output" if key == "total" else "input", (kind,))
    elif operation in ("power_vi", "reverse_pv"):
        input_roles = ("v", "i") if operation == "power_vi" else ("p", "v")
        output_role = "p" if operation == "power_vi" else "i"
        dims = {"v": "voltage", "i": "current", "p": "power"}
        for key in input_roles:
            check(key, dims[key], "input", absolute_signed)
        kind = "signed" if any(specs[key]["kind"] == "signed" for key in input_roles) else "absolute"
        check(output_role, dims[output_role], "output", (kind,))
    elif operation == "converter":
        check("pin", "power", "input", ("absolute",))
        check("eta", "dimensionless", "input", ("absolute",))
        for key in ("pout", "loss"):
            check(key, "power", "output", ("absolute",))
    elif operation == "thermal_add":
        check("ambient", "temperature", "input", ("absolute",))
        check("rise", "temperature", "input", ("delta",))
        check("hot", "temperature", "output", ("absolute",))
    elif operation == "fulcrum":
        kind = specs["force"]["kind"]
        check("force", "force", "input", absolute_signed)
        check("ratio", "dimensionless", "input", ("absolute",))
        check("out", "force", "output", (kind,))
    return {key: item["kind"] for key, item in specs.items()}


def standard_adapter(snapshot, definition_id, operation, roles=None):
    """Explicitly select a reviewed mathematical preset for a versioned B1 definition."""
    if type(operation) is not str or operation not in _ROLE_DEFAULTS:
        raise ValueError(f"unsupported standard operation: {operation}")
    definition = _definition(snapshot, definition_id)
    roles = _role_map(definition, operation, roles)
    kinds = _typed_preset(definition, operation, roles)

    def evaluate(inputs):
        # Map from B1 role names to preset parameters. All are exact intervals.
        arg = {key: inputs[actual] for key, actual in roles.items() if actual in inputs}

        def nonnegative(*keys):
            if any(kinds[key] == "absolute" and arg[key].lo < 0 for key in keys):
                raise DomainError("absolute magnitude input is negative")

        if operation == "identity":
            result = {"o": arg["i"]}
        elif operation == "difference":
            result = {"out": arg["a"] - arg["b"]}
        elif operation == "intersection":
            result = {"out": arg["a"].intersection(arg["b"])}
        elif operation == "current_sum":
            nonnegative(*arg)
            total = Interval(0, 0)
            for key in sorted(arg):
                total += arg[key]
            result = {"total": total}
        elif operation == "power_vi":
            nonnegative("v", "i")
            result = {"p": arg["v"] * arg["i"]}
        elif operation == "reverse_pv":
            nonnegative("v", "p")
            result = {"i": arg["p"] / arg["v"]}
        elif operation == "converter":
            nonnegative("pin")
            eta = arg["eta"]
            if eta.lo < 0 or eta.hi > 1:
                raise DomainError("converter efficiency outside [0,1]")
            result = {"pout": arg["pin"] * eta,
                      "loss": arg["pin"] * (Interval(1, 1) - eta)}
        elif operation == "thermal_add":
            nonnegative("ambient")
            hot = arg["ambient"] + arg["rise"]
            if hot.lo < 0:
                raise DomainError("absolute temperature result below zero Kelvin")
            result = {"hot": hot}
        else:  # fulcrum
            nonnegative("force")
            if arg["ratio"].lo <= 0:
                raise DomainError("force gain ratio must be positive")
            result = {"out": arg["force"] * arg["ratio"]}
        return {roles[key]: value for key, value in result.items()}

    return _new_adapter(snapshot, definition_id, operation, evaluate,
                        source="EV1 reviewed elementary interval algebra; explicit model selection, no hardware claim.",
                        domain=_PRESET_DOMAINS[operation], oracle=_PRESET_ORACLES[operation],
                        version=1, manifest={"roles": roles})


def _scc(dependencies):
    """Iterative Tarjan SCCs; no Python recursion depth dependency.

    Adjacency maps each relation to prerequisite relation IDs. Reversal changes
    neither SCC membership nor self-loops, so this orientation is sufficient.
    """
    next_index = 0
    index, low, stack, on_stack, groups = {}, {}, [], set(), []
    for root in sorted(dependencies):
        if root in index:
            continue
        frames = [(root, iter(dependencies[root]))]
        index[root] = low[root] = next_index
        next_index += 1
        stack.append(root)
        on_stack.add(root)
        while frames:
            node, edges = frames[-1]
            try:
                target = next(edges)
            except StopIteration:
                frames.pop()
                if low[node] == index[node]:
                    group = []
                    while True:
                        member = stack.pop()
                        on_stack.remove(member)
                        group.append(member)
                        if member == node:
                            break
                    groups.append(tuple(sorted(group)))
                if frames:
                    parent = frames[-1][0]
                    low[parent] = min(low[parent], low[node])
                continue
            if target not in index:
                index[target] = low[target] = next_index
                next_index += 1
                stack.append(target)
                on_stack.add(target)
                frames.append((target, iter(dependencies[target])))
            elif target in on_stack:
                low[node] = min(low[node], index[target])
    return tuple(sorted(groups))


def _kahn(dependencies, cycles):
    """Visit only noncyclic relations; cyclic producer values remain missing."""
    remaining = {key: set(value) - cycles for key, value in dependencies.items() if key not in cycles}
    children = defaultdict(list)
    ready = []
    for key, prerequisites in remaining.items():
        if not prerequisites:
            heappush(ready, key)
        for parent in prerequisites:
            children[parent].append(key)
    while ready:
        key = heappop(ready)
        yield key
        for child in sorted(children[key]):
            remaining[child].remove(key)
            if not remaining[child]:
                heappush(ready, child)


def _output_interval(value, record):
    # Require exact Interval outputs; do not silently reinterpret a float, a
    # scalar, or a malformed custom interval. Revalidate even trusted code.
    if type(value) is not Interval:
        raise ValueError("adapter output must be Interval")
    value = Interval(value.lo, value.hi)
    if record["unit"] == "K" and record["kind"] == "absolute" and value.lo < 0:
        raise DomainError("absolute temperature result below zero Kelvin")
    return value


def _numerical_cache_key(adapter, inputs, outputs, input_values, records):
    """Exact pure arithmetic identity; None means cold evaluation only.

    Bound roles, units/kinds, exact endpoints and the versioned standard
    definition/operation/role map all participate. Source or graph IDs do not:
    this function is reached *after* their live guards and checks, and the
    calculator cannot observe them. Cap role count for bounded entry size;
    larger calculations still run cold, not as a diagnostic failure.
    """
    if (adapter.operation not in _ROLE_DEFAULTS or adapter.implementation_fingerprint is not None
            or len(inputs) + len(outputs) > MAX_CACHE_ROLES):
        return None
    return (
        adapter.digest, adapter.definition_digest, adapter.operation, adapter.version,
        tuple(sorted(adapter.manifest["roles"].items())),
        tuple((role, records[vid]["unit"], records[vid]["kind"], *_endpoint_key(input_values[role]))
              for role, vid in sorted(inputs.items())),
        tuple((role, records[vid]["unit"], records[vid]["kind"])
              for role, vid in sorted(outputs.items())),
    )


def _source_context(registry, quantity_id, scenario):
    """Return exact condition IDs and unresolved subset for evidence-bound leaves.

    B1 evidence classification remains authoritative (and conservatively may
    account for multiple applicable scenarios). This extra B4 check closes the
    availability gap for pending estimates recorded as scenario conditions.
    Unrelated free assumptions do not inherit all scenario condition checks.
    """
    source = registry.data["quantities"][quantity_id]["source"]
    if source["type"] not in ("fact", "model"):
        return (), ()
    conditions = tuple(sorted(registry.data["scenarios"][scenario]["condition_ids"]))
    unresolved = tuple(qid for qid in conditions
                       if quantity_availability(registry, qid) != "present"
                       or quantity_evidence_status(registry, qid) in BLOCKING_EVIDENCE)
    return conditions, unresolved


@dataclass(frozen=True, slots=True)
class SolverGroup:
    """Inert versioned declaration for one active SCC in one pinned graph."""

    group_id: str
    version: int
    graph_digest: str
    scenario: str
    relations: tuple
    model_sha256: str
    equations: str
    domain: Mapping
    evidence: str
    residual: str
    tolerance: Fraction
    max_iterations: int
    max_wall_ms: int
    max_memory_bytes: int
    solution_policy: str
    limitations: str

    def __post_init__(self):
        for value in (self.group_id, self.scenario, self.equations, self.evidence,
                      self.residual, self.limitations):
            if type(value) is not str or not value.strip() or len(value) > 4096:
                raise ValueError("solver group requires bounded nonempty text metadata")
        for digest in (self.graph_digest, self.model_sha256):
            if type(digest) is not str or not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError("solver group requires graph and model SHA-256 identities")
        for value, maximum in ((self.version, 2**31 - 1), (self.max_iterations, 10**6),
                               (self.max_wall_ms, 60_000), (self.max_memory_bytes, 2**30)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError("solver group version or resource limit out of range")
        if (type(self.relations) is not tuple or not 1 <= len(self.relations) <= 128
                or any(type(rid) is not str or not rid or len(rid) > 4096 for rid in self.relations)
                or len(set(self.relations)) != len(self.relations)):
            raise ValueError("solver group requires unique relation IDs")
        object.__setattr__(self, "relations", tuple(sorted(self.relations)))
        if not isinstance(self.domain, Mapping) or not 1 <= len(self.domain) <= 128:
            raise ValueError("solver group requires bounded output domain")
        domains = {}
        for vid, interval in self.domain.items():
            if type(vid) is not str or not vid or len(vid) > 4096 or type(interval) is not Interval:
                raise ValueError("solver domain must map value IDs to exact intervals")
            domains[vid] = Interval(interval.lo, interval.hi)
        object.__setattr__(self, "domain", MappingProxyType(dict(sorted(domains.items()))))
        tolerance = _bounded_fraction(self.tolerance)
        if tolerance < 0:
            raise ValueError("solver residual tolerance must be nonnegative")
        object.__setattr__(self, "tolerance", tolerance)
        if self.solution_policy not in ("unique_required", "enclose_all"):
            raise ValueError("solver group needs a unique-root or all-solutions policy")


def _solver_records(graph, scenario, cycles, groups):
    if type(groups) is not tuple or len(groups) > 128:
        raise ValueError("solver_groups must be a bounded tuple of SolverGroup declarations")
    records, claimed = {}, set()
    for group in groups:
        if (type(group) is not SolverGroup or group.graph_digest != graph.digest
                or group.scenario != scenario or group.relations not in cycles
                or group.relations in claimed or group.group_id in records):
            raise ValueError("solver group must uniquely identify one active cyclic SCC")
        bindings = {rid: graph.relation_incidence(rid, scenario) for rid in group.relations}
        outputs = {vid for arcs in bindings.values() for vid in arcs["outputs"].values()}
        if outputs != set(group.domain):
            raise ValueError("solver domain must cover exactly the bound SCC outputs")
        for vid in outputs:
            _output_interval(group.domain[vid], graph.data["values"][vid])
        claimed.add(group.relations)
        records[group.group_id] = {
            "declaration": group,
            "bindings": {rid: {direction: dict(roles) for direction, roles in arcs.items()}
                         for rid, arcs in bindings.items()},
            "status": "unsupported_solver",
        }
    return dict(sorted(records.items()))


def propagate(graph, scenario, adapters, *, cache=None, uncertainty="interval", solver_groups=()):
    """Deterministic propagation report; optional numerical memo, cold by default.

    Output contracts and domains are checked before committing ANY output of a
    relation. An unsupported cyclic SCC cannot be evaluated; descendants remain
    blocked upstream while independent acyclic subgraphs still run.
    No engineering/safety qualification. A cache cannot reuse graph structure,
    statuses, availability, evidence, provenance or any custom code execution.
    Reports are identical with or without the memo; counters are separate.
    """
    if type(graph) is not DependencyGraph:
        raise ValueError("propagation requires DependencyGraph")
    if not isinstance(adapters, Mapping):
        raise ValueError("adapters must map definition IDs to reviewed Adapter objects")
    if cache is not None and type(cache) is not PropagationCache:
        raise ValueError("cache must be a PropagationCache or None")
    if type(uncertainty) is not str or uncertainty not in ("interval", "affine"):
        raise ValueError("uncertainty must be interval or affine")
    affine = uncertainty == "affine"
    forms = {}
    # Copy the registration mapping; no runtime discovery or graph-driven eval.
    adapters = dict(adapters)
    coverage = graph.coverage(scenario)
    registry = graph.registry
    records = graph.data["values"]
    values, provenance, issues = {}, {}, {"relations": {}, "values": {}}
    adapter_records = {}
    statuses = dict.fromkeys(sorted(graph.data["relations"]), "inactive")
    for vid in sorted(records):
        record = records[vid]
        if scenario not in record["scenarios"] or record["source"]["kind"] != "quantity":
            continue
        qid = record["source"]["id"]
        evidence = quantity_evidence_status(registry, qid)
        availability = quantity_availability(registry, qid)
        conditions, unresolved_context = _source_context(registry, qid, scenario)
        quantity = registry.data["quantities"][qid]
        provenance[vid] = {"source": "quantity", "quantity_id": qid, "evidence": evidence,
                           "source_reference": dict(quantity["source"]),
                           "uncertainty": dict(quantity.get("uncertainty", {})),
                           "availability": availability, "unit": record["unit"], "kind": record["kind"],
                           "context_conditions": conditions, "blocking_context_conditions": unresolved_context,
                           "scope": {key: record[key] for key in ("component_id", "port_id", "semantic")
                                     if key in record}}
        if unresolved_context:
            issues["values"][vid] = "unavailable evidence context: " + ", ".join(unresolved_context)
            continue
        if availability != "present" or evidence in BLOCKING_EVIDENCE:
            issues["values"][vid] = f"source unavailable: {availability}; {evidence}"
            continue
        bounds = quantity_bounds(quantity)
        if bounds is None:
            issues["values"][vid] = "source has no numeric bounds"
            continue
        try:
            values[vid] = interval = Interval(*bounds)
            if affine:
                identity = quantity.get("uncertainty")
                form = AffineForm(interval)
                if identity:
                    # The registry validates symbol consistency. Scope keeps
                    # separate applications of the same record independent.
                    scope = record.get("component_id", ""), record.get("port_id", ""), record.get("semantic", "")
                    key = (identity["symbol"], identity["realization"], *scope)
                    form = AffineForm._build(interval, form._center, {key: form._error}, Fraction(0))
                forms[vid] = form
        except DomainError as exc:
            issues["values"][vid] = str(exc)
    for rid in statuses:
        guard = graph.guard_state(rid, scenario)
        if guard is None:
            statuses[rid] = "unknown_guard"
            issues["relations"][rid] = "guard applicability unresolved"
    dependencies = graph.dependencies(scenario)
    groups = _scc(dependencies)
    cyclic_groups = tuple(group for group in groups if len(group) > 1
                          or group[0] in dependencies[group[0]])
    solver_records = _solver_records(graph, scenario, cyclic_groups, solver_groups)
    cycles = {rid for group in cyclic_groups for rid in group}
    for rid in sorted(cycles):
        statuses[rid] = "cycle"
        issues["relations"][rid] = "unsupported computational SCC (explicit solver required)"

    order = []
    for rid in _kahn(dependencies, cycles):
        order.append(rid)
        relation = graph.data["relations"][rid]
        arcs = graph.relation_incidence(rid, scenario)
        inputs, outputs = arcs["inputs"], arcs["outputs"]

        def fail(status, message):
            statuses[rid] = status
            issues["relations"][rid] = message

        if any(coverage["possible_producers"][vid] for vid in outputs.values()):
            fail("ambiguous_writer", "unknown guard may introduce another writer; atomic output withheld")
            continue
        missing = sorted({vid for vid in (*inputs.values(), *graph.guard_reads(rid)) if vid not in values})
        if missing:
            fail("blocked_upstream", "missing input values: " + ", ".join(missing))
            continue
        if relation["source"]["kind"] == "fact":
            fact = registry.data["facts"][relation["source"]["id"]]
            _, unresolved_context = _source_context(registry, fact["quantity_id"], scenario)
            if unresolved_context:
                fail("blocked_context", "unavailable relation evidence context: " + ", ".join(unresolved_context))
                continue
        ref = relation["definition"]
        adapter = adapters.get(ref["id"])
        if adapter is None:
            fail("unsupported_adapter", "no explicitly registered evaluator")
            continue
        if (type(adapter) is not Adapter or adapter.definition_id != ref["id"]
                or adapter.revision != ref["revision"]
                or adapter.definition_digest != _definition_digest(registry, ref["id"])):
            fail("adapter_mismatch", "adapter definition identity/revision/metadata mismatch")
            continue
        adapter_records[rid] = {
            "digest": adapter.digest, "definition_digest": adapter.definition_digest,
            "definition_id": adapter.definition_id, "definition_revision": adapter.revision,
            "operation": adapter.operation, "version": adapter.version,
            "source": adapter.source, "domain": adapter.domain, "oracle": adapter.oracle,
            "implementation_fingerprint": adapter.implementation_fingerprint,
            "manifest": _canonical(adapter.manifest),
        }
        if any(vid in values for vid in outputs.values()):
            fail("adapter_error", "would overwrite an existing value")
            continue
        # Exact output roles and values are all validated in a local transaction.
        # Reviewed custom code has no mutable registry or graph object supplied.
        affine_adapter = affine and (adapter.operation in _ROLE_DEFAULTS or adapter.manifest.get("affine"))
        input_values = MappingProxyType({
            role: forms[vid] if affine_adapter else Interval(values[vid].lo, values[vid].hi)
            for role, vid in sorted(inputs.items())
        })
        try:
            cache_key = (_numerical_cache_key(adapter, inputs, outputs, input_values, records)
                         if cache is not None and not affine else None)
            evaluated = cache._get(cache_key) if cache_key is not None else None
            reused = evaluated is not None
            if not reused:
                evaluated = adapter.evaluate(input_values)
            if not isinstance(evaluated, Mapping) or set(evaluated) != set(outputs):
                raise ValueError("adapter output roles must equal bound output roles")
            staged, staged_forms = {}, {}
            for role, vid in sorted(outputs.items()):
                result = evaluated[role]
                if affine_adapter and type(result) is AffineForm:
                    staged[vid] = _output_interval(result.interval, records[vid])
                    staged_forms[vid] = result
                else:
                    staged[vid] = _output_interval(result, records[vid])
                    if affine:
                        staged_forms[vid] = AffineForm(staged[vid])
            if cache_key is not None and not reused:
                # Only a fully validated result enters the memo; output IDs and
                # evidence are deliberately not carried into subsequent reports.
                cache._put(cache_key, {role: staged[vid] for role, vid in outputs.items()})
        except DomainError as exc:
            fail("domain_error", str(exc))
            continue
        except Exception as exc:
            # Don't rely on arbitrary plugin exception text (may be nondeterministic/sensitive).
            fail("adapter_error", f"invalid adapter output or execution failure ({type(exc).__name__})")
            continue
        values.update(staged)
        forms.update(staged_forms)
        for vid in staged:
            provenance[vid] = {"source": "derived", "relation_id": rid, "adapter_digest": adapter.digest,
                               "adapter_version": adapter.version, "definition_id": adapter.definition_id,
                               "definition_revision": adapter.revision, "inputs": dict(sorted(inputs.items())),
                               "guard_reads": graph.guard_reads(rid), "evidence": "exploratory",
                               "relation_source": dict(relation["source"]),
                               "scope": {key: records[vid][key] for key in ("component_id", "port_id", "semantic")
                                         if key in records[vid]},
                               "unit": records[vid]["unit"], "kind": records[vid]["kind"]}
        statuses[rid] = "computed"

    for vid, record in sorted(records.items()):
        if scenario not in record["scenarios"] or vid in values or vid in issues["values"]:
            continue
        definite, possible = coverage["producers"][vid], coverage["possible_producers"][vid]
        if possible:
            issues["values"][vid] = "unknown guard candidate: " + ", ".join(possible)
        elif definite:
            issues["values"][vid] = f"producer {definite[0]}: {statuses[definite[0]]}"
        else:
            issues["values"][vid] = "missing producer"
    missing_outputs = tuple(sorted(set(graph.data["required_outputs"].get(scenario, ())) - values.keys()))
    return {
        "values": dict(sorted(values.items())),
        "relations": statuses,
        "order": tuple(order),
        "cycles": cyclic_groups,
        "solver_groups": solver_records,
        "issues": {name: dict(sorted(items.items())) for name, items in issues.items()},
        "missing_outputs": missing_outputs,
        "provenance": dict(sorted(provenance.items())),
        "adapter_records": dict(sorted(adapter_records.items())),
        "registry_digest": registry.digest, "component_graph_digest": graph.component_graph.digest,
        "dependency_graph_digest": graph.digest, "scenario": scenario,
        "coverage": coverage,
        "enclosure_method": ("exact_rational_affine_with_interval_fallback" if affine
                             else "exact_rational_interval_no_correlation_tightening"),
        "qualification": "not_evaluated",
        "numerical_complete": not (missing_outputs or issues["relations"] or issues["values"]),
        "incomplete": bool(missing_outputs or issues["relations"] or issues["values"]
                           or coverage["incomplete"]),
    }

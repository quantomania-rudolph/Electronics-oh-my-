"""Independent rational reference cases and B4 integration controls."""

from fractions import Fraction
from itertools import product
import unittest

from b4_fixtures import (
    EVM_ADAPTERS, cycle_and_independent, evm_module_pair, graph,
    unresolved_admitted_context, unresolved_estimate,
)
from propagation import Interval, PropagationCache, propagate, standard_adapter


def linear_extrema(terms, domains):
    """Enumerate joint corners with exactly one coordinate per realization."""
    symbols = tuple(domains)
    outcomes = []
    for corner in product(*(domains[symbol] for symbol in symbols)):
        assignment = dict(zip(symbols, corner))
        outcomes.append(sum(coefficient * assignment[symbol]
                            for coefficient, symbol in terms))
    return min(outcomes), max(outcomes)


class ReferenceControls(unittest.TestCase):
    def test_linear_reference_and_identity_poison(self):
        cases = {
            "L1": ([(1, "x"), (-1, "x")], (0, 0)),
            "L2": ([(1, "x"), (-1, "y")], (-3, 3)),
            "L3": ([(1, "x"), (1, "x")], (4, 10)),
            "L4": ([(-2, "x"), (1, "y")], (-8, 1)),
            "L5": ([(1, "x"), (-2, "z")], (0, 13)),
            "L6": ([(1, "x"), (1, "z"), (-1, "x"), (1, "z")], (-8, 2)),
            "L7": ([(1, "x"), (1, "y"), (-1, "x")], (2, 5)),
            "L8": ([(1, "x"), (1, "x"), (-1, "x")], (2, 5)),
            "L9": ([(1, "x"), (-1, "replacement")], (-3, 3)),
        }
        domains = {"x": (2, 5), "y": (2, 5), "z": (-4, 1), "replacement": (2, 5)}
        for name, (terms, expected) in cases.items():
            with self.subTest(case=name):
                self.assertEqual(linear_extrema(terms, domains), expected)

    def test_quadratic_reference_and_endpoint_only_poison(self):
        for k in range(1, 129):
            with self.subTest(k=k):
                peak = Fraction(k, 2)
                polynomial = lambda x: x * (k - x)
                expected_upper = Fraction(k * k, 4)
                self.assertEqual(polynomial(peak), expected_upper)
                self.assertEqual(polynomial(0), 0)
                self.assertEqual(polynomial(k), 0)
                self.assertLess(max(polynomial(0), polynomial(k)), expected_upper)


class PropagationIntegrationControls(unittest.TestCase):
    def test_evm_bounds_and_full_report_parity(self):
        g = graph(evm_module_pair())
        adapters = {key: standard_adapter(g.registry, key, op, roles)
                    for key, (op, roles) in EVM_ADAPTERS.items()}
        cold = propagate(g, "normal", adapters)
        cache = PropagationCache()
        self.assertEqual(propagate(g, "normal", adapters, cache=cache), cold)
        self.assertEqual(propagate(g, "normal", adapters, cache=cache), cold)
        for name, bounds in {
            "driver.limit": ("4.5", "37"), "buck.limit": ("8", "28"),
            "common.limit": ("8", "28"),
        }.items():
            with self.subTest(name=name):
                value = cold["values"][name]
                self.assertEqual((value.lo, value.hi), tuple(map(Fraction, bounds)))
        self.assertEqual(cold["provenance"]["driver.limit"]["source_reference"]["id"], "drv.vm")
        self.assertEqual(cold["provenance"]["buck.limit"]["source_reference"]["id"], "buck.vin")
        self.assertEqual(cold["qualification"], "not_evaluated")

    def test_unavailable_estimate_cannot_be_used_as_operand(self):
        g = graph(unresolved_estimate())
        adapters = {"identity": standard_adapter(g.registry, "identity", "identity")}
        report = propagate(g, "normal", adapters)
        self.assertNotIn("estimate", report["values"])
        self.assertIn("request_sent_pending", report["issues"]["values"]["estimate"])
        self.assertEqual(report["relations"]["copy"], "blocked_upstream")
        self.assertEqual(report["missing_outputs"], ("out",))

    def test_unavailable_context_keeps_independent_branch(self):
        g = graph(unresolved_admitted_context())
        adapters = {"identity": standard_adapter(g.registry, "identity", "identity")}
        report = propagate(g, "normal", adapters)
        self.assertIn("q.temperature", report["issues"]["values"]["rating"])
        self.assertEqual(report["relations"]["r"], "blocked_upstream")
        self.assertEqual(report["relations"]["r.independent"], "computed")
        self.assertEqual(report["missing_outputs"], ("out",))

    def test_unsupported_cycle_envelope(self):
        for self_cycle, expected in [(True, ("r.a",)), (False, ("r.a", "r.b"))]:
            with self.subTest(self_cycle=self_cycle):
                g = graph(cycle_and_independent(self_cycle=self_cycle))
                adapters = {"identity": standard_adapter(g.registry, "identity", "identity")}
                report = propagate(g, "normal", adapters)
                self.assertEqual(report["cycles"], (expected,))
                for member in expected:
                    self.assertEqual(report["relations"][member], "cycle")
                    self.assertIn("solver", report["issues"]["relations"][member])
                self.assertEqual(report["relations"]["r.downstream"], "blocked_upstream")
                self.assertEqual(report["missing_outputs"], ("a", "downstream"))
                self.assertIn("load", report["values"])

class AffinePropagation(unittest.TestCase):
    def evaluate(self, function, *, shared=False, xbounds=(2, 5), ybounds=(2, 5),
                 cache=None):
        from b4_fixtures import one_relation, role
        from propagation import custom_adapter

        roles = {"a": role("V", "input", kind="signed"),
                 "b": role("V", "input", kind="signed"),
                 "out": role("V", "output", kind="signed")}
        inputs = [("x", "V", *xbounds, "signed")]
        if not shared:
            inputs.append(("y", "V", *ybounds, "signed"))
        built = one_relation("fixture_math", inputs, [("out", "V", "signed")],
                             {"a": "x", "b": "x" if shared else "y", "out": "out"},
                             definition_roles=roles)
        g = graph(built)

        def evaluate(values):
            return {"out": function(values["a"], values["b"])}

        adapter = custom_adapter(
            g.registry, "fixture_math", source="Synthetic algebra fixture",
            domain="Exact signed rational inputs", oracle="B42B-ORACLES.md",
            evaluate=evaluate, implementation_fingerprint="a" * 64, affine=True)
        return propagate(g, "normal", {"fixture_math": adapter},
                         uncertainty="affine", cache=cache)

    def assert_encloses(self, report, lo, hi, *, exact=False):
        self.assertEqual(report["relations"]["r"], "computed", report["issues"])
        out = report["values"]["out"]
        if exact:
            self.assertEqual((out.lo, out.hi), (lo, hi))
        else:
            self.assertLessEqual(out.lo, lo)
            self.assertGreaterEqual(out.hi, hi)

    def test_linear_and_reconvergence(self):
        cases = [
            ("L1", lambda x, y: x - y, True, (2, 5), (0, 0)),
            ("L2", lambda x, y: x - y, False, (2, 5), (-3, 3)),
            ("L3", lambda x, y: x + y, True, (2, 5), (4, 10)),
            ("L4", lambda x, y: y - x - x, False, (2, 5), (-8, 1)),
            ("L5", lambda x, z: x - z - z, False, (-4, 1), (0, 13)),
            ("L6", lambda x, z: (x + z) - (x - z), False, (-4, 1), (-8, 2)),
            ("L7", lambda x, y: (x + y) - x, False, (2, 5), (2, 5)),
            ("L8", lambda x, y: (x + y) - x, True, (2, 5), (2, 5)),
        ]
        for name, function, shared, ybounds, expected in cases:
            with self.subTest(case=name):
                self.assert_encloses(self.evaluate(function, shared=shared, ybounds=ybounds),
                                     *expected, exact=True)

    def test_nonlinear_enclosure(self):
        cases = [
            ("N1", lambda x, y: x * y, True, (-2, 3), (0, 0), (0, 9)),
            ("N2", lambda x, y: x * (y - x), False, (0, 1), (1, 1), (0, Fraction(1, 4))),
            ("N3", lambda x, y: x * (x - y), False, (-1, 3), (2, 2), (-1, 3)),
            ("N4", lambda x, y: x * y, True, (-4, -2), (0, 0), (4, 16)),
            ("N5", lambda x, y: x * y, False, (-3, 2), (-5, -4), (-10, 15)),
            ("N6", lambda x, y: x / y, True, (-4, -2), (0, 0), (1, 1)),
            ("N9", lambda x, y: y / x, False,
             ("0.000001", "0.000002"), (1, 1), (500000, 1000000)),
            ("N10", lambda x, y: x * y, True, (-1000000000, 1), (0, 0), (0, 10**18)),
        ]
        for name, function, shared, xbounds, ybounds, expected in cases:
            with self.subTest(case=name):
                report = self.evaluate(function, shared=shared, xbounds=xbounds, ybounds=ybounds)
                self.assert_encloses(report, *expected)

    def test_zero_denominator_withholds_output(self):
        for bounds in [(-1, 1), (0, 1)]:
            with self.subTest(bounds=bounds):
                report = self.evaluate(lambda x, y: x / y, shared=True, xbounds=bounds)
                self.assertEqual(report["relations"]["r"], "domain_error")
                self.assertIn("zero", report["issues"]["relations"]["r"].lower())
                self.assertEqual(report["missing_outputs"], ("out",))
                self.assertNotIn("out", report["values"])

    def test_generated_quadratic_enclosures(self):
        for k in range(1, 129):
            with self.subTest(k=k):
                report = self.evaluate(lambda x, y: x * (y - x), xbounds=(0, k),
                                       ybounds=(k, k))
                self.assert_encloses(report, 0, Fraction(k * k, 4))

    def test_warm_report_does_not_reuse_cancellation_for_independent_source(self):
        cache = PropagationCache()
        for shared, expected in [(True, (0, 0)), (False, (-3, 3)), (True, (0, 0))]:
            with self.subTest(shared=shared):
                def subtract(x, y):
                    return x - y
                cold = self.evaluate(subtract, shared=shared)
                warm = self.evaluate(subtract, shared=shared, cache=cache)
                self.assertEqual(warm, cold)
                self.assert_encloses(warm, *expected, exact=True)

    def test_standard_difference_cache_with_equal_endpoints(self):
        from b4_fixtures import one_relation, role

        cache = PropagationCache()
        roles = {name: role("V", "output" if name == "out" else "input", kind="signed")
                 for name in ("a", "b", "out")}
        for second, expected in [("x", (0, 0)), ("y", (-3, 3)), ("x", (0, 0))]:
            with self.subTest(second=second):
                fixture = one_relation(
                    "diff", [("x", "V", 2, 5, "signed"), ("y", "V", 2, 5, "signed")],
                    [("out", "V", "signed")], {"a": "x", "b": second, "out": "out"},
                    definition_roles=roles)
                g = graph(fixture)
                adapters = {"diff": standard_adapter(g.registry, "diff", "difference")}
                cold = propagate(g, "normal", adapters, uncertainty="affine")
                propagate(g, "normal", adapters, cache=cache)
                warm = propagate(g, "normal", adapters, cache=cache, uncertainty="affine")
                self.assertEqual(warm, cold)
                self.assert_encloses(warm, *expected, exact=True)

    def test_equal_fallback_quotients_do_not_cancel(self):
        # Two independent denominators in [2,5] yield 1/5..1/2 each.
        report = self.evaluate(lambda x, y: Interval(1, 1) / x - Interval(1, 1) / y)
        self.assert_encloses(report, Fraction(-3, 10), Fraction(3, 10))

    def test_solver_declaration_is_inert_and_rejects_invalid_binding(self):
        from dataclasses import replace
        from propagation import Interval, SolverGroup

        g = graph(cycle_and_independent())
        adapters = {"identity": standard_adapter(g.registry, "identity", "identity")}
        group = SolverGroup(
            group_id="fixture", version=1, graph_digest=g.digest, scenario="normal",
            relations=("r.b", "r.a"), model_sha256="a" * 64,
            equations="a=b, b=a", domain={"a": Interval(0, 10), "b": Interval(0, 10)},
            evidence="Synthetic equality model", residual="a-b, b-a",
            tolerance=Fraction(0), max_iterations=10, max_wall_ms=100,
            max_memory_bytes=1024, solution_policy="enclose_all",
            limitations="Every point on the diagonal is a solution.")
        report = propagate(g, "normal", adapters, uncertainty="affine", solver_groups=(group,))
        self.assertEqual(report["relations"]["r.a"], "cycle")
        self.assertEqual(report["relations"]["r.b"], "cycle")
        self.assertEqual(report["relations"]["r.downstream"], "blocked_upstream")
        self.assertIn("load", report["values"])
        self.assertEqual(report["missing_outputs"], ("a", "downstream"))
        for changes, reason in [
            ({"graph_digest": "0" * 64}, "active cyclic SCC"),
            ({"relations": ("r.a",)}, "active cyclic SCC"),
            ({"scenario": "other"}, "active cyclic SCC"),
            ({"domain": {"a": Interval(0, 10)}}, "bound SCC outputs"),
        ]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, reason):
                propagate(g, "normal", adapters, solver_groups=(replace(group, **changes),))
        with self.assertRaisesRegex(ValueError, "uniquely"):
            propagate(g, "normal", adapters, solver_groups=(group, group))
        for changes, reason in [
            ({"tolerance": -1}, "nonnegative"),
            ({"max_iterations": 0}, "resource limit"),
            ({"solution_policy": "first_root"}, "unique-root"),
        ]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, reason):
                replace(group, **changes)

    def test_invalid_later_role_does_not_publish_valid_prefix(self):
        from b4_fixtures import convert
        from propagation import custom_adapter

        g = graph(convert())
        adapter = custom_adapter(
            g.registry, "conversion", source="Synthetic transaction poison",
            domain="Power inputs", oracle="No output from invalid transaction",
            evaluate=lambda inputs: {"loss": Interval(1, 2), "pout": (3, 4)},
            implementation_fingerprint="b" * 64, affine=True)
        report = propagate(g, "normal", {"conversion": adapter}, uncertainty="affine")
        self.assertEqual(report["relations"]["r"], "adapter_error")
        self.assertIn("ValueError", report["issues"]["relations"]["r"])
        self.assertEqual(report["missing_outputs"], ("loss", "pout"))
        self.assertTrue({"loss", "pout"}.isdisjoint(report["provenance"]))

    def test_registry_rejects_missing_and_conflicting_identity(self):
        from b4_fixtures import base, q
        from registry import RegistrySnapshot

        for conflict, reason in [
            (False, "uncertainty identity is required"),
            (True, "conflicting provenance or realization"),
        ]:
            data = base()
            x = q("V", "2", "5", key="x")
            y = q("V", "2", "5", key="y")
            if conflict:
                y["uncertainty"]["symbol"] = x["uncertainty"]["symbol"]
            else:
                del y["uncertainty"]
            data["quantities"].update({"q.x": x, "q.y": y})
            with self.subTest(conflict=conflict), self.assertRaisesRegex(ValueError, reason):
                RegistrySnapshot.from_data(data)

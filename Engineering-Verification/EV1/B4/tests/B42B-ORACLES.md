# B4.2b independent oracle freeze

Frozen against integration 7384237ca5283d9edf0fcbadc6d679870ecfae39 before inspecting any B4.2b implementation. Values below use exact rationals. Synthetic symbols denote uniform parametrizations of closed sets, with no probability assumption.

## U1 linear correlation

Exact equality is required for supported linear operations. Let x and independent y each range over [2,5], and z over [-4,1]. Two references to the same registered quantity and realization share x. Equal numeric endpoints alone establish no correlation.

| ID | Expression or edit | Expected |
|---|---|---|
| L1 | x − x | [0,0] |
| L2 | x − y | [-3,3] |
| L3 | x + x | [4,10] |
| L4 | −2x + y | [-8,1] |
| L5 | x − 2z | [0,13] |
| L6 | (x + z) − (x − z) | [-8,2] |
| L7 | (x + y) − x | [2,5] |
| L8 | (x + x) − x | [2,5] |
| L9 | replace second x with separate quantity and distinct realization, same bounds | [-3,3] |
| L10 | remove mandatory uncertainty metadata from ranged registry leaf | registry rejects missing uncertainty identity |
| L11 | conflicting provenance or realization for reused registry symbol | registry rejects the conflict |

Linear bounds follow by grouping each variable's signed coefficient and evaluating its low and high contributions independently.

## U2 nonlinear and domain

Require inclusion of the exact image endpoints. Conservative overestimation is allowed for nonlinear operations. A fallback must enclose the image and must not recreate lost correlation by comparing equal interval bounds.

| ID | Expression | Exact image or expected rejection |
|---|---|---|
| N1 | x*x for x in [-2,3] | [0,9] |
| N2 | x*(1−x) for x in [0,1] | [0,1/4] |
| N3 | x*(x−2) for x in [-1,3] | [-1,3] |
| N4 | x*x for x in [-4,-2] | [4,16] |
| N5 | independent [-3,2]*[-5,-4] | [-10,15] |
| N6 | x/x for x in [-4,-2] | [1,1] enclosed |
| N7 | x/x for x in [-1,1] | zero denominator domain error |
| N8 | 1/x for x in [0,1] | zero denominator domain error |
| N9 | 1/x for x in [1/1000000,2/1000000] | [500000,1000000] |
| N10 | x*x for x in [-1000000000,1] | [0,1000000000000000000] |
| N11 | required operand unavailable despite preliminary numeric estimate | absent value and blocked consumer |
| N12 | multiply fallback then subtract from an unrelated equal-endpoint result | enclosure includes independent difference, with no false cancellation |

Generated family has 128 cases indexed by integers k in [1,128]. For x in [0,k], x*(k−x) attains [0,k²/4] by completing the square. Input reflection x ↦ k−x preserves the exact image. No random sampling or reference to evaluator arithmetic.

## U3–U6

U3 reuses the external-interface EVM fixture. Same synthetic bus at two allocated endpoints has zero differential under the ideal shared node assumption. Real guide bounds are independently published reference inputs: DRV8876EVM SLVUBG7C §3 p3 4.5–37 V and TPS54302EVM-716 SLVUAP9B §1.1 p2 8–28 V. The shared operating window is 8–28 V. Guard unknown withholds output, false leaves it inactive, absent producer leaves output missing, unrelated branch computes, wrong output role rejects the entire transaction, wrong kind is rejected, admitted but unavailable evidence context blocks the affected path. Source facts and synthetic topology do not establish physical system validation.

U4 numerical solver cases are deferred pending an executable solver. Unsupported self and two-node cycles withhold outputs, downstream is blocked and unrelated branches compute. Invalid solver metadata checks depend on the public declaration surface.

U5 compare full reports across cold, warmed, repeat and permuted input declarations. Warm on L1 then run L9 then restore L1, preserving exact independent expectations. Change evidence/context/guard/adapter/roles/scenario and remove/restore producer without retaining stale output or provenance. Use the U2 indexed family for numeric parity if it can exercise the public propagation adapter.

U6 targeted perturbations should invert cancellation, conflate independent symbols, drop the quadratic interior maximum, bypass zero-domain and unknown-guard rejection, and publish a validated prefix of an invalid transaction. Require the intended numerical or diagnostic assertion to detect each poison.

## Test-author handoff

N9 was adapted to the registry's exact finite-decimal input format before
production execution. Reciprocal monotonicity gives the revised literal image
[500000,1000000]. The original freeze is retained in commit 4c01f09.

Python 3.12.14 with the packet's pinned PyYAML 6.0.3. From repository root:

```sh
python Engineering-Verification/EV1/run_contract_tests.py B4 --pattern 'test_uncertainty*.py'
python Engineering-Verification/EV1/run_contract_tests.py B4
```

The six reference/baseline control methods passed in the initial focused run.
The full B4 run on integration plus these tests ran 96 methods and exited 1.
The 85 accepted methods and six controls passed. The five affine methods
reported 149 subcase errors, all because the integration baseline lacks the
worker's announced `custom_adapter(..., affine=True)` interface. No affine
arithmetic result was observed in that run. The production-entry-point quadratic
study contains 128 variants, separate from the 128 reference checks.

Apply the test and worker commits on an isolated review branch before rerunning
the two commands. Required evidence still pending includes the affine integration
and standard adapter cache path, registry identity poisons, remaining U3 and
solver declaration assertions, and production mutations. Reference controls
alone do not establish mutation detection against production. No new manufacturer
PDF retrieval was performed. EVM evidence is inherited from the accepted fixture,
and the modeled topology and operating conditions are synthetic. Physical
validation and numerical solver runs remain deferred.

## Independent execution against worker PR #163

Worker SHA `1d8044ee9169bc5764904fe024d010778faa2040`. Oracle PR #162
started at `7ce0f734a23bc2df5aebd4a18001de746fc5ef70`, with freeze
`4c01f09`. The original overlay passed 11 focused methods. The final audit
used the files in this test-only commit overlaid on the exact worker SHA in a
detached worktree. Python 3.12.14 with PyYAML 6.0.3. The two runner commands
above passed 16/16 focused and 101/101 B4 methods.

- U1 checked L1–L11 using exact results, same and independent realizations,
  standard adapter and custom arithmetic, and registry identity rejection.
  L6–L8 reconverge within a callable. Separate graph-node affine fan-out
  and scope-only identity edits remain coverage gaps.
- U2 checked ten hand arithmetic/domain subcases, the unavailable estimate,
  and two independent reciprocal fallback results with equal endpoints.
  The fallback probe uses exact Interval constants as required by the operand
  API. All 128 generated quadratic cases enclosed the analytic extrema.
- U3 exercised source and context controls and a custom atomic transaction.
  Existing B4 methods provided guard, missing producer, wrong role and type,
  and provenance checks. EVM ratings used preserved manufacturer fixture
  evidence. The shared-node EVM differential was specified but not executed.
- U4 checked two unsupported cycle shapes, a valid inert declaration,
  eight invalid declaration cases, downstream blocking and independent
  publication. Numerical solver studies deferred because there is no executor.
- U5 exercised cold, interval-warmed, affine and repeated report parity across
  shared and independent equal bounds. Existing B4 tests cover scenario,
  guard, evidence, producer, version, roles and declaration-order changes
  on the interval path. Equivalent affine edit coverage remains incomplete.
- U6 ran six isolated one-change mutations. Intended assertions detected
  all six after adding the valid-prefix atomic regression. Before that
  regression the mutation survived because the existing wrong-type case
  validates the invalid role first. Counts of failing assertions by mutation
  in script order were 8, 5, 134, 2, 2, and 1. Production sources in the
  review checkout were untouched. Reproduce from the combined checkout:

```sh
python Engineering-Verification/EV1/B4/tests/check_b42b_mutations.py Engineering-Verification/EV1
```

No physical validation, performance acceptance, or final independent gate
is claimed. Founder-appointed overseer owns gate disposition.

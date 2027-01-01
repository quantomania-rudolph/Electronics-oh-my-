# EV2 Phase 1 agent-guided library

Rudolph authorized implementation of this revision on January 1. It supersedes
automatic semantic matching and binding as a Phase 1 acceptance requirement.
The previous candidate `8e6d9226d452af778bce68724e3ed0959a0117e5` received a
HOLD. Preserve that candidate, the source cross-reviews, and the frozen
[audit](https://github.com/quantomania-rudolph/Electronics-oh-my-/tree/c517f2fd678a6c47f1e024673d944fa91258b0ef/evidence/ev2/p1-audit).

- Keep Git-canonical source packs and stable revision pins. Build a bounded
  SQLite discovery interface over record views and a multi-parent taxonomy.
  Categories with missing executable coverage remain visible. Prefer actual
  sourced candidates and preserve source and maturity labels.
- Agents discover and explicitly select records, identify open requirements,
  author typed bindings and B3/B6 definitions, and submit review subjects.
  Search is advisory. Execution uses exact IDs, typed graph scope, pinned
  source bytes, reviewed applicability and conditions, and the existing EV1
  engine. Raw EV1 results and missing evidence stay visible.
- The verifier freezes eligible families, critical families and gold/poison
  expectations before evaluation. Use the six EV1 designs, a distinct battery
  design if needed, and non-battery controls. Require at least 95% observed
  eligible family recall, every identified critical family found, explicit
  omissions, and realistic or labeled mock EV1 applications with exact
  independently reviewed source, rule and design hashes. Unresolved evidence
  stays UNKNOWN. No critical false-safe verdict or per-design engine patch.
- Run one builder, then one independent verifier, then one separate critical
  reviewer, with bounded fix/retest loops using the existing Sol-low sessions.
  The primary ChatGPT overseer accepts or holds the result. Builders run
  focused tests. Reserve the accumulated suite for the final gate. Phase 2
  remains gated.

Implementation ships on `ev2/agent-guided-v1` against main. The existing
automatic-binding results remain historical evidence for the earlier gate.

See [Discovery and explicit application](AGENT-GUIDED-CLI.md) for the shipped
commands, review protocol and builder evidence.

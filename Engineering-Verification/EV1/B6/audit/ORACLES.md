# B6 independent preinspection oracle

Contract basis: B6 README at 5b0df4d3f9b72679b69978b61e312cdd409800f2; B1–B5 handoffs and upstream API declarations at b8ee6199b87c3023dbe477ac27efa8b91bed4f64. No worker code, fixtures or outputs examined as of this record. Positive controls use existing accepted upstream B5 fixtures and separately computed pin/report hashes.

| Control | Perturbation | Frozen outcome |
|---|---|---|
| Valid JSON | repeat cold CLI, reorder object keys, convert to equivalent YAML | identical canonical output and design/replay identities for same command |
| Valid JSON/YAML | inject repeated schema key, change version to 2 or true, add unknown top-level field | reject at boundary, CLI 2 |
| Exact source bytes and registry revision | alter bytes only, drop source, alter expected revision only | blocked on wrong/missing bytes; structural rejection for mismatched registry revision |
| Fresh complete result with independently hashed file, matching model, inputs, conditions, verified evidence | change each identity separately, rehash file; change evidence revision; omit result | blocked even when file itself hashes correctly |
| Current audit lock and freshly generated raw report | alter lock pin, replay against material design change, use unrelated preexisting report in workflow | replay fails; evidence or raw verdict cannot be trusted via stale identity |
| Approved preset and registered pinned reviewed adapter | unknown preset version, different custom digest, omit callable, undeclared executable field | reject; declared extra binding may propagate with reviewed matching adapter only |
| Canonical report including B4 trace | independently remove report_sha256 and recompute SHA-256 over canonical JSON; change trace byte | exact equality for original; inequality for modified content |
| Real B1–B5 composition using accepted source fixtures | 6 V against chip 4.5–28 and EVM 8–28, 29 V recommended versus stress, reviewed topology distinctions | chip comparison passes at 6 V, EVM fails at 6 V; chip recommended fails at 29 V while separately labeled stress comparison passes; raw comparison never clears provisional topology gate |
| Authored exploratory propagation | missing producer or unsupported cycle | affected paths unresolved; no derived-to-formal PASS |

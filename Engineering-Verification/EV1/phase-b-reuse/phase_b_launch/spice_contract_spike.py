"""EV1-B throwaway simulation evidence contract spike, not production solver.
Only trusted, fixed local netlists. Nothing from a PDF is executable here.
"""
import math
import re

CASES = {
    # Equivalent passive loads; NOT models of these semiconductor devices.
    "shared_gold": ("V1 src 0 12\nRwire src rail 1\nRa rail 0 5\nRb rail 0 10", "op", "v(rail)", 120/13, "evm.vin", "PASS"),
    "shared_poison": ("V1 src 0 9\nRwire src rail 1\nRa rail 0 5\nRb rail 0 10", "op", "v(rail)", 90/13, "evm.vin", "FAIL"),
    "divider_gold": ("V1 src 0 5\nR1 src rail 1k\nR2 rail 0 2k", "op", "v(rail)", 10/3, "adc.vdd", "PASS"),
    "divider_poison": ("V1 src 0 5\nR1 src rail 2k\nR2 rail 0 1k", "op", "v(rail)", 5/3, "adc.vdd", "FAIL"),
    # Step RC from zero: upper-bound-only transient exercise, not startup qualification.
    "rc_gold": ("V1 src 0 5\nR1 src rail 1k\nC1 rail 0 1u ic=0", "tran", "peak", 5*(1-math.exp(-10)), "ldo.vin", "PASS"),
    "rc_poison": ("V1 src 0 7\nR1 src rail 1k\nC1 rail 0 1u ic=0", "tran", "peak", 7*(1-math.exp(-10)), "ldo.vin", "FAIL"),
}

def netlist(body, analysis, signal):
    commands = ("op\nprint "+signal) if analysis == "op" else "tran 10u 10m uic\nmeas tran peak MAX v(rail) from=0 to=10m\nmeas tran final FIND v(rail) AT=10m\nprint peak final"
    return ("EV1 B bounded model probe\n"+body+"\n.control\nset numdgt=15\n"+commands+"\nquit\n.endc\n.end\n").encode()

def parse_result(output, signal, exit_code):
    # Deliberately fail closed for known diagnostic strings; not a general parser.
    if exit_code != 0 or re.search(
        r"(?im)^\s*(?:error|fatal|warning)\b|timestep too small|simulation\(s\) aborted|no convergence|failed to converge|meas(?:ure|urement)?[^\n]*failed|failed[^\n]*meas(?:ure|urement)?", output):
        return None
    # Parse EVERY matching assignment, not merely those that look valid.
    hits = re.findall(r"(?im)^\s*"+re.escape(signal)+r"\s*=([^\n]*)$", output)
    number = r"[-+]?\d+(?:\.\d*)?(?:e[-+]?\d+)?"
    vals = []
    for hit in hits:
        m = re.fullmatch(r"\s*("+number+r")(?:\s+at\s*=\s*("+number+r"))?\s*", hit, flags=re.I)
        if not m:
            return None
        value = float(m[1])
        if not math.isfinite(value) or (m[2] is not None and not math.isfinite(float(m[2]))):
            return None
        vals.append(value)
    if not vals or not all(math.isclose(v, vals[-1], rel_tol=1e-5, abs_tol=1e-8) for v in vals):
        return None
    return vals[-1]

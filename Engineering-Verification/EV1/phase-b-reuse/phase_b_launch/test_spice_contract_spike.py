import unittest
from spice_contract_spike import parse_result, CASES, netlist

class EvidenceParserTests(unittest.TestCase):
    def test_valid_output(self):
        self.assertEqual(parse_result("v(rail) = 2.500e+00\n", "v(rail)", 0), 2.5)
        self.assertEqual(parse_result("peak = 1.000e+00\npeak = 1.000e+00\n", "peak", 0), 1.)
    def test_fail_closed(self):
        for raw, code in [
            ("v(rail) = 2.5\nError: model absent",0),
            ("v(rail) = 2.5\nWarning: init missing",0),
            ("v(rail) = 2.5\nTimestep too small",0),
            ("v(rail) = 2.5\n",1),
            ("v(other) = 2.5\n",0),
            ("v(rail) = NaN\n",0),
            ("v(rail) = Inf\n",0),
            ("v(rail) = 1e999\n",0),
            ("v(rail) = 2.5\nv(rail) = 2.6\n",0),
            ("No convergence\nv(rail) = 2.5\n",0),
            ("v(rail) = 2.5\nv(rail) = NaN",0),
            ("v(rail) = 2.5\nv(rail) = 3.0 at=1e-3",0),
            ("v(rail) = 2.5\nmeasure peak failed",0),
            ("v(rail) = 2.5\nngspice: failed to converge",0),
            ("simulation(s) aborted\nv(rail) = 2.5\n",0),
            ("",0),
        ]:
            with self.subTest(raw=raw,code=code):
                self.assertIsNone(parse_result(raw,"v(rail)",code))
    def test_netlist_intent(self):
        for key,(body,analysis,signal,_,_,_) in CASES.items():
            with self.subTest(key=key):
                text=netlist(body,analysis,signal).decode()
                self.assertIn(body,text)
                if analysis=="tran":
                    self.assertIn("AT=10m",text)
                    self.assertIn("MAX v(rail)",text)
                else:
                    self.assertIn("print v(rail)",text)

if __name__=="__main__":
    unittest.main()

import unittest
from pathlib import Path
from screen import containment, corpus_results

class FixedWindowTests(unittest.TestCase):
    def test_boundaries(self):
        for demand, rating, expected in [
            (("23","25"),("8","28"),"PASS"),
            (("29","30"),("8","28"),"FAIL"),
            (("27","29"),("8","28"),"FAIL"),
            (("7","9"),("8","28"),"FAIL"),
            (("8","28"),("8","28"),"PASS"),
            (("8","8"),("8","28"),"PASS"),
            (("-1","1"),("-2","2"),"PASS"),
            (("0","0.1000001"),("0","0.1"),"FAIL"),
            (("0","1"),("0","0"),"FAIL"),
            (("0","0"),("0","0"),"PASS"),
        ]:
            with self.subTest(demand=demand, rating=rating):
                self.assertEqual(containment(demand,rating),expected)

    def test_invalid(self):
        for demand, rating in [
            (None,("8","28")), (("1",None),("8","28")),
            (("NaN","2"),("0","4")), (("1","Infinity"),("0","4")),
            (("3","2"),("0","4")), (("1","2"),("4","0")),
            (("a","b"),("0","4")), (("1",),("0","4")),
            ((1,2),("0","4")), ("12",("0","4")),
            ({"1":0,"2":0},("0","4")), (("1","2"),"04"),
        ]:
            with self.subTest(demand=demand, rating=rating):
                self.assertEqual(containment(demand,rating),"UNKNOWN")

    def test_reviewed_corpus(self):
        directory = Path(__file__).resolve().parent.parent / "fixtures"
        rows = list(corpus_results(directory))
        self.assertEqual(len(rows),62)
        self.assertEqual(len({r[0] for r in rows}),28)
        self.assertEqual(sum(r[2]=="PASS" for r in rows),41)
        self.assertEqual(sum(r[2]=="FAIL" for r in rows),21)
        for model,i,actual,expected,qualification in rows:
            with self.subTest(model=model,i=i):
                self.assertEqual(actual,expected)
                self.assertEqual(qualification,"UNQUALIFIED")
        self.assertEqual(rows,list(corpus_results(directory)))

if __name__ == "__main__":
    unittest.main()

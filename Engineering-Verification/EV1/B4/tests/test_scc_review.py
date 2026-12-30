"""Independent algorithm oracle for B4 SCCs and noncyclic schedule.

1,000 fixed-seed synthetic graph variations. The oracle uses brute mutual
reachability, not Tarjan or topological ordering from the implementation.
Not physical validation or 1,000 independent electrical designs.
"""
import random
import unittest

from propagation import _scc, _kahn


class TestIndependentSccReview(unittest.TestCase):
    def test_1000_graphs_against_brute_reachability(self):
        rng = random.Random(4201)
        for trial in range(1000):
            ids = [str(i) for i in range(rng.randrange(1, 30))]
            # Directed edges point to prerequisites, including possible self-loops.
            graph = {node: tuple(other for other in ids if rng.random() < 0.2)
                     for node in ids}
            reach = {}
            for node in ids:
                seen = set()
                todo = [node]
                while todo:
                    member = todo.pop()
                    if member not in seen:
                        seen.add(member)
                        todo.extend(graph[member])
                reach[node] = seen
            expected = {tuple(sorted(other for other in ids
                                     if other in reach[node] and node in reach[other]))
                        for node in ids}
            with self.subTest(trial=trial):
                actual = _scc(graph)
                self.assertEqual(set(actual), expected)
                self.assertEqual(len(actual), len(expected))
                self.assertEqual(actual, tuple(sorted(actual)))
                cycles = {node for group in expected
                          if len(group) > 1 or group[0] in graph[group[0]]
                          for node in group}
                order = tuple(_kahn(graph, cycles))
                self.assertEqual(set(order), set(ids) - cycles)
                self.assertEqual(len(order), len(set(order)))
                rank = {node: i for i, node in enumerate(order)}
                for child in order:
                    for parent in graph[child]:
                        if parent not in cycles:
                            self.assertLess(rank[parent], rank[child])
                # Input map/adjacency order is not semantic.
                reordered = {node: tuple(reversed(graph[node])) for node in reversed(ids)}
                self.assertEqual(_scc(reordered), actual)
                self.assertEqual(tuple(_kahn(reordered, cycles)), order)


if __name__ == "__main__":
    unittest.main()

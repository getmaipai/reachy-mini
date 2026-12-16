"""Place matching on made-up fingerprints. No model and no picture is used."""
import unittest

import numpy as np

from score import decide, evaluate, normalize, rank_places, sweep_score, table


def views(*rows):
    return normalize(np.array(rows, dtype=float))


KITCHEN = views([1, 0, 0], [0.9, 0.1, 0])
DEN = views([0, 1, 0], [0, 0.9, 0.1])


class ScoreTests(unittest.TestCase):
    def test_normalize_gives_unit_rows(self):
        out = normalize(np.array([[3.0, 4.0], [0.0, 2.0]]))
        np.testing.assert_allclose(np.linalg.norm(out, axis=1), [1.0, 1.0])

    def test_sweep_score_is_the_mean_of_each_views_best_match(self):
        query = views([1, 0, 0], [0, 0, 1])      # one view matches the kitchen exactly, one matches nothing there
        self.assertAlmostEqual(sweep_score(query, KITCHEN), 0.5, places=6)

    def test_rank_places_puts_the_best_first(self):
        ranked = rank_places(views([0.95, 0.05, 0]), {"den": DEN, "kitchen": KITCHEN})
        self.assertEqual([name for name, _ in ranked], ["kitchen", "den"])
        self.assertGreater(ranked[0][1], ranked[1][1])

    def test_decide_known_needs_a_high_score_and_a_clear_gap(self):
        self.assertEqual(decide([("kitchen", 0.9), ("den", 0.3)], accept=0.6, margin=0.05), ("known", "kitchen"))
        self.assertEqual(decide([("kitchen", 0.9), ("den", 0.88)], accept=0.6, margin=0.05), ("unsure", "kitchen"))
        self.assertEqual(decide([("kitchen", 0.4), ("den", 0.3)], accept=0.6, margin=0.05), ("new", None))
        self.assertEqual(decide([("kitchen", 0.9)], accept=0.6, margin=0.05), ("known", "kitchen"))
        self.assertEqual(decide([], accept=0.6, margin=0.05), ("new", None))

    def test_evaluate_counts_every_outcome(self):
        database = {"kitchen": KITCHEN, "den": DEN}
        queries = [
            ("kitchen", views([1, 0, 0])),                 # right
            ("den", views([1, 0, 0])),                     # wrong: says kitchen
            (None, views([0, 0, 1])),                      # new_right: a place it has never seen
            (None, views([0, 1, 0])),                      # wrong: calls a new place the den
            ("kitchen", views([0, 0, 1])),                 # missed: a known place called new
            ("den", views([0.7, 0.7, 0])),                 # unsure: the two places are 0.07 apart, inside the margin
        ]
        counts = evaluate(database, queries, accept=0.6, margin=0.1)
        self.assertEqual(counts, {"right": 1, "wrong": 2, "unsure": 1, "missed": 1, "new_right": 1})

    def test_table_has_one_row_per_model(self):
        text = table({"model-a": {"right": 5, "wrong": 0, "unsure": 1, "missed": 0, "new_right": 2}})
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], "| Model | Right | Wrong | Unsure | Missed | New right |")
        self.assertEqual(lines[1], "|---|---|---|---|---|---|")
        self.assertEqual(lines[2], "| model-a | 5 | 0 | 1 | 0 | 2 |")


if __name__ == "__main__":
    unittest.main()

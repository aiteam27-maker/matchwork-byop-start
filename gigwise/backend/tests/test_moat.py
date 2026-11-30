"""Verified work history (app/record.py) and the score that learns from outcomes (app/learning.py).

Run from gigwise/backend:  .venv/bin/python -m unittest discover tests
"""
import unittest
from datetime import date, timedelta

from app import learning, matching, record
from seed.seed_data import build_rows

D = lambda n: (date.today() + timedelta(days=n)).isoformat()


class TrackRecordTests(unittest.TestCase):
    def test_counts_only_what_happened_on_gigwise(self):
        projects = {"p1": {"client_id": "c1"}, "p2": {"client_id": "c1"}, "p3": {"client_id": "c2"}}
        contracts = [
            {"id": "k1", "freelancer_id": "f1", "project_id": "p1", "status": "ended", "type": "fixed"},
            {"id": "k2", "freelancer_id": "f1", "project_id": "p2", "status": "active", "type": "fixed"},
            {"id": "k3", "freelancer_id": "f1", "project_id": "p3", "status": "ended", "type": "fixed"},  # nothing approved
            {"id": "k9", "freelancer_id": "f2", "project_id": "p3", "status": "ended", "type": "fixed"},  # someone else
        ]
        milestones = [
            {"contract_id": "k1", "status": "approved", "amount": 500, "due_date": D(-10), "submitted_at": D(-12) + "T10:00:00+00:00"},
            {"contract_id": "k1", "status": "approved", "amount": 700, "due_date": D(-5), "submitted_at": D(-3) + "T10:00:00+00:00"},
            {"contract_id": "k2", "status": "approved", "amount": 300, "due_date": D(5), "submitted_at": None},
            {"contract_id": "k2", "status": "active", "amount": 900, "due_date": D(20)},
            {"contract_id": "k9", "status": "approved", "amount": 9999, "due_date": D(-1), "submitted_at": D(-2)},
        ]
        reviews = [{"contract_id": "k1", "direction": "client_to_freelancer", "rating": 5},
                   {"contract_id": "k1", "direction": "freelancer_to_client", "rating": 2},
                   {"contract_id": "k9", "direction": "client_to_freelancer", "rating": 1}]
        r = record.track_record("f1", contracts, milestones, reviews, projects, backed_out=1)
        self.assertEqual(r["jobs_done"], 1)            # k3 ended with nothing approved doesn't count
        self.assertEqual(r["active"], 1)
        self.assertEqual(r["milestones_approved"], 3)
        self.assertEqual(r["earned"], 1500)
        self.assertEqual((r["on_time"], r["on_time_of"]), (50, 2))  # one early, one late; k2's has no submit time
        self.assertEqual(r["repeat_clients"], 1)       # c1 hired f1 twice
        self.assertEqual((r["rating"], r["reviews"]), (5.0, 1))
        self.assertEqual(r["backed_out"], 1)

    def test_a_new_freelancer_has_an_empty_record(self):
        r = record.track_record("f1", [], [], [], {})
        self.assertEqual((r["jobs_done"], r["on_time"], r["rating"]), (0, None, None))


class LearningTests(unittest.TestCase):
    def setUp(self):
        rows = build_rows()
        self.projects = {p["id"]: p for p in rows["projects"]}
        self.freelancers = {f["id"]: f for f in rows["freelancers"]}

    def events_where_skills_decide(self, n_projects=12):
        """Synthetic history: on each project the candidate with the best skill coverage gets hired."""
        ev, pids = [], [p for p, x in self.projects.items() if x["status"] == "open"]
        for i in range(n_projects):
            p = self.projects[pids[i % len(pids)]]
            ranked = matching.rank_freelancers(p, list(self.freelancers.values()))["ranked"][:4]
            if len(ranked) < 2:
                continue
            best_skill = max(ranked, key=lambda m: (len(m["matched"]), m["total"]))
            for m in ranked:
                ev.append({"event": "proposal", "project_id": f"{p['id']}#{i}", "freelancer_id": m["freelancer_id"], "score": m["total"]})
            ev.append({"event": "hire", "project_id": f"{p['id']}#{i}", "freelancer_id": best_skill["freelancer_id"], "score": best_skill["total"]})
            self.projects[f"{p['id']}#{i}"] = p
        return ev

    def test_only_projects_with_a_hire_teach_anything(self):
        ev = [{"event": "proposal", "project_id": "p1", "freelancer_id": "f1", "score": 80},
              {"event": "proposal", "project_id": "p2", "freelancer_id": "f2", "score": 60},
              {"event": "hire", "project_id": "p2", "freelancer_id": "f2", "score": 60},
              {"event": "proposal", "project_id": "p2", "freelancer_id": "f3", "score": 75}]
        pairs = learning.labelled_pairs(ev)
        self.assertEqual(sorted((p["freelancer_id"], p["hired"]) for p in pairs), [("f2", True), ("f3", False)])

    def test_backing_out_is_not_a_successful_hire(self):
        ev = [{"event": "hire", "project_id": "p1", "freelancer_id": "f1", "score": 90},
              {"event": "backed_out", "project_id": "p1", "freelancer_id": "f1", "score": 90}]
        self.assertEqual(learning.labelled_pairs(ev), [])

    def test_report_measures_the_score_and_holds_back_with_little_data(self):
        ev = self.events_where_skills_decide(n_projects=3)
        r = learning.report(ev, self.projects, self.freelancers)
        self.assertEqual(r["hires"], 3)
        self.assertFalse(r["enough_data"])
        self.assertIsNone(r["weights"])
        self.assertEqual(sum(b["candidates"] for b in r["bands"]), r["candidates"])

    def test_suggests_more_weight_for_the_signal_that_decides_hires(self):
        ev = self.events_where_skills_decide(n_projects=14)
        r = learning.report(ev, self.projects, self.freelancers)
        self.assertTrue(r["enough_data"], r)
        s = r["weights"]["suggested"]
        self.assertAlmostEqual(sum(s.values()), 1.0, places=6)
        self.assertGreater(r["weights"]["lift"]["skills"], 0)
        self.assertGreaterEqual(s["skills"], matching.WEIGHTS["skills"])


if __name__ == "__main__":
    unittest.main()

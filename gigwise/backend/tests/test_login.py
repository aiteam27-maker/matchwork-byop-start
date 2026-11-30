"""Real login: signed-in users and the investor demo never see each other's data, and signed-in
users only see and act on their own private data. Uses the in-memory fake (no keys or network).

Run from gigwise/backend:  .venv/bin/python -m unittest discover tests
"""
import unittest
from datetime import date, timedelta
from unittest import mock

from fastapi.testclient import TestClient

from app import auth, main
from seed.seed import reset_demo
from seed.seed_data import build_rows
from tests.fake_supabase import FakeSupabase

PROJECT = {
    "title": "Booking app for a yoga studio", "hours": 80, "budget": 4000, "skills": ["Flutter", "Firebase"],
    "description": "A mobile app where members book yoga classes, pay for passes and get reminders before class.",
}
PROFILE = {"name": "Ana Real", "title": "Flutter developer", "skills": ["Flutter", "Firebase", "Dart"], "rate": 45,
           "years": 4, "bio": "I build Flutter apps with Firebase backends."}
COVER = "Hi! I've built two class-booking apps in Flutter with Firebase and would love to help."


class LoginTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeSupabase(build_rows())
        self.patches = [mock.patch.object(main, "get_client", return_value=self.fake),
                        mock.patch.object(auth, "get_client", return_value=self.fake)]
        for p in self.patches:
            p.start()
        auth.forget_tokens()
        self.api = TestClient(main.app)
        for token, email in (("tok-client", "client@example.com"), ("tok-free", "free@example.com"),
                             ("tok-other", "other@example.com")):
            self.fake.add_user(token, email)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    # --- helpers
    def as_(self, token):
        return {"Authorization": f"Bearer {token}"}

    def call(self, method, path, token=None, **kw):
        headers = self.as_(token) if token else {}
        return self.api.request(method, path, headers=headers, **kw)

    def make_pair(self):
        """A real client with an open project, and a real freelancer who applied to it."""
        self.assertEqual(self.call("POST", "/clients", "tok-client", json={"name": "Lotus Yoga"}).status_code, 201)
        p = self.call("POST", "/projects", "tok-client", json=PROJECT).json()["project"]
        f = self.call("POST", "/freelancers", "tok-free", json=PROFILE).json()
        r = self.call("POST", f"/projects/{p['id']}/proposals", "tok-free",
                      json={"freelancer_id": f["id"], "cover_letter": COVER, "bid": 3800, "days": 30})
        self.assertEqual(r.status_code, 201, r.text)
        return p, f, r.json()

    # --- tests
    def test_bad_token_is_rejected_and_no_token_means_demo(self):
        self.assertEqual(self.call("GET", "/me", "made-up").status_code, 401)
        self.assertEqual(self.call("GET", "/state", "made-up").status_code, 401)
        me = self.call("GET", "/me").json()
        self.assertEqual((me["world"], me["client"]["name"]), ("demo", "Pulse Fit"))

    def test_new_user_starts_in_an_empty_real_world(self):
        me = self.call("GET", "/me", "tok-client").json()
        self.assertEqual((me["world"], me["user"]["email"], me["client"], me["freelancer"]),
                         ("real", "client@example.com", None, None))
        s = self.call("GET", "/state", "tok-client").json()
        self.assertEqual(s["world"], "real")
        self.assertEqual((s["freelancers"], s["projects"], s["clients"]), ([], [], []))
        # demo people and projects don't exist for a signed-in user
        self.assertEqual(self.call("GET", "/freelancers/f01", "tok-client").status_code, 404)
        self.assertEqual(self.call("GET", "/projects/p0", "tok-client").status_code, 404)
        # and they can't act as the demo client
        self.assertEqual(self.call("POST", "/projects", "tok-client", json=PROJECT).status_code, 403)

    def test_profiles_are_one_per_login(self):
        self.assertEqual(self.call("POST", "/clients", "tok-client", json={"name": "Lotus Yoga"}).status_code, 201)
        self.assertEqual(self.call("POST", "/clients", "tok-client", json={"name": "Again"}).status_code, 409)
        self.assertEqual(self.call("POST", "/clients", json={"name": "Demo visitor"}).status_code, 401)
        f = self.call("POST", "/freelancers", "tok-free", json=PROFILE).json()
        self.assertEqual(self.call("POST", "/freelancers", "tok-free", json=PROFILE).status_code, 409)
        # someone else can't edit it
        self.assertEqual(self.call("PUT", f"/freelancers/{f['id']}", "tok-other", json=PROFILE).status_code, 403)
        self.assertEqual(self.call("PUT", f"/freelancers/{f['id']}", "tok-free", json={**PROFILE, "rate": 50}).json()["rate"], 50)

    def test_real_and_demo_worlds_never_mix(self):
        p, f, _ = self.make_pair()
        demo = self.call("GET", "/state").json()
        self.assertNotIn(p["id"], [x["id"] for x in demo["projects"]])
        self.assertNotIn(f["id"], [x["id"] for x in demo["freelancers"]])
        self.assertEqual(self.call("GET", f"/projects/{p['id']}").status_code, 404)
        self.assertEqual(self.call("GET", f"/freelancers/{f['id']}").status_code, 404)
        self.assertNotIn(f["id"], [m["freelancer_id"] for m in self.call("GET", "/projects/p0/matches").json()["ranked"]])
        # a real freelancer can't apply to a demo project, and nobody can apply as them without their login
        self.assertEqual(self.call("POST", "/projects/p0/proposals", "tok-free",
                                   json={"freelancer_id": f["id"], "cover_letter": COVER, "bid": 3800, "days": 30}).status_code, 404)
        self.assertEqual(self.call("POST", f"/projects/{p['id']}/proposals",
                                   json={"freelancer_id": f["id"], "cover_letter": COVER, "bid": 3800, "days": 30}).status_code, 404)
        # real users only see real people
        real = self.call("GET", "/state", "tok-client").json()
        self.assertEqual([x["id"] for x in real["freelancers"]], [f["id"]])
        self.assertEqual([x["name"] for x in real["clients"]], ["Lotus Yoga"])
        self.assertTrue(all("user_id" not in x for x in real["clients"] + real["freelancers"]))

    def test_private_data_is_only_for_the_two_sides(self):
        p, f, q = self.make_pair()
        self.call("POST", "/freelancers", "tok-other", json={**PROFILE, "name": "Ben Other"})
        thread = self.call("GET", "/state", "tok-client").json()["threads"][0]

        # both sides see the proposal and the chat
        for tok in ("tok-client", "tok-free"):
            s = self.call("GET", "/state", tok).json()
            self.assertEqual([x["id"] for x in s["proposals"]], [q["id"]], tok)
            self.assertEqual(len(s["threads"]), 1, tok)
        # a third user sees the public project, but none of the private data
        other = self.call("GET", "/state", "tok-other").json()
        self.assertIn(p["id"], [x["id"] for x in other["projects"]])
        self.assertEqual((other["proposals"], other["threads"], other["messages"], other["notifications"]), ([], [], [], []))
        self.assertEqual(self.call("GET", f"/threads/{thread['id']}/messages", "tok-other").status_code, 403)
        self.assertEqual(self.call("POST", f"/threads/{thread['id']}/messages", "tok-other",
                                   json={"sender": "client", "body": "hi"}).status_code, 403)
        self.assertEqual(self.call("GET", f"/projects/{p['id']}/proposals", "tok-other").status_code, 403)
        self.assertEqual(self.call("GET", "/notifications", "tok-other",
                                   params={"recipient_type": "freelancer", "recipient_id": f["id"]}).status_code, 403)
        # each side may only speak as itself
        self.assertEqual(self.call("POST", f"/threads/{thread['id']}/messages", "tok-free",
                                   json={"sender": "client", "body": "pretending"}).status_code, 403)
        self.assertEqual(self.call("POST", f"/threads/{thread['id']}/messages", "tok-free",
                                   json={"sender": "freelancer", "body": "Happy to share examples."}).status_code, 201)

    def test_offer_and_contract_only_by_the_right_people(self):
        p, f, q = self.make_pair()
        due = (date.today() + timedelta(days=20)).isoformat()
        offer_body = {"milestones": [{"title": "App", "amount": 3800, "due_date": due}]}
        self.assertEqual(self.call("POST", f"/proposals/{q['id']}/offers", "tok-free", json=offer_body).status_code, 403)
        o = self.call("POST", f"/proposals/{q['id']}/offers", "tok-client", json=offer_body).json()
        self.assertEqual(self.call("GET", f"/offers/{o['id']}", "tok-other").status_code, 403)
        # the client can't accept on the freelancer's behalf (the demo's auto-accept can't run here)
        self.assertEqual(self.call("POST", f"/offers/{o['id']}/accept", "tok-client", json={"freelancer_id": f["id"]}).status_code, 403)
        self.assertEqual(self.call("POST", f"/offers/{o['id']}/accept", "tok-other", json={"freelancer_id": f["id"]}).status_code, 403)
        c = self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"]})
        self.assertEqual(c.status_code, 201, c.text)
        cid = c.json()["id"]
        self.assertEqual(self.call("GET", f"/contracts/{cid}", "tok-other").status_code, 403)
        self.assertEqual(self.call("POST", f"/contracts/{cid}/milestones/1/approve", "tok-free").status_code, 403)
        sub = self.call("POST", f"/contracts/{cid}/milestones/1/submit", "tok-free",
                        json={"freelancer_id": f["id"], "note": "First build is ready."})
        self.assertEqual(sub.status_code, 200, sub.text)
        self.assertEqual(self.call("POST", f"/contracts/{cid}/milestones/1/approve", "tok-client").status_code, 200)

    def test_only_the_owner_can_delete_a_project(self):
        p, f, q = self.make_pair()
        spent = q["connects_spent"]
        self.assertGreater(spent, 0)
        connects_after_applying = next(x for x in self.fake.tables["freelancers"] if x["id"] == f["id"])["connects"]
        # Another signed-in user, the freelancer and a demo visitor can't delete it
        self.call("POST", "/clients", "tok-other", json={"name": "Someone Else"})
        for token in ("tok-other", "tok-free", None):
            r = self.call("DELETE", f"/projects/{p['id']}", token)
            self.assertIn(r.status_code, (403, 404), (token, r.text))
        self.assertTrue(any(x["id"] == p["id"] for x in self.fake.tables["projects"]))
        # The owner can; the proposal and its thread go with it, and the applicant is refunded and told
        r = self.call("DELETE", f"/projects/{p['id']}", "tok-client")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(any(x["id"] == p["id"] for x in self.fake.tables["projects"]))
        for table in ("proposals", "threads", "offers", "saved_jobs"):
            self.assertFalse(any(x.get("project_id") == p["id"] for x in self.fake.tables[table]), table)
        fl_row = next(x for x in self.fake.tables["freelancers"] if x["id"] == f["id"])
        self.assertEqual(fl_row["connects"], connects_after_applying + spent)
        self.assertTrue(any(n["recipient_id"] == f["id"] and "deleted" in n["body"]
                            for n in self.fake.tables["notifications"]))
        self.assertEqual(self.call("DELETE", f"/projects/{p['id']}", "tok-client").status_code, 404)

    def test_only_the_owner_can_edit_a_project(self):
        p, f, q = self.make_pair()
        fixed = {**PROJECT, "title": "Booking app for a yoga and pilates studio", "budget": 4500}
        self.call("POST", "/clients", "tok-other", json={"name": "Someone Else"})
        for token in ("tok-other", "tok-free", None):
            r = self.call("PUT", f"/projects/{p['id']}", token, json=fixed)
            self.assertIn(r.status_code, (403, 404), (token, r.text))
        row = next(x for x in self.fake.tables["projects"] if x["id"] == p["id"])
        self.assertEqual(row["title"], PROJECT["title"])
        # The owner can; the change is saved and the applicant is told
        r = self.call("PUT", f"/projects/{p['id']}", "tok-client", json=fixed)
        self.assertEqual(r.status_code, 200, r.text)
        row = next(x for x in self.fake.tables["projects"] if x["id"] == p["id"])
        self.assertEqual((row["title"], row["budget"]), (fixed["title"], 4500))
        self.assertTrue(any(n["recipient_id"] == f["id"] and "updated" in n["body"]
                            for n in self.fake.tables["notifications"]))
        # Screening questions are locked once someone has applied
        r = self.call("PUT", f"/projects/{p['id']}", "tok-client", json={**fixed, "questions": ["Show me a past app."]})
        self.assertEqual(r.status_code, 409, r.text)

    def test_a_project_with_a_hire_cannot_be_deleted_or_edited(self):
        p, f, q = self.make_pair()
        offer = self.call("POST", f"/proposals/{q['id']}/offers", "tok-client",
                          json={"milestones": [{"title": "All of it", "amount": 3800,
                                                "due_date": (date.today() + timedelta(days=30)).isoformat()}]})
        self.assertEqual(offer.status_code, 201, offer.text)
        r = self.call("POST", f"/offers/{offer.json()['id']}/accept", "tok-free", json={"freelancer_id": f["id"]})
        self.assertEqual(r.status_code, 201, r.text)
        r = self.call("DELETE", f"/projects/{p['id']}", "tok-client")
        self.assertEqual(r.status_code, 409, r.text)
        self.assertTrue(any(x["id"] == p["id"] for x in self.fake.tables["projects"]))
        self.assertEqual(self.call("PUT", f"/projects/{p['id']}", "tok-client", json=PROJECT).status_code, 409)

    def hire(self):
        """A real client hires a real freelancer: returns project, freelancer and contract."""
        p, f, q = self.make_pair()
        due = (date.today() + timedelta(days=20)).isoformat()
        o = self.call("POST", f"/proposals/{q['id']}/offers", "tok-client",
                      json={"milestones": [{"title": "App", "amount": 3800, "due_date": due}]}).json()
        c = self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"]})
        self.assertEqual(c.status_code, 201, c.text)
        return p, f, c.json()

    def test_freelancer_can_back_out_before_delivering(self):
        p, f, c = self.hire()
        self.call("POST", "/clients", "tok-other", json={"name": "Someone Else"})
        body = {"freelancer_id": f["id"]}
        # Nobody else can back out for them: not the client, another user, or a demo visitor
        for token in ("tok-client", "tok-other", None):
            r = self.call("POST", f"/contracts/{c['id']}/back-out", token, json=body)
            self.assertIn(r.status_code, (403, 404), (token, r.text))
        r = self.call("POST", f"/contracts/{c['id']}/back-out", "tok-free", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        # The contract is gone, the project is open again, and the client is told
        self.assertFalse(any(x["id"] == c["id"] for x in self.fake.tables["contracts"]))
        self.assertFalse(any(m["contract_id"] == c["id"] for m in self.fake.tables["milestones"]))
        row = next(x for x in self.fake.tables["projects"] if x["id"] == p["id"])
        self.assertEqual((row["status"], row["hired_freelancer_id"]), ("open", None))
        self.assertTrue(any(n["recipient_type"] == "client" and "backed out" in n["body"]
                            for n in self.fake.tables["notifications"]))
        # ...so the client can now edit or delete it like any open project
        self.assertEqual(self.call("PUT", f"/projects/{p['id']}", "tok-client", json=PROJECT).status_code, 200)

    def test_no_backing_out_after_delivering_work(self):
        p, f, c = self.hire()
        r = self.call("POST", f"/contracts/{c['id']}/milestones/1/submit", "tok-free",
                      json={"freelancer_id": f["id"], "note": "First build is ready."})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.call("POST", f"/contracts/{c['id']}/back-out", "tok-free", json={"freelancer_id": f["id"]})
        self.assertEqual(r.status_code, 409, r.text)
        self.assertTrue(any(x["id"] == c["id"] for x in self.fake.tables["contracts"]))

    def test_demo_reset_keeps_real_accounts(self):
        p, f, q = self.make_pair()
        self.call("POST", "/projects", json=PROJECT)  # something new in the demo
        before = len(self.call("GET", "/state").json()["projects"])
        reset_demo(self.fake, log=lambda *_: None)
        demo = self.call("GET", "/state").json()
        self.assertEqual(len(demo["projects"]), before - 1)  # the demo is back to its original projects
        real = self.call("GET", "/state", "tok-client").json()
        self.assertEqual([x["id"] for x in real["projects"]], [p["id"]])
        self.assertEqual([x["id"] for x in real["proposals"]], [q["id"]])
        self.assertEqual(len(real["messages"]), 1)
        # and signed-in users can't trigger a reset at all
        self.assertEqual(self.call("POST", "/demo/reset", "tok-client").status_code, 403)


if __name__ == "__main__":
    unittest.main()

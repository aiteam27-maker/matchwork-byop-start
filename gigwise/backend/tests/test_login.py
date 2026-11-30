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
        self.assertEqual(self.call("POST", f"/offers/{o['id']}/accept", "tok-client", json={"freelancer_id": f["id"], "accept_terms": True}).status_code, 403)
        self.assertEqual(self.call("POST", f"/offers/{o['id']}/accept", "tok-other", json={"freelancer_id": f["id"], "accept_terms": True}).status_code, 403)
        c = self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"], "accept_terms": True})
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
        r = self.call("POST", f"/offers/{offer.json()['id']}/accept", "tok-free", json={"freelancer_id": f["id"], "accept_terms": True})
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
        c = self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"], "accept_terms": True})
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

    def test_confidential_details_only_after_signing_the_nda(self):
        secret = "Repo: git.lotus.internal/booking. Staging admin login is shared on hire."
        self.assertEqual(self.call("POST", "/clients", "tok-client", json={"name": "Lotus Yoga"}).status_code, 201)
        p = self.call("POST", "/projects", "tok-client",
                      json={**PROJECT, "nda_required": True, "private_brief": secret}).json()["project"]
        f = self.call("POST", "/freelancers", "tok-free", json=PROFILE).json()
        self.call("POST", "/freelancers", "tok-other", json={**PROFILE, "name": "Other Real"})
        leaked = lambda resp: secret in resp.text
        # Before signing, the secret is in none of the ways a freelancer (or anyone else) can load projects
        for token in ("tok-free", "tok-other", None):
            for path in ("/state", "/projects", f"/projects/{p['id']}"):
                r = self.call("GET", path, token)
                self.assertFalse(leaked(r), (token, path))
        self.assertTrue(self.call("GET", f"/projects/{p['id']}", "tok-free").json().get("brief_locked"))
        # The owner always sees it
        self.assertTrue(leaked(self.call("GET", f"/projects/{p['id']}", "tok-client")))
        self.assertTrue(leaked(self.call("GET", "/state", "tok-client")))
        # No applying before signing
        apply = {"freelancer_id": f["id"], "cover_letter": COVER, "bid": 3800, "days": 30}
        self.assertEqual(self.call("POST", f"/projects/{p['id']}/proposals", "tok-free", json=apply).status_code, 403)
        # Nobody can sign in someone else's name, and you must tick "agree"
        sign = {"freelancer_id": f["id"], "signer_name": "Ana Real", "agree": True}
        self.assertEqual(self.call("POST", f"/projects/{p['id']}/nda", "tok-other", json=sign).status_code, 403)
        self.assertEqual(self.call("POST", f"/projects/{p['id']}/nda", "tok-free",
                                   json={**sign, "agree": False}).status_code, 422)
        r = self.call("POST", f"/projects/{p['id']}/nda", "tok-free", json=sign)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["nda_version"], main.NDA_VERSION)
        # Now the signer sees it and can apply; the other freelancer still can't see it
        self.assertTrue(leaked(self.call("GET", f"/projects/{p['id']}", "tok-free")))
        self.assertTrue(leaked(self.call("GET", "/state", "tok-free")))
        self.assertFalse(leaked(self.call("GET", "/state", "tok-other")))
        self.assertEqual(self.call("POST", f"/projects/{p['id']}/proposals", "tok-free", json=apply).status_code, 201)
        # The client sees who signed and was told; other people don't see the signature
        sigs = self.call("GET", "/state", "tok-client").json()["nda_signatures"]
        self.assertEqual([(s["freelancer_id"], s["signer_name"]) for s in sigs], [(f["id"], "Ana Real")])
        self.assertEqual(self.call("GET", "/state", "tok-other").json()["nda_signatures"], [])
        self.assertTrue(any("signed the NDA" in n["body"] for n in self.fake.tables["notifications"]))
        # Signing again is harmless
        self.assertEqual(self.call("POST", f"/projects/{p['id']}/nda", "tok-free", json=sign).status_code, 201)
        self.assertEqual(len(self.fake.tables["nda_signatures"]), 1)

    def test_projects_without_an_nda_work_as_before(self):
        p, f, q = self.make_pair()
        r = self.call("POST", f"/projects/{p['id']}/nda", "tok-free",
                      json={"freelancer_id": f["id"], "signer_name": "Ana Real", "agree": True})
        self.assertEqual(r.status_code, 409)
        self.assertNotIn("brief_locked", self.call("GET", f"/projects/{p['id']}", "tok-other").json())

    # --- v2.5: standard terms, freelancer protections, privacy, managed projects
    def offer_for(self, q):
        due = (date.today() + timedelta(days=20)).isoformat()
        return self.call("POST", f"/proposals/{q['id']}/offers", "tok-client",
                         json={"milestones": [{"title": "App", "amount": 3800, "due_date": due}]}).json()

    def test_accepting_an_offer_means_accepting_the_standard_terms(self):
        p, f, q = self.make_pair()
        o = self.offer_for(q)
        r = self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"]})
        self.assertEqual(r.status_code, 422, r.text)
        r = self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"], "accept_terms": True})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["terms_version"], main.TERMS_VERSION)
        self.assertTrue(r.json()["terms_accepted_at"])

    def test_kill_fee_when_the_client_ends_early(self):
        p, f, c = self.hire()
        r = self.call("POST", f"/contracts/{c['id']}/end", "tok-client", json={"role": "client"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(float(r.json()["kill_fee"]), 3800 * main.KILL_FEE_SHARE)
        self.assertTrue(any(n["recipient_id"] == f["id"] and "kill fee" in n["body"] for n in self.fake.tables["notifications"]))

    def test_work_is_approved_automatically_after_seven_days(self):
        p, f, c = self.hire()
        r = self.call("POST", f"/contracts/{c['id']}/milestones/1/submit", "tok-free",
                      json={"freelancer_id": f["id"], "note": "The app is ready for review."})
        self.assertEqual(r.status_code, 200, r.text)
        m = next(x for x in self.fake.tables["milestones"] if x["contract_id"] == c["id"])
        self.assertEqual(m["status"], "submitted")
        self.call("GET", "/state", "tok-free")
        self.assertEqual(m["status"], "submitted")  # not yet: only a moment has passed
        m["submitted_at"] = (date.today() - timedelta(days=main.AUTO_APPROVE_DAYS + 1)).isoformat() + "T09:00:00+00:00"
        self.call("GET", "/state", "tok-free")
        self.assertEqual(m["status"], "approved")
        self.assertTrue(any(n["recipient_type"] == "client" and "automatically" in n["body"] for n in self.fake.tables["notifications"]))

    def test_freelancer_surname_and_location_stay_private_until_they_apply(self):
        self.call("POST", "/clients", "tok-client", json={"name": "Lotus Yoga"})
        p = self.call("POST", "/projects", "tok-client", json=PROJECT).json()["project"]
        f = self.call("POST", "/freelancers", "tok-free", json={**PROFILE, "location": "Lisbon, Portugal"}).json()
        seen = lambda token: next(x for x in self.call("GET", "/state", token).json()["freelancers"] if x["id"] == f["id"])
        for view in (seen("tok-client"), self.call("GET", f"/freelancers/{f['id']}", "tok-client").json(),
                     next(x for x in self.call("GET", "/freelancers", "tok-client").json() if x["id"] == f["id"])):
            self.assertEqual((view["name"], view["location"]), ("Ana R.", ""))
        self.assertEqual(seen("tok-free")["name"], "Ana Real")  # you always see yourself
        r = self.call("POST", f"/projects/{p['id']}/proposals", "tok-free",
                      json={"freelancer_id": f["id"], "cover_letter": COVER, "bid": 3800, "days": 30})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual((seen("tok-client")["name"], seen("tok-client")["location"]), ("Ana Real", "Lisbon, Portugal"))

    def test_managed_projects_show_gigwise_not_the_company_until_hire(self):
        self.call("POST", "/clients", "tok-client", json={"name": "Lotus Yoga"})
        p = self.call("POST", "/projects", "tok-client", json={**PROJECT, "managed": True, "private_brief": "Repo access on hire."}).json()["project"]
        self.assertTrue(p["managed"] and p["nda_required"])  # managed always needs an NDA
        f = self.call("POST", "/freelancers", "tok-free", json=PROFILE).json()
        st = self.call("GET", "/state", "tok-free").json()
        proj = next(x for x in st["projects"] if x["id"] == p["id"])
        self.assertEqual(proj["client_id"], main.GIGWISE["id"])
        self.assertIn(main.GIGWISE["id"], [c["id"] for c in st["clients"]])
        self.assertEqual(self.call("GET", f"/projects/{p['id']}", "tok-free").json()["clients"]["name"], main.GIGWISE["name"])
        self.assertEqual(self.call("GET", f"/projects/{p['id']}", "tok-client").json()["clients"]["name"], "Lotus Yoga")
        # Invites and offers say Gigwise too
        self.call("POST", f"/projects/{p['id']}/invites", "tok-client", json={"freelancer_id": f["id"], "message": "Would you apply?"})
        self.call("POST", f"/projects/{p['id']}/nda", "tok-free", json={"freelancer_id": f["id"], "signer_name": "Ana Real", "agree": True})
        q = self.call("POST", f"/projects/{p['id']}/proposals", "tok-free",
                      json={"freelancer_id": f["id"], "cover_letter": COVER, "bid": 3800, "days": 30}).json()
        o = self.offer_for(q)
        mine = [n["body"] for n in self.fake.tables["notifications"] if n["recipient_id"] == f["id"]]
        self.assertTrue(mine and all("Lotus Yoga" not in b for b in mine), mine)
        # Once hired, the freelancer sees who the client is
        self.call("POST", f"/offers/{o['id']}/accept", "tok-free", json={"freelancer_id": f["id"], "accept_terms": True})
        proj = next(x for x in self.call("GET", "/state", "tok-free").json()["projects"] if x["id"] == p["id"])
        self.assertEqual(proj["client_id"], p["client_id"])

    def test_verified_record_and_insights_come_from_real_work_only(self):
        p, f, c = self.hire()
        r = self.call("POST", f"/contracts/{c['id']}/milestones/1/submit", "tok-free",
                      json={"freelancer_id": f["id"], "note": "The app is ready for review."})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.call("POST", f"/contracts/{c['id']}/milestones/1/approve", "tok-client").status_code, 200)
        self.assertEqual(self.call("POST", f"/contracts/{c['id']}/end", "tok-client", json={"role": "client"}).status_code, 200)
        # Another signed-in user (no part in this contract) sees the totals, not the contract
        self.call("POST", "/clients", "tok-other", json={"name": "Someone Else"})
        st = self.call("GET", "/state", "tok-other").json()
        rec = next(x for x in st["freelancers"] if x["id"] == f["id"])["record"]
        self.assertEqual((rec["jobs_done"], rec["milestones_approved"], rec["on_time"]), (1, 1, 100))
        self.assertNotIn(c["id"], [x["id"] for x in st["contracts"]])
        self.assertEqual(self.call("GET", f"/freelancers/{f['id']}", "tok-other").json()["record"]["jobs_done"], 1)
        # Insights see this world's hire, and the demo's history is separate
        real = self.call("GET", "/insights/matching", "tok-other").json()
        self.assertEqual(real["hires"], 1)
        demo = self.call("GET", "/insights/matching").json()
        self.assertNotIn(p["id"], str(demo))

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

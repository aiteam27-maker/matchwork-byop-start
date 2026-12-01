"""v2.7 trust features: verification, disputes and replacements, Code Vault, blind reviews, company trust score.
Signed-in users only; uses the in-memory fake (no keys or network).

Run from gigwise/backend:  .venv/bin/python -m unittest discover tests
"""
import os
from datetime import date, timedelta
from unittest import mock

from app import main
from tests import test_login as base

VALID_GSTIN = "27AAPFU0939F1ZV"


class TrustTwoTests(base.LoginTests):
    """Reuses the login tests' setup and helpers (two signed-in users, hire()), adding a Gigwise admin."""
    def setUp(self):
        super().setUp()
        self.fake.add_user("tok-admin", "team@gigwise.example")
        self.env = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "team@gigwise.example"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        super().tearDown()

    def run(self, result=None):
        # Only this class's own tests: the inherited login tests already run in test_login.py.
        if self._testMethodName not in TrustTwoTests.__dict__:
            return result
        return super().run(result)

    # ------------------------------------------------------------ verification
    def test_gstin_checksum(self):
        self.assertTrue(main.gstin_ok(VALID_GSTIN))
        self.assertTrue(main.gstin_ok(VALID_GSTIN.lower()))
        self.assertFalse(main.gstin_ok(VALID_GSTIN[:-1] + "W"))   # wrong check character
        self.assertFalse(main.gstin_ok("27AAPFU0939F1Z"))           # too short
        self.assertFalse(main.gstin_ok("not a gstin at all"))

    def test_company_and_freelancer_verification_by_the_gigwise_team(self):
        self.call("POST", "/clients", "tok-client", json={"name": "Lotus Yoga"})
        f = self.call("POST", "/freelancers", "tok-free", json={"name": "Ana Real", "title": "Flutter developer",
                                                                   "skills": ["Flutter"], "rate": 45, "years": 4, "bio": "Flutter apps."}).json()
        self.assertEqual(self.call("POST", "/clients/me/verify", "tok-client", json={"gstin": "27AAPFU0939F1ZW"}).status_code, 422)
        r = self.call("POST", "/clients/me/verify", "tok-client", json={"gstin": VALID_GSTIN})
        self.assertEqual((r.status_code, r.json()["verify_status"]), (200, "pending"))
        self.assertEqual(self.call("POST", f"/freelancers/{f['id']}/verify", "tok-other").status_code, 403)  # not yours
        self.assertEqual(self.call("POST", f"/freelancers/{f['id']}/verify", "tok-free").json()["verify_status"], "pending")
        # Only the Gigwise team sees the queue and decides
        for token in ("tok-client", "tok-free", None):
            self.assertEqual(self.call("GET", "/admin/queue", token).status_code, 403)
        q = self.call("GET", "/admin/queue", "tok-admin").json()
        self.assertEqual(([c["gstin"] for c in q["clients"]], [x["id"] for x in q["freelancers"]]), ([VALID_GSTIN], [f["id"]]))
        cid = q["clients"][0]["id"]
        self.assertEqual(self.call("POST", f"/admin/clients/{cid}/verification", "tok-client", json={"decision": "verified"}).status_code, 403)
        self.call("POST", f"/admin/clients/{cid}/verification", "tok-admin", json={"decision": "verified"})
        self.call("POST", f"/admin/freelancers/{f['id']}/verification", "tok-admin", json={"decision": "verified"})
        st = self.call("GET", "/state", "tok-other").json()
        self.assertEqual(next(c for c in st["clients"] if c["id"] == cid)["verify_status"], "verified")
        self.assertNotIn("gstin", next(c for c in st["clients"] if c["id"] == cid))  # only the company itself sees it
        self.assertEqual(next(x for x in st["freelancers"] if x["id"] == f["id"])["verify_status"], "verified")
        self.assertTrue(self.call("GET", "/state", "tok-admin").json()["admin"])
        self.assertFalse(self.call("GET", "/state", "tok-client").json()["admin"])

    # ------------------------------------------------------------ disputes
    def test_a_dispute_pauses_auto_approval_and_gigwise_decides(self):
        p, f, c = self.hire()
        self.call("POST", f"/contracts/{c['id']}/milestones/1/submit", "tok-free", json={"freelancer_id": f["id"], "note": "The app is ready."})
        r = self.call("POST", f"/contracts/{c['id']}/disputes", "tok-client",
                      json={"role": "client", "kind": "dispute", "milestone": 1, "reason": "The booking screen crashes on Android."})
        self.assertEqual(r.status_code, 201, r.text)
        d = r.json()
        self.assertEqual(self.call("POST", f"/contracts/{c['id']}/disputes", "tok-client",
                                   json={"role": "client", "reason": "A second issue at the same time."}).status_code, 409)
        # Overdue, but paused while the issue is open
        m = next(x for x in self.fake.tables["milestones"] if x["contract_id"] == c["id"])
        m["submitted_at"] = (date.today() - timedelta(days=10)).isoformat() + "T09:00:00+00:00"
        self.call("GET", "/state", "tok-free")
        self.assertEqual(m["status"], "submitted")
        # Both sides can add their side; nobody else can
        self.call("POST", "/clients", "tok-other", json={"name": "Someone Else"})
        st = {"role": "freelancer", "freelancer_id": f["id"], "text": "It works on Android 13; their device is Android 9."}
        self.assertEqual(self.call("POST", f"/disputes/{d['id']}/statements", "tok-free", json=st).status_code, 200)
        self.assertEqual(self.call("POST", f"/disputes/{d['id']}/statements", "tok-other",
                                   json={"role": "client", "text": "Let me in"}).status_code, 403)
        self.assertEqual(len(self.call("GET", "/state", "tok-free").json()["disputes"][0]["statements"]), 2)
        self.assertEqual(self.call("GET", "/state", "tok-other").json()["disputes"], [])
        # Gigwise decides and approves the work
        self.assertEqual(self.call("POST", f"/admin/disputes/{d['id']}/resolve", "tok-client",
                                   json={"resolution": "Approved", "action": "approve_milestone"}).status_code, 403)
        r = self.call("POST", f"/admin/disputes/{d['id']}/resolve", "tok-admin",
                      json={"resolution": "Android 9 wasn't in the brief, so the work meets it.", "action": "approve_milestone"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(m["status"], "approved")
        self.assertFalse(m.get("auto_approved"))

    def test_replacement_guarantee_reopens_the_project(self):
        p, f, c = self.hire()
        self.assertEqual(self.call("POST", f"/contracts/{c['id']}/disputes", "tok-free",
                                   json={"role": "freelancer", "freelancer_id": f["id"], "kind": "replacement",
                                         "reason": "I want someone else."}).status_code, 403)
        d = self.call("POST", f"/contracts/{c['id']}/disputes", "tok-client",
                      json={"role": "client", "kind": "replacement", "reason": "No updates for a week and no reply in chat."}).json()
        self.call("POST", f"/admin/disputes/{d['id']}/resolve", "tok-admin",
                  json={"resolution": "Freelancer unresponsive; replacement granted.", "action": "cancel_contract"})
        self.assertFalse(any(x["id"] == c["id"] for x in self.fake.tables["contracts"]))
        self.assertEqual(next(x for x in self.fake.tables["projects"] if x["id"] == p["id"])["status"], "open")

    # ------------------------------------------------------------ Code Vault
    def test_code_vault_records_access_and_reminds_to_revoke(self):
        p, f, c = self.hire()
        body = {"label": "GitHub repo lotus/booking", "url": "https://github.com/lotus/booking"}
        self.assertEqual(self.call("POST", f"/contracts/{c['id']}/access", "tok-free", json=body).status_code, 403)
        a = self.call("POST", f"/contracts/{c['id']}/access", "tok-client", json=body).json()
        self.call("POST", "/clients", "tok-other", json={"name": "Someone Else"})
        self.assertEqual([x["label"] for x in self.call("GET", "/state", "tok-free").json()["contract_access"]], [body["label"]])
        self.assertEqual(self.call("GET", "/state", "tok-other").json()["contract_access"], [])
        self.call("POST", f"/contracts/{c['id']}/end", "tok-client", json={"role": "client"})
        self.assertTrue(any("Revoke access" in n["body"] for n in self.fake.tables["notifications"]))
        r = self.call("POST", f"/contracts/{c['id']}/access/{a['id']}/revoke", "tok-client")
        self.assertTrue(r.json()["revoked_at"])

    # ------------------------------------------------------------ blind reviews and the company trust score
    def test_reviews_stay_sealed_until_both_sides_review(self):
        p, f, c = self.hire()
        self.call("POST", f"/contracts/{c['id']}/end", "tok-client", json={"role": "client"})
        self.call("POST", f"/contracts/{c['id']}/reviews", "tok-client", json={"role": "client", "rating": 2, "body": "Slow to respond."})
        self.assertFalse(any("★" in n["body"] for n in self.fake.tables["notifications"] if n["recipient_id"] == f["id"]))
        self.assertEqual(len(self.call("GET", "/state", "tok-client").json()["reviews"]), 1)   # the author sees it
        self.assertEqual(self.call("GET", "/state", "tok-free").json()["reviews"], [])           # the other side doesn't yet
        r = self.call("POST", f"/contracts/{c['id']}/reviews", "tok-free",
                      json={"role": "freelancer", "freelancer_id": f["id"], "rating": 4, "body": "Clear brief."})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(len(self.call("GET", "/state", "tok-free").json()["reviews"]), 2)
        st = self.call("GET", "/state", "tok-free").json()
        rec = next(x for x in st["clients"] if x["id"] == p["client_id"])["record"]
        self.assertEqual((rec["hires"], rec["ended_early"], rec["rating"]), (1, 1, 4.0))

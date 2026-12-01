"""Verified work history: a freelancer's track record, counted only from contracts on Gigwise.

Nothing here can be typed in by the freelancer. Every number comes from contracts, milestones, reviews
and events that happened on the platform, so it can't be faked and can't be taken elsewhere.
Pure functions, so they're easy to test. The frontend has the same rules in `trackRecord`.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, Iterable, List, Optional


def _day(value: Any) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def track_record(freelancer_id: str, contracts: Iterable[Dict[str, Any]], milestones: Iterable[Dict[str, Any]],
                 reviews: Iterable[Dict[str, Any]], projects: Dict[str, Dict[str, Any]],
                 backed_out: int = 0) -> Dict[str, Any]:
    """Jobs completed, milestones approved, on-time delivery, repeat clients, rating from Gigwise reviews."""
    mine = [c for c in contracts if c["freelancer_id"] == freelancer_id]
    ids = {c["id"] for c in mine}
    ms = [m for m in milestones if m["contract_id"] in ids]
    approved = [m for m in ms if m["status"] == "approved"]
    done = [c for c in mine if c["status"] == "ended"
            and (c["type"] == "hourly" or any(m["contract_id"] == c["id"] for m in approved))]
    # On time: approved work that was submitted on or before its due date (needs the submission time).
    timed = [m for m in approved if _day(m.get("submitted_at")) and _day(m.get("due_date"))]
    on_time = round(100 * sum(_day(m["submitted_at"]) <= _day(m["due_date"]) for m in timed) / len(timed)) if timed else None
    per_client: Dict[str, int] = {}
    for c in mine:
        client = (projects.get(c["project_id"]) or {}).get("client_id")
        if client:
            per_client[client] = per_client.get(client, 0) + 1
    rated = [r["rating"] for r in reviews if r["contract_id"] in ids and r.get("direction") == "client_to_freelancer"]
    return {
        "jobs_done": len(done),
        "active": sum(c["status"] == "active" for c in mine),
        "milestones_approved": len(approved),
        "earned": round(sum(float(m["amount"]) for m in approved), 2),
        "on_time": on_time,
        "on_time_of": len(timed),
        "repeat_clients": sum(n > 1 for n in per_client.values()),
        "rating": round(sum(rated) / len(rated), 1) if rated else None,
        "reviews": len(rated),
        "backed_out": backed_out,
    }


def records_for(freelancer_ids: List[str], data: Dict[str, List[Dict[str, Any]]],
                backed_out: Dict[str, int]) -> Dict[str, Dict[str, Any]]:
    projects = {p["id"]: p for p in data.get("projects", [])}
    return {fid: track_record(fid, data.get("contracts", []), data.get("milestones", []), data.get("reviews", []),
                              projects, backed_out.get(fid, 0)) for fid in freelancer_ids}


def client_record(client_id: str, contracts: Iterable[Dict[str, Any]], milestones: Iterable[Dict[str, Any]],
                  reviews: Iterable[Dict[str, Any]], projects: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A company's trust score, so freelancers can choose good clients: hires, completed contracts, how often
    it approves work on time (not left to automatic approval), contracts it ended early with a kill fee, and
    its rating from freelancers. Counted only from contracts on Gigwise. The frontend has `clientRecord`."""
    pids = {pid for pid, p in projects.items() if p.get("client_id") == client_id}
    mine = [c for c in contracts if c["project_id"] in pids]
    ids = {c["id"] for c in mine}
    approved = [m for m in milestones if m["contract_id"] in ids and m["status"] == "approved"]
    rated = [r["rating"] for r in reviews if r["contract_id"] in ids and r.get("direction") == "freelancer_to_client"]
    early = [c for c in mine if c.get("kill_fee")]
    return {
        "hires": len(mine),
        "completed": sum(c["status"] == "ended" and not c.get("kill_fee") for c in mine),
        "approved_on_time": round(100 * sum(not m.get("auto_approved") for m in approved) / len(approved)) if approved else None,
        "approvals": len(approved),
        "ended_early": len(early),
        "kill_fees": round(sum(float(c["kill_fee"]) for c in early), 2),
        "rating": round(sum(rated) / len(rated), 1) if rated else None,
        "reviews": len(rated),
    }


def client_records(client_ids: List[str], data: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Dict[str, Any]]:
    projects = {p["id"]: p for p in data.get("projects", [])}
    return {cid: client_record(cid, data.get("contracts", []), data.get("milestones", []), data.get("reviews", []), projects)
            for cid in client_ids}

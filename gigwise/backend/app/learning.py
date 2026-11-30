"""A match score that learns from outcomes.

Every invite, proposal, shortlist, offer and hire is logged in match_events with the score at the time.
This module asks two questions of that history:

1. How well does the score predict who gets hired? (hire rate by score band, and how often the
   highest-scored candidate was the one hired)
2. Which signals actually separate the people who were hired from the other candidates? From that it
   suggests new weights.

The suggestion is NOT applied automatically: the weights must stay identical in the frontend and in
app/matching.py, and users see them. Run the report monthly and apply a suggestion by editing WEIGHTS in
app/matching.py and W in gigwise/frontend/index.html together (CLAUDE.md rule 3).

Run it against the database:   .venv/bin/python -m app.learning   (from gigwise/backend)
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import matching

MIN_HIRES = 10        # below this, too little data to suggest anything
MIN_CANDIDATES = 30
LEARNING_RATE = 2.0   # how strongly a signal's lift moves its weight
CONSIDERED = {"invite", "proposal", "shortlist", "offer", "hire", "offer_declined", "backed_out"}
BANDS = [("Top match (80+)", 80, 101), ("Strong (65-79)", 65, 80), ("Good (50-64)", 50, 65), ("Partial (under 50)", 0, 50)]


def labelled_pairs(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """For every project where someone was hired: each freelancer who was considered (invited, applied,
    shortlisted or made an offer), labelled hired or not, with the best score they had at the time.
    A freelancer who backed out after being hired doesn't count as a successful hire."""
    by_project: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for e in events:
        pid, fid = e.get("project_id"), e.get("freelancer_id")
        if not pid or not fid or e.get("event") not in CONSIDERED:
            continue
        pair = by_project.setdefault(pid, {}).setdefault(fid, {"project_id": pid, "freelancer_id": fid,
                                                              "score": None, "hired": False, "backed_out": False})
        if e.get("score") is not None:
            pair["score"] = max(pair["score"] or 0, e["score"])
        if e["event"] == "hire":
            pair["hired"] = True
        if e["event"] == "backed_out":
            pair["backed_out"] = True
    out = []
    for pairs in by_project.values():
        if not any(p["hired"] and not p["backed_out"] for p in pairs.values()):
            continue  # no lasting hire yet: nothing to learn from this project
        for p in pairs.values():
            out.append({**p, "hired": p["hired"] and not p["backed_out"]})
    return out


def report(events: List[Dict[str, Any]], projects: Dict[str, Dict[str, Any]],
           freelancers: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    pairs = [p for p in labelled_pairs(events) if p["score"] is not None]
    hires = [p for p in pairs if p["hired"]]
    bands = []
    for name, lo, hi in BANDS:
        inb = [p for p in pairs if lo <= p["score"] < hi]
        h = sum(p["hired"] for p in inb)
        bands.append({"band": name, "candidates": len(inb), "hired": h,
                      "hire_rate": round(100 * h / len(inb)) if inb else None})
    # How often the hired person was the highest-scored candidate on their project
    top = 0
    for pid in {p["project_id"] for p in hires}:
        cand = [p for p in pairs if p["project_id"] == pid]
        best = max(p["score"] for p in cand)
        top += any(p["hired"] and p["score"] == best for p in cand)
    projects_hired = len({p["project_id"] for p in hires})
    enough = len(hires) >= MIN_HIRES and len(pairs) >= MIN_CANDIDATES
    return {
        "hires": len(hires), "candidates": len(pairs), "projects": projects_hired,
        "hired_strong_or_top": round(100 * sum(p["score"] >= 65 for p in hires) / len(hires)) if hires else None,
        "hired_top_pick": round(100 * top / projects_hired) if projects_hired else None,
        "bands": bands,
        "weights": suggest_weights(pairs, projects, freelancers) if enough else None,
        "current_weights": dict(matching.WEIGHTS),
        "enough_data": enough, "min_hires": MIN_HIRES, "min_candidates": MIN_CANDIDATES,
    }


def suggest_weights(pairs: List[Dict[str, Any]], projects: Dict[str, Dict[str, Any]],
                    freelancers: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Lift of each signal = its average among hired candidates minus among the others (0..1 scale),
    recomputed from today's profiles and projects. Signals that separate hires get more weight."""
    pos: Dict[str, List[float]] = {k: [] for k in matching.WEIGHTS}
    neg: Dict[str, List[float]] = {k: [] for k in matching.WEIGHTS}
    for p in pairs:
        proj, f = projects.get(p["project_id"]), freelancers.get(p["freelancer_id"])
        if not proj or not f:
            continue
        parts = matching.score(f, proj)["parts"]
        for k in matching.WEIGHTS:
            (pos if p["hired"] else neg)[k].append(float(parts[k]))
    if not all(pos[k] and neg[k] for k in matching.WEIGHTS):
        return None
    mean = lambda xs: sum(xs) / len(xs)
    lift = {k: mean(pos[k]) - mean(neg[k]) for k in matching.WEIGHTS}
    raw = {k: matching.WEIGHTS[k] * max(0.25, 1 + LEARNING_RATE * lift[k]) for k in matching.WEIGHTS}
    total = sum(raw.values())
    suggested = {k: round(v / total, 2) for k, v in raw.items()}
    # keep the sum exactly 1.00 after rounding
    biggest = max(suggested, key=suggested.get)
    suggested[biggest] = round(suggested[biggest] + 1 - sum(suggested.values()), 2)
    return {"suggested": suggested, "lift": {k: round(v, 3) for k, v in lift.items()}}


if __name__ == "__main__":  # monthly report against the real database
    from .db import get_client
    sb = get_client()
    for world in ("real", "demo"):
        ps = {p["id"]: p for p in sb.table("projects").select("*").eq("world", world).execute().data or []}
        fs = {f["id"]: f for f in sb.table("freelancers").select("*").eq("world", world).execute().data or []}
        ev = [e for e in sb.table("match_events").select("*").execute().data or [] if e.get("project_id") in ps]
        r = report(ev, ps, fs)
        print(f"\n== {world}: {r['hires']} hires from {r['candidates']} candidates on {r['projects']} projects")
        print(f"   hired a Strong or Top match: {r['hired_strong_or_top']}% · hired the highest-scored candidate: {r['hired_top_pick']}%")
        for b in r["bands"]:
            print(f"   {b['band']:<20} {b['candidates']:>4} candidates  {b['hired']:>3} hired  rate {b['hire_rate']}%")
        if r["weights"]:
            print("   suggested weights:", r["weights"]["suggested"], " (current:", r["current_weights"], ")")
        else:
            print(f"   not enough data to suggest weights yet (need {r['min_hires']} hires and {r['min_candidates']} candidates)")

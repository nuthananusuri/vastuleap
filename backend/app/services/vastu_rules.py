from typing import Dict, Tuple, List, Optional
import math

def quadrant_of_point(x: float, y: float, W: float, H: float) -> str:
    mid_x = W / 2.0
    mid_y = H / 2.0
    if x > mid_x and y > mid_y:
        return "NE"
    if x <= mid_x and y > mid_y:
        return "NW"
    if x > mid_x and y <= mid_y:
        return "SE"
    return "SW"

DEFAULT_ROOM_PREFERENCES: Dict[str, List[str]] = {
    "kitchen": ["SE"],
    "master_bedroom": ["SW"],
    "bedroom": ["SW", "NW"],
    "pooja": ["NE"],
    "living": ["NE", "NW"],
    "bathroom": ["NW", "SE"],
    "dining": ["SE", "NE"],
    "study": ["NE", "NW"],
    "entrance": ["NE", "E", "N"],
    "stair": ["SW", "SE", "W"]
}

def preferred_quadrants_for_room(room_name: str) -> List[str]:
    key = room_name.lower().strip()
    return DEFAULT_ROOM_PREFERENCES.get(key, ["NE", "NW", "SE", "SW"])

def pretty_room_name(name: str) -> str:
    return name.replace("_", " ").title()

def rect_centroid(r: dict) -> tuple:
    return (r["x"] + r["w"] / 2.0, r["y"] + r["h"] / 2.0)

def rects_overlap(a: dict, b: dict) -> bool:
    return not (a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"] or
                a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"])
def compute_pref_point(pref: str, W: float, H: float) -> tuple:
    """Return a representative point (x,y) in meters for a preferred quadrant string."""
    pref = pref.upper()
    if pref == "NE":
        return (0.75 * W, 0.75 * H)
    if pref == "NW":
        return (0.25 * W, 0.75 * H)
    if pref == "SE":
        return (0.75 * W, 0.25 * H)
    if pref == "SW":
        return (0.25 * W, 0.25 * H)
    # fallback for directional keys
    if pref in ("N",):
        return (0.5 * W, 0.9 * H)
    if pref in ("E",):
        return (0.9 * W, 0.5 * H)
    if pref in ("S",):
        return (0.5 * W, 0.1 * H)
    if pref in ("W",):
        return (0.1 * W, 0.5 * H)
    return (0.5 * W, 0.5 * H)
def rects_adjacent(a: dict, b: dict, tol: float = 0.01) -> bool:
    """Return True if rectangles a and b touch at edges within a tolerance."""
    left_touch = abs((a["x"] + a["w"]) - b["x"]) <= tol
    right_touch = abs((b["x"] + b["w"]) - a["x"]) <= tol
    top_touch = abs((a["y"] + a["h"]) - b["y"]) <= tol
    bottom_touch = abs((b["y"] + b["h"]) - a["y"]) <= tol
    return (left_touch or right_touch or top_touch or bottom_touch) and not rects_overlap(a, b)

def score_layout(rooms: List[dict], W: float, H: float) -> Tuple[float, dict]:
    """
    Improved scoring:
      - Each room has up to 10 points.
      - Score falls off continuously with distance from best preferred point.
      - Penalize overlaps and kitchen-bathroom adjacency.
      - Return normalized percentage and per-room breakdown.
    """
    per_room = {}
    obtained = 0.0
    max_per_room = 10.0

    # Precompute diag or scale for distance normalization (use max dimension for clarity)
    normalizer = max(W, H)
    if normalizer <= 0:
        normalizer = 1.0

    # Build pairwise overlap penalties once
    overlap_pairs = set()
    for i, a in enumerate(rooms):
        for j, b in enumerate(rooms):
            if i >= j:
                continue
            if rects_overlap(a, b):
                overlap_pairs.add((i, j))

    # find kitchen-bathroom adjacency issues
    kitchen_indices = [i for i, r in enumerate(rooms) if r["name"].lower() == "kitchen"]
    bath_indices = [i for i, r in enumerate(rooms) if r["name"].lower().startswith("bath")]
    kb_adjacent = set()
    for ki in kitchen_indices:
        for bi in bath_indices:
            if rects_overlap(rooms[ki], rooms[bi]) or rects_adjacent(rooms[ki], rooms[bi], tol=0.2):
                kb_adjacent.add((ki, bi))

    # Score each room
    for i, r in enumerate(rooms):
        cx, cy = rect_centroid(r)
        q = quadrant_of_point(cx, cy, W, H)
        prefs = preferred_quadrants_for_room(r["name"])

        # find best preferred point (closest) and distance
        best_dist = None
        best_pref = None
        for pref in prefs:
            px, py = compute_pref_point(pref, W, H)
            d = math.hypot(cx - px, cy - py)
            if best_dist is None or d < best_dist:
                best_dist = d
                best_pref = pref

        # If the centroid exactly in a preferred quadrant (string match), give near-full score.
        base_score = 0.0
        if q in prefs:
            base_score = max_per_room  # best case
        else:
            # Continuous falloff: score = 10 * (1 - (dist / normalizer))
            # Clamp to [0,10]
            if best_dist is None:
                base_score = 0.0
            else:
                # smaller distances -> higher score; scale conservatively
                score_cont = max_per_room * max(0.0, 1.0 - (best_dist / (0.9 * normalizer)))
                base_score = score_cont

        # apply overlap penalty (per room)
        overlap_penalty = 0.0
        for (a, b) in overlap_pairs:
            if i == a or i == b:
                overlap_penalty += 3.0  # -3 points per overlap involvement

        # kitchen-bathroom adjacency penalty (serious)
        kb_penalty = 0.0
        for (ki, bi) in kb_adjacent:
            if i == ki or i == bi:
                kb_penalty += 8.0  # strong penalty

        score = base_score - overlap_penalty - kb_penalty
        score = max(0.0, min(max_per_room, score))

        obtained += score
        per_room_key = f"{r.get('name','room')}_{i}"
        per_room[per_room_key] = {
            "quadrant": q,
            "centroid": (round(cx, 3), round(cy, 3)),
            "best_pref": best_pref,
            "dist_to_pref": round(best_dist, 3) if best_dist is not None else None,
            "raw_score": round(base_score, 3),
            "overlap_penalty": round(overlap_penalty, 3),
            "kb_penalty": round(kb_penalty, 3),
            "score": round(score, 2)
        }

    total_possible = max_per_room * max(1, len(rooms))
    normalized = (obtained / total_possible) * 100.0 if total_possible > 0 else 0.0
    return round(normalized, 2), per_room

def find_critical_issues(rooms: List[dict]) -> List[str]:
    issues = []
    for i, a in enumerate(rooms):
        for j, b in enumerate(rooms):
            if i >= j:
                continue
            if rects_overlap(a, b):
                issues.append(f"Overlap: {pretty_room_name(a['name'])} overlaps {pretty_room_name(b['name'])}")
            names = {a["name"].lower(), b["name"].lower()}
            if "kitchen" in names and "bathroom" in names:
                if rects_overlap(a, b) or rects_adjacent(a, b, tol=0.2):
                    issues.append("Kitchen is adjacent/overlapping with Bathroom (unsanitary).")
    return issues

def generate_suggestions(rooms: List[dict], W: float, H: float) -> List[str]:
    suggestions = []
    issues = find_critical_issues(rooms)
    if any("Kitchen is adjacent" in s for s in issues):
        kitchen_rooms = [r for r in rooms if r["name"].lower() == "kitchen"]
        if kitchen_rooms:
            k = kitchen_rooms[0]
            prefs = preferred_quadrants_for_room("kitchen")
            for pref in prefs:
                px = W * (0.75 if pref in ["NE","SE"] else 0.25)
                py = H * (0.75 if pref in ["NE","NW"] else 0.25)
                suggestions.append(f"Move kitchen centroid near {pref} (approx coords {px:.1f}m, {py:.1f}m) to avoid bathroom adjacency.")
    
    for r in rooms:
        if r["name"].lower() == "bathroom":
            cx, cy = rect_centroid(r)
            q = quadrant_of_point(cx, cy, W, H)
            if q in ["NE","NW"]:
                suggestions.append("Consider moving bathroom away from NE/NW living zones.")

    _, per = score_layout(rooms, W, H)
    for idx, r in enumerate(rooms):
        name = r["name"]
        current_score = per.get(name + f"_{idx}", {}).get("score", 0)
        prefs = preferred_quadrants_for_room(name)
        if prefs:
            best_gain = 0
            best_pref = None
            for pref in prefs:
                px = W * (0.75 if pref in ["NE","SE"] else 0.25)
                py = H * (0.75 if pref in ["NE","NW"] else 0.25)
                gain = 10 - current_score
                if gain > best_gain:
                    best_gain = gain
                    best_pref = pref
            if best_gain > 0 and best_pref:
                suggestions.append(f"Moving {pretty_room_name(name)} toward {best_pref} could improve its score by ~{best_gain}/10.")
    
    unique = []
    for s in suggestions:
        if s not in unique:
            unique.append(s)
    return unique
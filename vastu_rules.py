from typing import Dict, Tuple, List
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
}

def preferred_quadrants_for_room(room_name: str) -> List[str]:
    key = room_name.lower().strip()
    return DEFAULT_ROOM_PREFERENCES.get(key, ["NE", "NW", "SE", "SW"])

def score_layout(rooms: List[dict], W: float, H: float) -> Tuple[float, dict]:
    """
    rooms: list of dicts: {name, x, y, w, h} where x,y is rectangle lower-left corner
    Returns: (normalized_score_0_100, per_room_scores)
    """
    total_possible = 10 * len(rooms)
    obtained = 0
    per_room = {}
    for r in rooms:
        cx = r["x"] + r["w"] / 2.0
        cy = r["y"] + r["h"] / 2.0
        q = quadrant_of_point(cx, cy, W, H)
        prefs = preferred_quadrants_for_room(r["name"])
        score = 0
        if q in prefs:
            score = 10
        else:
            best_dist = None
            for pref in prefs:
                px = W * (0.75 if pref in ["NE","SE"] else 0.25)
                py = H * (0.75 if pref in ["NE","NW"] else 0.25)
                d = math.hypot(cx - px, cy - py)
                if best_dist is None or d < best_dist:
                    best_dist = d
            diag = math.hypot(W, H)
            if best_dist is not None:
                score = 5 if best_dist < diag * 0.25 else 0
        obtained += score
        per_room[r["name"]] = {"quadrant": q, "score": score}
    normalized = (obtained / total_possible) * 100 if total_possible > 0 else 0
    return normalized, per_room

def pretty_room_name(name: str) -> str:
    return name.replace("_", " ").title()

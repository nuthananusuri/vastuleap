from fastapi import FastAPI, Path
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel, Field
from typing import List, Dict, Tuple
import math, random, io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

app = FastAPI(title="VastuLeap API", version="0.1.0")

class GenerateRequest(BaseModel):
    width_m: float = Field(..., gt=0, description="Plot width (m)")
    height_m: float = Field(..., gt=0, description="Plot height (m)")
    bedrooms: int = Field(0, ge=0)
    bathrooms: int = Field(0, ge=0)
    kitchen: bool = Field(False)
    pooja: bool = Field(False)
    orientation: str = Field("North")

def simple_generator(W: float, H: float, bedrooms: int, bathrooms: int, kitchen: bool, pooja: bool):
    rooms = []
    padding = 0.3
    living_w = W * 0.6
    living_h = H * 0.35
    living_x = (W - living_w) / 2.0
    living_y = padding
    rooms.append({"name": "living", "x": living_x, "y": living_y, "w": living_w, "h": living_h})

    if bedrooms > 0:
        bed_w = (W - 3 * padding) * 0.45
        remaining_h = H - living_h - 3 * padding
        per_bed_h = max(1.8, remaining_h / max(1, bedrooms))
        curr_y = living_y + living_h + padding
        for i in range(bedrooms):
            rooms.append({"name": "bedroom", "x": padding, "y": curr_y, "w": bed_w, "h": min(per_bed_h, H*0.25)})
            curr_y += min(per_bed_h, H*0.25) + padding

    if bathrooms > 0:
        bath_w = 1.6
        curr_y = living_y + living_h + padding
        for i in range(bathrooms):
            rooms.append({"name": "bathroom", "x": W - bath_w - padding, "y": curr_y, "w": bath_w, "h": 1.6})
            curr_y += 1.6 + padding

    if kitchen:
        kw = W * 0.35
        kh = H * 0.25
        kx = W - kw - padding
        ky = padding
        rooms.append({"name": "kitchen", "x": kx, "y": ky, "w": kw, "h": kh})

    if pooja:
        psize = min(1.5, W*0.12, H*0.12)
        px = W - psize - padding
        py = H - psize - padding
        rooms.append({"name":"pooja","x":px,"y":py,"w":psize,"h":psize})

    rooms.append({"name":"dining","x": living_x + living_w + padding/2, "y": living_y, "w": min(3.0, W*0.25), "h": living_h * 0.55})

    for r in rooms:
        r["x"] = max(0, min(W - r["w"], r["x"] + random.uniform(-0.15, 0.15)))
        r["y"] = max(0, min(H - r["h"], r["y"] + random.uniform(-0.15, 0.15)))
    return rooms

def rect_centroid(r: dict) -> Tuple[float,float]:
    return (r["x"] + r["w"]/2.0, r["y"] + r["h"]/2.0)

def quadrant_of_point(x: float, y: float, W: float, H: float) -> str:
    mid_x, mid_y = W/2.0, H/2.0
    if x >= mid_x and y >= mid_y: return "NE"
    if x < mid_x and y >= mid_y: return "NW"
    if x >= mid_x and y < mid_y: return "SE"
    return "SW"

DEFAULT_ROOM_PREFERENCES = {
    "kitchen": ["SE"],
    "bedroom": ["SW","NW"],
    "pooja": ["NE"],
    "living": ["NE","NW"],
    "bathroom": ["NW","SE"],
    "dining": ["SE","NE"]
}

def preferred_quadrants_for_room(room_name: str):
    return DEFAULT_ROOM_PREFERENCES.get(room_name.lower(), ["NE","NW","SE","SW"])

def score_layout(rooms: List[dict], W: float, H: float) -> Tuple[float, Dict]:
    total_possible = 10 * max(1, len(rooms))
    obtained = 0
    per_room = {}
    diag = math.hypot(W, H)
    for idx, r in enumerate(rooms):
        cx, cy = rect_centroid(r)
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
            score = 5 if (best_dist is not None and best_dist < 0.25 * diag) else 0
        obtained += score
        per_room[f"{r['name']}_{idx}"] = {"centroid": (round(cx,2), round(cy,2)), "score": score, "quadrant": q}
    normalized = round((obtained / total_possible) * 100, 1) if total_possible > 0 else 0.0
    return normalized, per_room

@app.get("/", tags=["default"])
def root():
    return {"message": "VastuLeap backend running"}

@app.post("/api/generate/floor/{floor_index}", tags=["generate"])
def generate_floor_json(floor_index: int = Path(..., ge=0), body: GenerateRequest = ...):
    rooms = simple_generator(body.width_m, body.height_m, body.bedrooms, body.bathrooms, body.kitchen, body.pooja)
    score, per_room = score_layout(rooms, body.width_m, body.height_m)
    return JSONResponse({
        "floor_index": floor_index,
        "plot": {"width_m": body.width_m, "height_m": body.height_m, "orientation": body.orientation},
        "rooms": rooms,
        "score": score,
        "per_room": per_room
    })

@app.post("/api/generate/floor/{floor_index}/png", tags=["generate"])
def generate_floor_png(floor_index: int = Path(..., ge=0), body: GenerateRequest = ...):
    """
    Generate floor layout and return PNG image (plot).
    This is a POST so the request body schema shows up in Swagger.
    """
    rooms = simple_generator(body.width_m, body.height_m, body.bedrooms, body.bathrooms, body.kitchen, body.pooja)
    W, H = body.width_m, body.height_m
    fig_w = 6
    fig_h = max(4, fig_w * (H / W)) if W>0 else fig_w
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    ax.add_patch(Rectangle((0,0), W, H, fill=False, linewidth=1.8, edgecolor='black'))
    colors = {"living":"#b3cde3","bedroom":"#ccebc5","bathroom":"#fbb4ae","kitchen":"#fed9a6","pooja":"#fddaec","dining":"#decbe4","user_room":"#ffd9b3"}
    for r in rooms:
        rx, ry, rw, rh = float(r.get("x",0)), float(r.get("y",0)), float(r.get("w",0)), float(r.get("h",0))
        color = colors.get(r.get("name", ""), "#e0e0e0")
        ax.add_patch(Rectangle((rx, ry), rw, rh, facecolor=color, edgecolor='black', alpha=0.9))
        ax.text(rx + rw/2.0, ry + rh/2.0, r.get("name","").title(), ha='center', va='center', fontsize=8)
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect('equal', adjustable='box')
    ax.set_xlabel("East → (m)")
    ax.set_ylabel("North ↑ (m)")
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return Response(content=buf.getvalue(), media_type="image/png")
import matplotlib
matplotlib.use("Agg")
import io
from typing import List, Tuple, Optional
from PIL import Image
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

try:
    from app.services.vastu_rules import score_layout, rects_overlap, rects_adjacent
except Exception:
    from .vastu_rules import score_layout, rects_overlap, rects_adjacent

def simple_generator(W: float, H: float, bedrooms: int, bathrooms: int, kitchen: bool, pooja: bool, orientation: str = "North"):
    rooms = []
    padding = 0.3
    living_w = W * 0.6
    living_h = H * 0.35
    living_x = (W - living_w) / 2.0
    living_y = H - living_h - padding
    rooms.append({"name": "living", "x": living_x, "y": living_y, "w": living_w, "h": living_h})

    if bedrooms > 0:
        bed_w = (W - 2*padding) * 0.45
        remaining_h = H - living_h - 3*padding
        per_bed_h = max(1.8, remaining_h / max(1, bedrooms))
        curr_y = padding
        for i in range(bedrooms):
            rooms.append({"name": "bedroom", "x": padding, "y": curr_y, "w": bed_w, "h": min(per_bed_h, H*0.25)})
            curr_y += min(per_bed_h, H*0.25) + padding

    if bathrooms > 0:
        bath_size = 1.6
        curr_y = padding
        for i in range(bathrooms):
            rooms.append({"name": "bathroom", "x": W - bath_size - padding, "y": curr_y, "w": bath_size, "h": 1.6})
            curr_y += 1.6 + padding

    if kitchen:
        kw = W * 0.35
        kh = H * 0.25
        attempts = [("SE", W-kw-padding, padding), ("NE", W-kw-padding, H-kh-padding), ("SW", padding, padding), ("NW", padding, H-kh-padding)]
        placed = False
        for label, kx, ky in attempts:
            candidate = {"name":"kitchen","x":kx,"y":ky,"w":kw,"h":kh}
            conflict = False
            for r in rooms:
                if r["name"] == "bathroom":
                    if rects_overlap(candidate, r) or rects_adjacent(candidate, r, tol=0.2):
                        conflict = True
                        break
            if not conflict:
                rooms.append(candidate)
                placed = True
                break
        if not placed:
            kx, ky = attempts[-1][1], attempts[-1][2]
            rooms.append({"name":"kitchen","x":kx,"y":ky,"w":kw,"h":kh})

    if pooja:
        psize = min(1.5, W*0.12, H*0.12)
        px = W - psize - padding
        py = H - psize - padding
        rooms.append({"name":"pooja","x":px,"y":py,"w":psize,"h":psize})

    dsize_w = min(3.0, W * 0.25)
    rooms.append({"name":"dining","x":living_x+living_w+padding/2,"y":living_y,"w":dsize_w,"h":living_h*0.6})

    import random
    for r in rooms:
        r["x"] = max(0, min(W - r["w"], r["x"] + random.uniform(-0.2, 0.2)))
        r["y"] = max(0, min(H - r["h"], r["y"] + random.uniform(-0.2, 0.2)))
    return rooms

def plot_rooms_to_png(rooms: List[dict], W: float, H: float, blueprint_pil: Optional[Image.Image]=None, m_per_px: Optional[float]=None) -> bytes:
    fig_w = 6
    fig_h = max(4, fig_w * (H / W)) if W>0 else fig_w
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    if blueprint_pil is not None:
        w_px, h_px = blueprint_pil.size
        if m_per_px:
            img_W = w_px * m_per_px
            img_H = h_px * m_per_px
            ax.imshow(np.array(blueprint_pil), origin='upper', extent=[0,img_W,0,img_H], aspect='auto')
            ax.set_xlim(0, max(W, img_W))
            ax.set_ylim(0, max(H, img_H))
        else:
            ax.imshow(np.array(blueprint_pil), origin='upper', extent=[0,w_px,0,h_px], aspect='auto')
            ax.set_xlim(0, max(W, w_px))
            ax.set_ylim(0, max(H, h_px))
    else:
        ax.set_xlim(0, W)
        ax.set_ylim(0, H)
    ax.add_patch(Rectangle((0,0), W, H, fill=False, linewidth=2, edgecolor='black'))
    colors = {"living":"#b3cde3","bedroom":"#ccebc5","bathroom":"#fbb4ae","kitchen":"#fed9a6","pooja":"#fddaec","dining":"#decbe4","default":"#e0e0e0"}
    for r in rooms:
        name = r.get("name","")
        base = name if name in colors else "default"
        ax.add_patch(Rectangle((r["x"], r["y"]), r["w"], r["h"], facecolor=colors.get(base, "#e0e0e0"), edgecolor='k', alpha=0.9))
        ax.text(r["x"]+r["w"]/2, r["y"]+r["h"]/2, name.title(), ha='center', va='center', fontsize=8)
    ax.set_aspect('equal', adjustable='box')
    ax.set_xlabel("East → (m)")
    ax.set_ylabel("North ↑ (m)")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches='tight', dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()

def generate_and_score_floor(width: float, height: float, bedrooms: int, bathrooms: int, kitchen: bool, pooja: bool, orientation: str="North", uploaded_image_path: Optional[str]=None, scale_m_per_px: Optional[float]=None, floor_index: int=0) -> Tuple[list, float, dict, bytes]:
    blueprint_pil = None
    try:
        if uploaded_image_path:
            blueprint_pil = Image.open(uploaded_image_path).convert("RGBA")
    except Exception:
        blueprint_pil = None
    rooms = simple_generator(width, height, bedrooms, bathrooms, kitchen, pooja, orientation=orientation)
    score, per_room = score_layout(rooms, width, height)
    png_bytes = plot_rooms_to_png(rooms, width, height, blueprint_pil=blueprint_pil, m_per_px=scale_m_per_px)
    return rooms, score, per_room, png_bytes

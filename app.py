import requests
API_URL = "http://127.0.0.1:8000"
from vastu_rules import (
    score_layout,
    pretty_room_name,
    find_critical_issues,
    generate_suggestions,
    rects_overlap,
    rects_adjacent
)
from vastu_rules import rects_overlap, rects_adjacent
import streamlit as st
from pydantic import BaseModel, Field
from typing import List
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from vastu_rules import score_layout, pretty_room_name
import random
import cv2
import numpy as np
from PIL import Image, ImageOps, ImageChops
import os  
from typing import Optional


def autocrop_image(pil_img: Image.Image, bgcolor=(255,255,255)):
    bg = Image.new(pil_img.mode, pil_img.size, bgcolor)
    diff = ImageChops.difference(pil_img, bg)
    bbox = diff.getbbox()
    if bbox:
        return pil_img.crop(bbox)
    return pil_img

def deskew_image_cv(pil_img: Image.Image, max_skew=5.0):
    arr = cv2.cvtColor(np.array(pil_img.convert("RGB")), cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(arr, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100, minLineLength=min(arr.shape)//4, maxLineGap=20)
    angle = 0.0
    if lines is not None:
        angles = []
        for x1,y1,x2,y2 in lines[:,0]:
            a = np.degrees(np.arctan2(y2-y1, x2-x1))
            angles.append(a)
        if angles:
            med = np.median(angles)
            if med > 90:
                med -= 180
            if med < -90:
                med += 180
            angle = med
    if abs(angle) > max_skew:
        angle = 0.0
    if abs(angle) > 0.1:
        rotated = pil_img.rotate(-angle, resample=Image.BICUBIC, expand=True, fillcolor=(255,255,255))
        return rotated
    return pil_img

def prepare_blueprint(path_or_pil, autocrop=True, deskew=True):
    if isinstance(path_or_pil, str):
        pil = Image.open(path_or_pil)
    else:
        pil = path_or_pil
    pil = pil.convert("RGBA")
    if autocrop:
        try:
            pil = autocrop_image(pil)
        except Exception:
            pass
    if deskew:
        try:
            pil = deskew_image_cv(pil)
        except Exception:
            pass
    return pil.convert("RGBA")
def compute_scale_from_user_or_fit(pil_img: Image.Image, user_scale: Optional[float], target_W_m: float=None, target_H_m: float=None):
    if user_scale and user_scale > 0:
        return float(user_scale)
    w_px, h_px = pil_img.size
    if target_W_m and target_H_m:
        scale_x = target_W_m / w_px
        scale_y = target_H_m / h_px
        return min(scale_x, scale_y)
    return 0.01
st.set_page_config(page_title="VastuLeap Prototype - Step2", layout="centered")
st.title("VastuLeap — Step 2: Basic Generator & Vastu Scoring")

class PlotInput(BaseModel):
    plot_width_m: float = Field(..., gt=0)
    plot_height_m: float = Field(..., gt=0)
    orientation: str = Field(...)

st.sidebar.header("Plot & Basic Inputs")
w = st.sidebar.number_input("Plot width (m)", min_value=2.0, value=8.0, step=0.5)
h = st.sidebar.number_input("Plot height (m)", min_value=2.0, value=10.0, step=0.5)
orientation = st.sidebar.selectbox("Orientation (main entrance)", ["North", "East", "South", "West"])
num_bedrooms = st.sidebar.slider("Bedrooms", min_value=0, max_value=4, value=2)
num_bathrooms = st.sidebar.slider("Bathrooms", min_value=0, max_value=3, value=2)
kitchen = st.sidebar.checkbox("Include kitchen", value=True)
pooja = st.sidebar.checkbox("Include pooja (prayer) room", value=False)

try:
    inputs = PlotInput(plot_width_m=w, plot_height_m=h, orientation=orientation)
    st.sidebar.success("Inputs valid")
except Exception as e:
    st.sidebar.error(f"Invalid input: {e}")
    st.stop()

st.subheader("Inputs summary")
st.write(f"- Plot: {w} m × {h} m")
st.write(f"- Orientation: {orientation}")
st.write(f"- Bedrooms: {num_bedrooms}, Bathrooms: {num_bathrooms}, Kitchen: {kitchen}, Pooja: {pooja}")

from typing import Dict, Tuple, List, Optional
import math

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
        
        attempts = []
        attempts.append(("SE", W - kw - padding, padding))
        
        attempts.append(("NE", W - kw - padding, H - kh - padding))
        attempts.append(("SW", padding, padding))
        attempts.append(("NW", padding, H - kh - padding))
        placed = False
        for label, kx, ky in attempts:
            candidate = {"name": "kitchen", "x": kx, "y": ky, "w": kw, "h": kh}
            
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
        rooms.append({"name": "pooja", "x": px, "y": py, "w": psize, "h": psize})

    dsize_w = min(3.0, W * 0.25)
    rooms.append({"name": "dining", "x": living_x + living_w + padding/2, "y": living_y, "w": dsize_w, "h": living_h * 0.6})

    import random
    for r in rooms:
        r["x"] = max(0, min(W - r["w"], r["x"] + random.uniform(-0.2, 0.2)))
        r["y"] = max(0, min(H - r["h"], r["y"] + random.uniform(-0.2, 0.2)))
    return rooms

def plot_layout_with_blueprint(rooms, W, H, blueprint_pil: Image.Image = None, m_per_px: float = None, show_axes=True, title="Generated 2D Layout (meters)"):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    import numpy as _np
    fig_w = 6
    fig_h = max(4, fig_w * (H / W)) if W>0 else fig_w
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    if blueprint_pil is not None:
        w_px, h_px = blueprint_pil.size
        if m_per_px:
            img_W = w_px * m_per_px
            img_H = h_px * m_per_px
            ax.imshow(_np.array(blueprint_pil), origin='upper', extent=[0, img_W, 0, img_H], aspect='auto')
            maxW = max(W, img_W)
            maxH = max(H, img_H)
            ax.set_xlim(0, maxW)
            ax.set_ylim(0, maxH)
        else:
            ax.imshow(_np.array(blueprint_pil), origin='upper', extent=[0, w_px, 0, h_px], aspect='auto')
            ax.set_xlim(0, max(W, w_px))
            ax.set_ylim(0, max(H, h_px))
    else:
        ax.set_xlim(0, W)
        ax.set_ylim(0, H)

    ax.add_patch(Rectangle((0,0), W, H, fill=False, linewidth=2, edgecolor='black'))
    colors = {
        "living": "#b3cde3", "bedroom": "#ccebc5", "bathroom": "#fbb4ae",
        "kitchen": "#fed9a6", "pooja": "#fddaec", "dining": "#decbe4", "default": "#e0e0e0"
    }
    for r in rooms:
        name = r["name"]
        base = name if name in colors else "default"
        rect = Rectangle((r["x"], r["y"]), r["w"], r["h"],
                         facecolor=colors.get(base, colors["default"]), edgecolor="k", alpha=0.75, linewidth=1.2)
        ax.add_patch(rect)
        cx = r["x"] + r["w"]/2.0
        cy = r["y"] + r["h"]/2.0
        ax.text(cx, cy, name.replace("_"," ").title(), ha="center", va="center", fontsize=8)

    if not show_axes:
        ax.axis('off')
    else:
        ax.set_xlabel("East → (meters)")
        ax.set_ylabel("North ↑ (meters)")
    ax.set_title(title)
    ax.set_aspect('equal', adjustable='box')
    plt.tight_layout()
    return fig


# --- Upload blueprint image + drawable canvas + generate + scoring (combined replacement) ---

# Optional: import canvas safely (monkeypatch handled earlier if needed)
try:
    from streamlit_drawable_canvas import st_canvas
except Exception:
    st_canvas = None
    st.warning("Optional dependency 'streamlit-drawable-canvas' not available — drawing disabled.")

from pdf2image import convert_from_bytes

def pdf_to_pil_firstpage(pdf_bytes: bytes):
    pages = convert_from_bytes(pdf_bytes, dpi=150)
    return pages[0] if pages else None

def save_uploaded_file(uploaded, folder="uploads"):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, uploaded.name)
    with open(path, "wb") as f:
        f.write(uploaded.getbuffer())
    return path

# ensure building structure in session state
if "building" not in st.session_state:
    st.session_state["building"] = {"floors": []}

# sidebar: choose number of floors and current floor index
st.sidebar.header("Building & Floors")
num_floors = int(st.sidebar.number_input("Number of floors", min_value=1, max_value=6, value=1, step=1))
if "current_floor" not in st.session_state:
    st.session_state["current_floor"] = 0

# create floors slots if missing
while len(st.session_state["building"]["floors"]) < num_floors:
    st.session_state["building"]["floors"].append({
        "floor_index": len(st.session_state["building"]["floors"]),
        "rooms": [],            # in meters
        "rooms_px": None,       # traced px coords (optional)
        "uploaded_image": None,
        "scale_m_per_px": None
    })

# pick current floor
if num_floors > 1:
    current_floor = st.sidebar.slider("Select floor", 0, num_floors - 1, st.session_state.get("current_floor", 0))
else:
    current_floor = 0
    st.sidebar.write("Selected: Ground Floor (only one floor)")
st.session_state["current_floor"] = current_floor

# local handle for UI edits of the selected floor
floor = st.session_state["building"]["floors"][current_floor]
st.write(f"### Floor {current_floor+1}")

# --- Upload blueprint ---
uploaded = st.file_uploader("Upload blueprint (JPG/PNG/PDF) — optional", type=["jpg","jpeg","png","pdf"], key=f"uploader_{current_floor}")
if uploaded:
    try:
        if uploaded.type == "application/pdf":
            pil_img = pdf_to_pil_firstpage(uploaded.read())
        else:
            pil_img = Image.open(uploaded)
        # show preview
        st.image(pil_img, caption="Blueprint Preview", use_column_width=True)
        # save to disk and store path in floor
        file_path = save_uploaded_file(uploaded)
        floor["uploaded_image"] = file_path
        st.success("Blueprint uploaded and saved for this floor.")
    except Exception as e:
        st.error(f"Failed to read uploaded file: {e}")

# --- Canvas for tracing rooms (optional) ---
st.write("Draw rectangles to mark rooms (Drawing Mode: Rectangle) — optional")
background = None
if floor.get("uploaded_image"):
    try:
        background = Image.open(floor["uploaded_image"]).convert("RGBA")
    except Exception:
        background = None

if st_canvas is not None:
    canvas_result = st_canvas(
        fill_color="rgba(255, 165, 0, 0.3)",
        stroke_width=2,
        background_image=background,
        update_streamlit=True,
        height=500,
        drawing_mode="rect",
        key=f"canvas_{current_floor}"
    )
else:
    canvas_result = None

# Parse canvas shapes and show Save button
if canvas_result and canvas_result.json_data and "objects" in canvas_result.json_data:
    shapes = canvas_result.json_data["objects"]
    traced_rooms = []
    for obj in shapes:
        if obj.get("type") == "rect":
            traced_rooms.append({
                "x_px": obj.get("left", 0),
                "y_px": obj.get("top", 0),
                "w_px": obj.get("width", 0),
                "h_px": obj.get("height", 0)
            })
    st.info(f"Detected {len(traced_rooms)} drawn rooms on canvas.")
    if st.button("Save traced rooms for this floor"):
        floor["rooms_px"] = traced_rooms
        st.success("Saved traced rooms to floor data.")

# Allow manual removal of traced rooms if needed
if floor.get("rooms_px"):
    st.write(f"Saved traced rooms: {len(floor['rooms_px'])}")
    if st.button("Clear saved traced rooms for this floor"):
        floor["rooms_px"] = None
        st.success("Cleared traced rooms.")

# --- Set scale (meters per pixel) ---
st.write("Specify scale (meters per pixel) for traced blueprint (optional)")
scale_val = st.text_input("Example: 0.01", key=f"scale_{current_floor}")
if st.button("Set scale for this floor"):
    try:
        floor["scale_m_per_px"] = float(scale_val)
        st.success(f"Scale set for floor {current_floor+1}: {floor['scale_m_per_px']} m/px")
    except Exception:
        st.error("Please enter a valid numeric scale (e.g., 0.01)")

# Quick helper: sync current floor edits into session_state building (used by Generate)
def sync_current_floor_into_building():
    building = st.session_state.get("building", {"floors": []})
    # ensure slot exists
    while len(building["floors"]) <= current_floor:
        building["floors"].append({
            "floor_index": len(building["floors"]),
            "rooms": [], "rooms_px": None, "uploaded_image": None, "scale_m_per_px": None
        })
    # copy relevant keys from local floor variable (already referencing session_state)
    building["floors"][current_floor]["uploaded_image"] = floor.get("uploaded_image", building["floors"][current_floor].get("uploaded_image"))
    building["floors"][current_floor]["rooms_px"] = floor.get("rooms_px", building["floors"][current_floor].get("rooms_px"))
    building["floors"][current_floor]["rooms"] = floor.get("rooms", building["floors"][current_floor].get("rooms"))
    building["floors"][current_floor]["scale_m_per_px"] = floor.get("scale_m_per_px", building["floors"][current_floor].get("scale_m_per_px"))
    st.session_state["building"] = building

# --- Generate Layout button (page area) ---
# ---------- REPLACEMENT: Generate Layout for All Floors (via backend API) ----------
import requests, base64
from io import BytesIO
from PIL import Image

API_BASE = "http://127.0.0.1:8000"  # change if your backend runs elsewhere

def call_generate_api(floor_index:int, payload:dict, timeout=60):
    url = f"{API_BASE}/api/generate/floor/{floor_index}"
    r = requests.post(url, json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()

if st.button("Generate Layout for All Floors (API)"):
    # ensure latest UI changes sync to building state
    try:
        sync_current_floor_into_building()
    except Exception:
        # if function not present, ignore and proceed (keeps backward compat)
        pass

    building = st.session_state.get("building", {"floors": []})
    floors = building.get("floors", [])
    n_floors = len(floors)
    if n_floors == 0:
        st.error("No floors defined in session_state building. Set Number of floors in sidebar.")
        st.stop()

    per_floor_scores = []

    for idx, fl in enumerate(floors):
        st.write(f"--- Processing Floor {idx+1} ---")

        # assemble payload using saved floor metadata when available
        # fallback to global W/H/bedrooms/bathrooms/kitchen/pooja if not set per-floor
        width_m = fl.get("plot_width_m", w) if fl.get("plot_width_m") else w
        height_m = fl.get("plot_height_m", h) if fl.get("plot_height_m") else h

        # determine bedroom/bathroom count for this floor if stored, else try distribution
        bedrooms = fl.get("bedrooms", None)
        bathrooms = fl.get("bathrooms", None)
        if bedrooms is None or bathrooms is None:
            # distribute evenly as before
            b_total = int(num_bedrooms)
            ba_total = int(num_bathrooms)
            bedrooms_per_floor = [b_total // n_floors] * n_floors
            for i in range(b_total % n_floors):
                bedrooms_per_floor[i] += 1
            baths_per_floor = [ba_total // n_floors] * n_floors
            for i in range(ba_total % n_floors):
                baths_per_floor[i] += 1
            bedrooms = bedrooms_per_floor[idx]
            bathrooms = baths_per_floor[idx]

        kitchen_flag = fl.get("kitchen", kitchen)
        pooja_flag = fl.get("pooja", pooja)

        payload = {
            "floor_index": idx,
            "width_m": float(width_m),
            "height_m": float(height_m),
            "bedrooms": int(bedrooms),
            "bathrooms": int(bathrooms),
            "kitchen": bool(kitchen_flag),
            "pooja": bool(pooja_flag),
            "uploaded_image_path": fl.get("uploaded_image", None),
            "scale_m_per_px": fl.get("scale_m_per_px", None)
        }

        # Call backend to generate
        try:
            resp = call_generate_api(idx, payload, timeout=90)
        except requests.exceptions.RequestException as e:
            st.error(f"API generation failed for Floor {idx+1}: {e}")
            # fallback: try local generation so UI still shows something
            try:
                rooms = fl.get("rooms") or simple_generator(width_m, height_m, bedrooms, bathrooms, kitchen_flag, pooja_flag, orientation=orientation)
                sc, per_room = score_layout(rooms, width_m, height_m)
                per_floor_scores.append(sc)
                st.metric(f"Floor {idx+1} Vastu Score (local fallback)", f"{sc:.1f}/100")
                fig = plot_layout_with_blueprint(rooms, width_m, height_m, blueprint_pil=None)
                st.pyplot(fig)
                continue
            except Exception as fallback_err:
                st.write("Fallback generator failed:", fallback_err)
                continue

        # handle successful API response
        score = resp.get("score", 0.0)
        per_room = resp.get("per_room", {})
        rooms_from_api = resp.get("rooms", [])
        png_b64 = resp.get("png_base64", None)

        per_floor_scores.append(score)
        st.metric(f"Floor {idx+1} Vastu Score", f"{score:.1f}/100")

        # issues & suggestions: prefer backend if included, else compute locally
        try:
            if rooms_from_api:
                issues = find_critical_issues(rooms_from_api)
                suggestions = generate_suggestions(rooms_from_api, width_m, height_m)
            else:
                issues = find_critical_issues(fl.get("rooms", []))
                suggestions = generate_suggestions(fl.get("rooms", []), width_m, height_m)
            if issues:
                st.error(f"Floor {idx+1} - Critical issues:")
                for it in issues:
                    st.write(f"- {it}")
            else:
                st.success(f"Floor {idx+1} - No critical adjacency/overlap issues.")
            if suggestions:
                st.warning(f"Floor {idx+1} - Suggestions:")
                for s in suggestions[:6]:
                    st.write(f"- {s}")
        except Exception as e:
            st.write("Issues/suggestions check error:", e)

        # display returned image if present
        if png_b64:
            try:
                png_bytes = base64.b64decode(png_b64)
                st.image(png_bytes, caption=f"Floor {idx+1} (generated)", use_column_width=True)
            except Exception as e:
                st.write("Failed to decode/display API image:", e)
                # fallback to local plotting if rooms available
                try:
                    fig = plot_layout_with_blueprint(rooms_from_api if rooms_from_api else fl.get("rooms", []), width_m, height_m)
                    st.pyplot(fig)
                except Exception as e2:
                    st.write("Fallback plot failed:", e2)
        else:
            # no image — fallback to plotting local rooms
            try:
                fig = plot_layout_with_blueprint(rooms_from_api if rooms_from_api else fl.get("rooms", []), width_m, height_m)
                st.pyplot(fig)
            except Exception as e:
                st.write("Plotting error:", e)

        # persist rooms returned by API back to session_state floor
        if rooms_from_api:
            fl["rooms"] = rooms_from_api

    # aggregate building score (simple average)
    if per_floor_scores:
        avg = sum(per_floor_scores) / len(per_floor_scores)
        st.metric("🏠 Aggregate Building Vastu Score", f"{avg:.1f}/100")

    # save floors back to session state explicitly
    st.session_state["building"]["floors"] = floors
    st.success("All floors processed.")
# ---------- end replacement ----------

# --- Compute Building Score button (optional separate action) ---
if st.button("Compute Building Score"):
    building = st.session_state.get("building", {"floors": []})
    tot = 0.0
    cnt = 0
    for i, fl in enumerate(building.get("floors", [])):
        rooms = fl.get("rooms", [])
        if not rooms:
            # try convert rooms_px if available
            if fl.get("rooms_px") and fl.get("uploaded_image"):
                bp_pil = prepare_blueprint(fl["uploaded_image"])
                s = fl.get("scale_m_per_px", compute_scale_from_user_or_fit(bp_pil, None, target_W_m=w, target_H_m=h))
                img_w_px, img_h_px = (bp_pil.size if bp_pil is not None else (1000,1000))
                converted = []
                for r in fl.get("rooms_px", []):
                    x_m = r["x_px"] * s
                    y_m = (img_h_px - (r["y_px"] + r["h_px"])) * s
                    w_m = r["w_px"] * s
                    h_m = r["h_px"] * s
                    converted.append({"name":"user_room","x":x_m,"y":y_m,"w":w_m,"h":h_m})
                rooms = converted
                fl["rooms"] = rooms
        if rooms:
            sc, _ = score_layout(rooms, w, h)
            st.write(f"Floor {i+1} Score: {sc:.1f}")
            tot += sc
            cnt += 1
    overall = (tot / cnt) if cnt > 0 else 0.0
    st.metric("Overall Building Vastu Score", f"{overall:.1f}/100")
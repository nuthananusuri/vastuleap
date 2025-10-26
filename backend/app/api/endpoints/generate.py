from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import base64
from typing import Optional
from app.services.generator import generate_and_score_floor

router = APIRouter()

class GenerateRequest(BaseModel):
    floor_index: int
    width_m: float
    height_m: float
    bedrooms: int
    bathrooms: int
    kitchen: bool
    pooja: bool
    uploaded_image_path: Optional[str] = None
    scale_m_per_px: Optional[float] = None


from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import io, base64, os
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from app.services.generator import simple_generator, score_layout

router = APIRouter()

class GenerateRequest(BaseModel):
    width_m: float
    height_m: float
    bedrooms: int
    bathrooms: int
    kitchen: bool
    pooja: bool

@router.post("/generate/floor/{floor_index}")
def generate_floor(floor_index: int, req: GenerateRequest):
    try:
        # Generate rooms
        rooms = simple_generator(
            req.width_m, req.height_m, req.bedrooms,
            req.bathrooms, req.kitchen, req.pooja, orientation="North"
        )

        # Score layout
        score_percent, per_room = score_layout(rooms, req.width_m, req.height_m)

        # Plot layout to memory
        fig, ax = plt.subplots(figsize=(6, 5))
        colors = {"living":"#b3cde3","bedroom":"#ccebc5","bathroom":"#fbb4ae",
                  "kitchen":"#fed9a6","pooja":"#fddaec","dining":"#decbe4"}

        for r in rooms:
            rect = Rectangle((r["x"], r["y"]), r["w"], r["h"],
                             facecolor=colors.get(r["name"], "#e0e0e0"),
                             edgecolor='black', alpha=0.9)
            ax.add_patch(rect)
            ax.text(r["x"]+r["w"]/2, r["y"]+r["h"]/2, r["name"].title(),
                    ha='center', va='center', fontsize=8)

        ax.set_xlim(0, req.width_m)
        ax.set_ylim(0, req.height_m)
        ax.set_xlabel("East → (m)")
        ax.set_ylabel("North ↑ (m)")
        ax.set_aspect('equal', adjustable='box')
        plt.tight_layout()

        # Save to memory as PNG
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches='tight', dpi=120)
        plt.close(fig)
        buf.seek(0)
        png_base64 = base64.b64encode(buf.read()).decode("utf-8")

        return {
            "floor_index": floor_index,
            "score": score_percent,
            "rooms": rooms,
            "png_base64": png_base64
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    png_b64 = base64.b64encode(png_bytes).decode("ascii") if png_bytes else None
    return {"score": float(score), "per_room": per_room, "png_base64": png_b64, "rooms": rooms}

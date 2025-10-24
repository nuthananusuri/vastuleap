import streamlit as st
from pydantic import BaseModel, Field

st.set_page_config(page_title="VastuLeap Prototype", layout="centered")
st.title("VastuLeap — Prototype (Step 1)")
st.markdown("**Purpose:** Quick skeleton UI. Enter plot info and press Generate Layout (placeholder).")

class PlotInput(BaseModel):
    plot_width_m: float = Field(..., gt=0, description="Width of plot in meters")
    plot_height_m: float = Field(..., gt=0, description="Height of plot in meters")
    orientation: str = Field(..., description="Plot orientation (North, East, South, West)")
    num_bedrooms: int = Field(1, ge=0, le=10)
    num_bathrooms: int = Field(1, ge=0, le=10)
    kitchen: bool = True

st.sidebar.header("Plot & Basic Inputs")
w = st.sidebar.number_input("Plot width (m)", min_value=1.0, value=8.0, step=0.5)
h = st.sidebar.number_input("Plot height (m)", min_value=1.0, value=10.0, step=0.5)
orientation = st.sidebar.selectbox("Orientation", ["North", "East", "South", "West"])
num_bedrooms = st.sidebar.slider("Bedrooms", min_value=0, max_value=6, value=2)
num_bathrooms = st.sidebar.slider("Bathrooms", min_value=0, max_value=4, value=2)
kitchen = st.sidebar.checkbox("Include kitchen", value=True)

try:
    inputs = PlotInput(
        plot_width_m=w,
        plot_height_m=h,
        orientation=orientation,
        num_bedrooms=num_bedrooms,
        num_bathrooms=num_bathrooms,
        kitchen=kitchen,
    )
    st.sidebar.success("Inputs valid")
except Exception as e:
    st.sidebar.error(f"Invalid input: {e}")
    st.stop()

st.subheader("Inputs summary")
st.write(f"- Plot: {w} m × {h} m")
st.write(f"- Orientation: {orientation}")
st.write(f"- Bedrooms: {num_bedrooms}, Bathrooms: {num_bathrooms}, Kitchen: {kitchen}")

if st.button("Generate Layout (placeholder)"):
    st.info("Generating layout… (placeholder)")
    st.write("**Generated layout preview (placeholder)**")
    cols = st.columns(2)
    cols[0].write("2D Plan (placeholder)")
    cols[1].write("Vastu zones overlay (placeholder)")
    st.success("Layout generation step completed (placeholder). Next: generator & scoring.")

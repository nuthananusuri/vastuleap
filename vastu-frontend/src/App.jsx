cat > App.jsx <<'JS'
import React, { useState } from "react";
import { generateFloor } from "./api";

export default function App() {
  const [width, setWidth] = useState(8);
  const [height, setHeight] = useState(10);
  const [bedrooms, setBedrooms] = useState(2);
  const [bathrooms, setBathrooms] = useState(2);
  const [kitchen, setKitchen] = useState(true);
  const [pooja, setPooja] = useState(false);
  const [floorIndex, setFloorIndex] = useState(0);
  const [score, setScore] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [imageBase64, setImageBase64] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function onGenerate() {
    setError(null);
    setLoading(true);
    const payload = {
      floor_index: Number(floorIndex),
      width_m: Number(width),
      height_m: Number(height),
      bedrooms: Number(bedrooms),
      bathrooms: Number(bathrooms),
      kitchen: Boolean(kitchen),
      pooja: Boolean(pooja),
    };
    try {
      const res = await fetch(`http://127.0.0.1:8000/api/generate/floor/${floorIndex}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      setScore(data?.score);
      setRooms(data?.rooms || []);
      setImageBase64(data?.image_base64 || null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <aside className="sidebar">
        <h2>Vastu Inputs</h2>
        <label>Width (m): <input type="number" value={width} onChange={e => setWidth(e.target.value)} /></label>
        <label>Height (m): <input type="number" value={height} onChange={e => setHeight(e.target.value)} /></label>
        <label>Bedrooms: <input type="number" value={bedrooms} onChange={e => setBedrooms(e.target.value)} /></label>
        <label>Bathrooms: <input type="number" value={bathrooms} onChange={e => setBathrooms(e.target.value)} /></label>
        <label><input type="checkbox" checked={kitchen} onChange={e => setKitchen(e.target.checked)} /> Kitchen</label>
        <label><input type="checkbox" checked={pooja} onChange={e => setPooja(e.target.checked)} /> Pooja Room</label>
        <label>Floor Index: <input type="number" value={floorIndex} onChange={e => setFloorIndex(e.target.value)} /></label>

        <button onClick={onGenerate} disabled={loading}>{loading ? "Generating..." : "Generate Layout"}</button>
        {score && <p>Vastu Score: {score}</p>}
        {error && <p style={{ color: "red" }}>{error}</p>}
      </aside>

      <main className="preview">
        {imageBase64 ? (
          <img
            src={`data:image/png;base64,${imageBase64}`}
            alt="Generated Layout"
            style={{ maxWidth: "100%", border: "2px solid white" }}
          />
        ) : (
          <p>No layout generated yet.</p>
        )}
      </main>
    </div>
  );
}
JS
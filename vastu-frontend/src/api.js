cat > api.js <<'JS'
const API_BASE = "http://127.0.0.1:8000";

export async function generateFloor(floorIndex, payload) {
  const res = await fetch(`${API_BASE}/api/generate/floor/${floorIndex}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Server error: ${res.status}`);
  return await res.json();
}
JS
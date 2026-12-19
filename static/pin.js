"use strict";
document.getElementById("pinForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msg = document.getElementById("pinMsg");
  msg.textContent = "Kontrol ediliyor…";
  try {
    const res = await fetch("/api/pin", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-KK-Client": "1" },
      body: JSON.stringify({ pin: document.getElementById("pin").value }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) { location.href = "/"; return; }
    msg.textContent = data.detail || `Hata ${res.status}`;
  } catch {
    msg.textContent = "Sunucuya ulaşılamadı.";
  }
});

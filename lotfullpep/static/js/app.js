/* LotfullPep: безопасный клиентский JS без inline-скриптов (CSP nonce только на этом файле). */
(function () {
  const root = document.getElementById("forum-page");
  if (!root) return;
  const url = root.dataset.previewUrl;
  const btn = document.getElementById("btn-preview");
  if (!btn || !url) return;
  btn.addEventListener("click", function () {
    const sel = btn.getAttribute("data-preview-source");
    const ta = sel ? document.querySelector(sel) : null;
    if (!ta) return;
    const meta = document.querySelector('meta[name="csrf-token"]');
    const token = meta ? meta.getAttribute("content") : "";
    fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token },
      body: JSON.stringify({ body: ta.value }),
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (d) {
        const out = document.getElementById("preview-html");
        if (out) out.innerHTML = d.html || "";
      })
      .catch(function () {});
  });
})();

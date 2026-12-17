const BASE = import.meta.env.VITE_API_URL ?? "";

async function handle(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail ?? detail; } catch { /* body not json */ }
    throw new Error(`${res.status}: ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
  }
  return res.json();
}

export const api = {
  get: (path, params) => {
    const qs = params
      ? "?" + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null)).toString()
      : "";
    return fetch(`${BASE}/api${path}${qs}`).then(handle);
  },
  upload: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return fetch(`${BASE}/api/upload`, { method: "POST", body: fd }).then(handle);
  },
};

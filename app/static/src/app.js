"use strict";
/* Sauti Studio dashboard — vanilla JS, hash routing, JSON API. Source of truth: app/static/src/app.js (run ../build.sh). */

// ───────────────────────── utilities ─────────────────────────
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const LS = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } },
};
const esc = s => (s ?? "").toString().replace(/[&<>"'`]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", "`": "&#96;" }[c]));
const safeUrl = u => { u = String(u || "").trim(); return /^https?:\/\//i.test(u) || (u.startsWith("/") && !u.startsWith("//")) ? u : "#"; };
const num = n => (n == null ? "–" : Number(n).toLocaleString());
const ago = t => { if (!t) return ""; const s = Date.now() / 1000 - t; if (s < 0) return "in " + until(t); return s < 60 ? "just now" : s < 3600 ? Math.floor(s / 60) + "m ago" : s < 86400 ? Math.floor(s / 3600) + "h ago" : Math.floor(s / 86400) + "d ago"; };
const until = t => { const s = t - Date.now() / 1000; if (s <= 60) return "a moment"; if (s < 3600) return Math.round(s / 60) + " min"; if (s < 86400) return Math.round(s / 3600) + " h"; return Math.round(s / 86400) + " days"; };
const when = t => t ? new Date(t * 1000).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
const hhmm = t => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const initials = s => (s || "?").replace(/^@/, "").split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();

async function api(u, o = {}) {
  const opt = { method: o.method || "GET", headers: {} };
  if (o.form) opt.body = o.form;
  else if (o.body !== undefined) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(o.body); }
  const r = await fetch(u, opt);
  if (!r.ok) {
    let t = await r.text();
    try { const j = JSON.parse(t); t = j.detail || t; } catch (e) { /* not JSON */ }
    const err = new Error(typeof t === "string" ? t : JSON.stringify(t)); err.status = r.status; throw err;
  }
  return (r.headers.get("content-type") || "").includes("json") ? r.json() : r.text();
}
const post = (u, body) => api(u, { method: "POST", body: body || {} });
const del = u => api(u, { method: "DELETE" });
const opt = p => p.catch(e => (e && e.status === 404 ? null : Promise.reject(e))); // optional endpoints → null when missing

// ───────────────────────── icons (Lucide, MIT) ─────────────────────────
const I = {
  home: '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  sparkles: '<path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/><path d="M20 3v4"/><path d="M22 5h-4"/><path d="M4 17v2"/><path d="M5 18H3"/>',
  grid: '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>',
  calendar: '<path d="M8 2v4"/><path d="M16 2v4"/><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/>',
  cap: '<path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z"/><path d="M22 10v6"/><path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5"/>',
  msg: '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
  wallet: '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
  palette: '<circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/><circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/><circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/><circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>',
  settings: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
  activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
  plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  chevD: '<path d="m6 9 6 6 6-6"/>',
  chevL: '<path d="m15 18-6-6 6-6"/>',
  chevR: '<path d="m9 18 6-6-6-6"/>',
  chevUD: '<path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/>',
  play: '<polygon points="6 3 20 12 6 21 6 3"/>',
  pause: '<rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  trash: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
  pencil: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/><path d="m15 5 4 4"/>',
  wand: '<path d="m21.64 3.64-1.28-1.28a1.21 1.21 0 0 0-1.72 0L2.36 18.64a1.21 1.21 0 0 0 0 1.72l1.28 1.28a1.2 1.2 0 0 0 1.72 0L21.64 5.36a1.2 1.2 0 0 0 0-1.72"/><path d="m14 7 3 3"/><path d="M5 6v4"/><path d="M19 14v4"/><path d="M10 2v2"/><path d="M7 8H3"/><path d="M21 16h-4"/><path d="M11 3H9"/>',
  send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  copy: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  ext: '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  trend: '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
  click: '<path d="M14 4.1 12 6"/><path d="m5.1 8-2.9-.8"/><path d="m6 12-1.9 2"/><path d="M7.2 2.2 8 5.1"/><path d="M9.037 9.69a.498.498 0 0 1 .653-.653l11 4.5a.5.5 0 0 1-.074.949l-4.349 1.041a1 1 0 0 0-.74.739l-1.04 4.35a.5.5 0 0 1-.95.074z"/>',
  userPlus: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><line x1="19" x2="19" y1="8" y2="14"/><line x1="22" x2="16" y1="11" y2="11"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  monitor: '<rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" x2="16" y1="21" y2="21"/><line x1="12" x2="12" y1="17" y2="21"/>',
  ig: '<rect width="20" height="20" x="2" y="2" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" x2="17.51" y1="6.5" y2="6.5"/>',
  music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
  flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
  inbox: '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
  image: '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
  loader: '<path d="M21 12a9 9 0 1 1-6.219-8.56"/>',
  book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
  checkCircle: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  rocket: '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  eye: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
  shield: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
  key: '<path d="m15.5 7.5 2.3 2.3a1 1 0 0 0 1.4 0l2.1-2.1a1 1 0 0 0 0-1.4L19 4"/><path d="m21 2-9.6 9.6"/><circle cx="7.5" cy="15.5" r="5.5"/>',
  login: '<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" x2="3" y1="12" y2="12"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/>',
  zap: '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
  film: '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M7 3v18"/><path d="M3 7.5h4"/><path d="M3 12h18"/><path d="M3 16.5h4"/><path d="M17 3v18"/><path d="M17 7.5h4"/><path d="M17 16.5h4"/>',
  user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  reset: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  skip: '<polygon points="5 4 15 12 5 21 5 4"/><line x1="19" x2="19" y1="5" y2="19"/>',
  file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
  target: '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
  type: '<polyline points="4 7 4 4 20 4 20 7"/><line x1="9" x2="15" y1="20" y2="20"/><line x1="12" x2="12" y1="4" y2="20"/>',
  ban: '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
  quote: '<path d="M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/><path d="M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z"/>',
  layers: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
  megaphone: '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
  whatsapp: '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/><path d="M9 10a.5.5 0 0 0 1 0V9a.5.5 0 0 0-1 0v1a5 5 0 0 0 5 5h1a.5.5 0 0 0 0-1h-1a.5.5 0 0 0 0 1"/>',
};
const ic = (n, c = "h-4 w-4") => `<svg class="${c} shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${I[n] || ""}</svg>`;
const spin = (c = "h-4 w-4") => `<svg class="${c} shrink-0 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true">${I.loader}</svg>`;

// ───────────────────────── state ─────────────────────────
const NAV = [
  ["home", "home", "Home"], ["create", "sparkles", "Create"], ["posts", "grid", "Posts"], ["calendar", "calendar", "Calendar"],
  ["learn", "cap", "Learn"], ["growth", "msg", "Comment → DM"], ["money", "wallet", "Money & Leads"],
  ["brand", "palette", "Brand & Accounts"], ["settings", "settings", "Settings"], ["activity", "activity", "Activity"],
];
const WORKING = ["researching", "writing", "designing", "animating", "publishing", "reviewing", "rendering"];
let tab = (location.hash.slice(1) || "home"), BR = 1, brands = [], O = null, paused = false, postFilter = "review", LANGS = null, PALS = null;
BR = +LS.get("brand") || 1;
const GAL = {};               // gallery registry for the lightbox: key → [urls]
let POSTS = [];               // last loaded content list
let jobTimer = null, learnTab = "upload", pendingFiles = [], activityFilter = "all";

// ───────────────────────── theme ─────────────────────────
const mq = window.matchMedia ? matchMedia("(prefers-color-scheme: dark)") : null;
function themePref() { const t = LS.get("theme"); return t === "light" || t === "dark" ? t : "system"; }
function applyTheme() {
  const t = themePref(), dark = t === "dark" || (t === "system" && mq && mq.matches);
  document.documentElement.classList.toggle("dark", !!dark);
  const seg = $("#themeSeg");
  if (seg) seg.innerHTML = [["light", "sun", "Light"], ["system", "monitor", "System"], ["dark", "moon", "Dark"]].map(([k, i, l]) =>
    `<button onclick="setTheme('${k}')" title="${l} theme" aria-label="${l} theme" class="flex h-7 flex-1 items-center justify-center gap-1.5 rounded-lg text-[12px] font-medium transition ${t === k ? "bg-white/[.12] text-white shadow-sm" : "text-white/50 hover:text-white"}">${ic(i, "h-3.5 w-3.5")}<span class="hidden xl:inline">${l}</span></button>`).join("");
}
function setTheme(t) { LS.set("theme", t); applyTheme(); }
if (mq && mq.addEventListener) mq.addEventListener("change", () => { if (themePref() === "system") applyTheme(); });

// ───────────────────────── toasts ─────────────────────────
function toast(msg, type = "info") {
  const tone = { success: ["checkCircle", "text-emerald-500"], error: ["alert", "text-red-500"], info: ["info", "text-blue-500"] }[type] || ["info", "text-blue-500"];
  const el = document.createElement("div");
  el.className = "t-in pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border border-slate-200/80 bg-white px-4 py-3 text-sm text-slate-800 shadow-lg shadow-slate-900/10 dark:border-white/10 dark:bg-ink-800 dark:text-slate-100 dark:shadow-black/40";
  el.setAttribute("role", type === "error" ? "alert" : "status");
  el.innerHTML = `<span class="mt-0.5 ${tone[1]}">${ic(tone[0])}</span><div class="min-w-0 flex-1 break-words leading-snug">${esc(msg)}</div><button class="-mr-1 text-slate-400 hover:text-slate-600 dark:hover:text-white" aria-label="Dismiss">${ic("x", "h-3.5 w-3.5")}</button>`;
  const kill = () => { el.classList.add("t-out"); setTimeout(() => el.remove(), 200); };
  el.querySelector("button").onclick = kill;
  $("#toasts").appendChild(el);
  setTimeout(kill, type === "error" ? 6500 : 4200);
}

// run an action with a button spinner + error toast
async function run(btn, fn, okMsg) {
  let html;
  if (btn && btn.tagName) { html = btn.innerHTML; btn.disabled = true; btn.innerHTML = spin() + `<span>${esc(btn.dataset.busy || btn.textContent.trim())}</span>`; }
  try { const r = await fn(); if (okMsg) toast(okMsg, "success"); return r; }
  catch (e) { toast(e.message || "Something went wrong", "error"); return undefined; }
  finally { if (btn && btn.tagName && btn.isConnected) { btn.disabled = false; btn.innerHTML = html; } }
}

// ───────────────────────── modal / confirm / lightbox ─────────────────────────
let modalOnClose = null;
function modal({ title, sub = "", body = "", foot = "", size = "md", icon = "", onClose = null }) {
  const w = { sm: "sm:max-w-md", md: "sm:max-w-lg", lg: "sm:max-w-2xl", xl: "sm:max-w-3xl" }[size] || "sm:max-w-lg";
  modalOnClose = onClose;
  $("#modalRoot").innerHTML = `<div class="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-6" role="dialog" aria-modal="true" aria-labelledby="mTitleH">
    <div class="m-backdrop absolute inset-0 bg-slate-950/55 backdrop-blur-[3px]" onclick="closeModal()"></div>
    <div class="m-panel relative flex max-h-[94vh] w-full flex-col overflow-hidden rounded-t-2xl bg-white shadow-2xl ring-1 ring-slate-900/5 dark:bg-ink-900 dark:ring-white/10 sm:max-h-[90vh] sm:rounded-2xl ${w}">
      <div class="flex items-start gap-3 border-b border-slate-100 px-5 py-4 dark:border-white/[.06] sm:px-6">
        ${icon ? `<div class="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-sun/15 text-amber-700 dark:text-sun">${ic(icon)}</div>` : ""}
        <div class="min-w-0 flex-1"><h2 id="mTitleH" class="text-base font-semibold tracking-tight text-slate-900 dark:text-white">${title}</h2>${sub ? `<p class="mt-0.5 text-sm text-slate-500 dark:text-slate-400">${sub}</p>` : ""}</div>
        <button class="btn btn-ghost btn-icon -mr-2 -mt-1" onclick="closeModal()" aria-label="Close">${ic("x")}</button>
      </div>
      <div class="flex-1 overflow-y-auto px-5 py-5 sm:px-6" id="mBody">${body}</div>
      ${foot ? `<div class="flex flex-col-reverse gap-2 border-t border-slate-100 bg-slate-50/70 px-5 py-3.5 dark:border-white/[.06] dark:bg-white/[.02] sm:flex-row sm:items-center sm:justify-end sm:px-6">${foot}</div>` : ""}
    </div></div>`;
  document.body.classList.add("overflow-hidden");
  setTimeout(() => { const f = $("#mBody [autofocus]") || $("#mBody input:not([type=hidden]):not([type=color]), #mBody textarea"); if (f && window.innerWidth > 640) f.focus({ preventScroll: true }); }, 30);
}
function closeModal() {
  if (!$("#modalRoot").innerHTML) return;
  $("#modalRoot").innerHTML = ""; document.body.classList.remove("overflow-hidden");
  const f = modalOnClose; modalOnClose = null; if (f) f();
}
const modalOpen = () => !!$("#modalRoot").innerHTML;
let confirmResolve = null;
function confirmDlg(title, text, ok = "Confirm", danger = true) {
  return new Promise(res => {
    confirmResolve = res;
    modal({ title, size: "sm", body: `<p class="text-sm leading-relaxed text-slate-600 dark:text-slate-300">${text}</p>`,
      foot: `<button class="btn btn-secondary" onclick="confirmDone(false)">Cancel</button><button class="btn ${danger ? "btn-danger-solid" : "btn-primary"}" onclick="confirmDone(true)" autofocus>${esc(ok)}</button>`,
      onClose: () => { if (confirmResolve) { confirmResolve(false); confirmResolve = null; } } });
  });
}
function confirmDone(v) { const r = confirmResolve; confirmResolve = null; closeModal(); if (r) r(v); }

let LB = { list: [], i: 0 };
function lb(key, i) { LB = { list: GAL[key] || [], i: i || 0 }; drawLB(); }
function closeLB() { LB = { list: [], i: 0 }; $("#lb").innerHTML = ""; }
const lbOpen = () => !!$("#lb").innerHTML;
function lbStep(d) { if (!LB.list.length) return; LB.i = (LB.i + d + LB.list.length) % LB.list.length; drawLB(); }
function drawLB() {
  const n = LB.list.length; if (!n) return closeLB();
  const arrow = (d, icn, side) => n > 1 ? `<button onclick="lbStep(${d})" aria-label="${d < 0 ? "Previous" : "Next"}" class="absolute ${side} top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full bg-white/10 text-white ring-1 ring-white/15 backdrop-blur transition hover:bg-white/20">${ic(icn, "h-5 w-5")}</button>` : "";
  $("#lb").innerHTML = `<div class="m-backdrop fixed inset-0 z-[55] flex items-center justify-center bg-black/90" onclick="if(event.target===this)closeLB()">
    <img src="${esc(LB.list[LB.i])}" alt="" class="max-h-[86vh] max-w-[88vw] select-none rounded-xl shadow-2xl">
    <div class="absolute left-4 top-4 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-white ring-1 ring-white/15 tabular">${LB.i + 1} / ${n}</div>
    <button onclick="closeLB()" aria-label="Close" class="absolute right-4 top-4 grid h-10 w-10 place-items-center rounded-full bg-white/10 text-white ring-1 ring-white/15 hover:bg-white/20">${ic("x", "h-5 w-5")}</button>
    ${arrow(-1, "chevL", "left-3 sm:left-6")}${arrow(1, "chevR", "right-3 sm:right-6")}</div>`;
}

// ───────────────────────── chrome (sidebar etc.) ─────────────────────────
const B = () => brands.find(b => b.id == BR) || brands[0] || {};
function brandAvatar(b, c = "h-8 w-8 text-[11px]") {
  if (b.logo_url) return `<img src="${esc(b.logo_url)}" alt="" class="${c} shrink-0 rounded-lg object-cover ring-1 ring-white/15">`;
  return `<span class="${c} grid shrink-0 place-items-center rounded-lg font-bold text-white ring-1 ring-white/15" style="background:${esc(/^#[0-9a-f]{3,8}$/i.test(b.primary_color || "") ? b.primary_color : "#0a3d91")}">${esc(initials(b.name))}</span>`;
}
function openDrawer() { $("#side").classList.remove("-translate-x-full"); $("#scrim").classList.remove("hidden"); }
function closeDrawer() { if (window.innerWidth < 1024) $("#side").classList.add("-translate-x-full"); $("#scrim").classList.add("hidden"); }
const drawerOpen = () => !$("#scrim").classList.contains("hidden");
function toggleBrandMenu(e) { e && e.stopPropagation(); $("#brandMenu").classList.toggle("hidden"); }
document.addEventListener("click", e => { const m = $("#brandMenu"); if (m && !m.classList.contains("hidden") && !e.target.closest("#brandWrap")) m.classList.add("hidden"); });

function drawChrome() {
  const b = B(), review = O ? O.review : 0;
  $("#nav").innerHTML = `<div class="eyebrow px-3 pb-2 pt-1 !text-white/35">Workspace</div>` + NAV.map(([k, i, l]) =>
    `<a href="#${k}" onclick="event.preventDefault();go('${k}')" class="nav-item ${k === tab ? "on" : ""}" ${k === tab ? 'aria-current="page"' : ""}>
      <span class="${k === tab ? "text-sun" : "text-white/45"}">${ic(i, "h-[18px] w-[18px]")}</span><span class="flex-1 truncate">${l}</span>
      ${k === "posts" && review ? `<span class="rounded-full bg-sun px-1.5 py-px text-[11px] font-bold text-navy tabular">${review}</span>` : ""}
      ${k === "learn" ? `<span class="rounded-md bg-white/10 px-1.5 py-px text-[10px] font-semibold uppercase tracking-wide text-white/70">New</span>` : ""}</a>`).join("");
  $("#brandWrap").innerHTML = `<button onclick="toggleBrandMenu(event)" class="flex w-full items-center gap-3 rounded-xl bg-white/[.06] p-2 pr-3 text-left ring-1 ring-white/[.08] transition hover:bg-white/[.1]" aria-haspopup="true">
      ${brandAvatar(b)}<div class="min-w-0 flex-1"><div class="truncate text-[13.5px] font-semibold">${esc(b.name || "…")}</div><div class="truncate text-[11.5px] text-white/50">${esc(b.handle || "")}</div></div>${ic("chevUD", "h-4 w-4 text-white/40")}</button>
    <div id="brandMenu" class="absolute inset-x-3 top-full z-50 -mt-1 hidden overflow-hidden rounded-xl bg-white p-1.5 text-slate-800 shadow-2xl ring-1 ring-slate-900/10 dark:bg-ink-800 dark:text-slate-100 dark:ring-white/10">
      <div class="eyebrow px-2.5 py-1.5">Brands</div>
      ${brands.map(x => `<button onclick="setBrand(${x.id})" class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-white/[.06]">${brandAvatar(x, "h-7 w-7 text-[10px]")}<div class="min-w-0 flex-1"><div class="truncate font-medium">${esc(x.name)}</div><div class="truncate text-xs text-slate-500 dark:text-slate-400">${esc(x.handle)}</div></div>${x.id == BR ? `<span class="text-brand-500 dark:text-sun">${ic("check")}</span>` : ""}</button>`).join("")}
      <div class="my-1 h-px bg-slate-100 dark:bg-white/[.06]"></div>
      <button onclick="newBrand()" class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-white/[.06]"><span class="grid h-7 w-7 place-items-center rounded-lg border border-dashed border-slate-300 text-slate-500 dark:border-white/20">${ic("plus", "h-3.5 w-3.5")}</span>Add brand</button>
    </div>`;
  const on = !paused;
  $("#autopilot").innerHTML = `<button onclick="togglePause(this)" role="switch" aria-checked="${on}" class="group flex w-full items-center gap-3 rounded-xl p-3 text-left ring-1 transition ${on ? "bg-white/[.06] ring-white/10 hover:bg-white/[.09]" : "bg-red-500/15 ring-red-400/30 hover:bg-red-500/20"}">
      <span class="relative flex h-2.5 w-2.5">${on ? '<span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60"></span>' : ""}<span class="relative inline-flex h-2.5 w-2.5 rounded-full ${on ? "bg-emerald-400" : "bg-red-400"}"></span></span>
      <span class="min-w-0 flex-1"><span class="block text-[13.5px] font-semibold text-white">Autopilot ${on ? "ON" : "paused"}</span><span class="block truncate text-[11.5px] text-white/50">${on ? "Finding, creating &amp; posting" : "Nothing will be posted"}</span></span>
      <span class="relative inline-flex h-6 w-11 shrink-0 rounded-full transition ${on ? "bg-sun" : "bg-white/20"}"><span class="absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${on ? "translate-x-5" : "translate-x-0"}"></span></span></button>`;
  $("#mPilot").innerHTML = `<button onclick="togglePause(this)" class="flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold ring-1 ${on ? "bg-emerald-50 text-emerald-700 ring-emerald-200 dark:bg-emerald-400/10 dark:text-emerald-300 dark:ring-emerald-400/20" : "bg-red-50 text-red-700 ring-red-200 dark:bg-red-400/10 dark:text-red-300 dark:ring-red-400/20"}"><span class="h-1.5 w-1.5 rounded-full ${on ? "bg-emerald-500" : "bg-red-500"}"></span>${on ? "Autopilot on" : "Paused"}</button>`;
  const cur = NAV.find(n => n[0] === tab); $("#mTitle").textContent = cur ? cur[2] : "Sauti Studio";
  document.title = (cur ? cur[2] + " · " : "") + "Sauti Studio";
}

// ───────────────────────── routing / render ─────────────────────────
let renderSeq = 0;
function go(t) { if (!VIEWS[t]) t = "home"; const changed = t !== tab; tab = t; if (location.hash.slice(1) !== t) history.replaceState(null, "", "#" + t); closeDrawer(); stopJobs(); render({ skeleton: changed }); if (changed) window.scrollTo(0, 0); }
function setBrand(id) { BR = +id; LS.set("brand", BR); $("#brandMenu") && $("#brandMenu").classList.add("hidden"); closeDrawer(); stopJobs(); render({ skeleton: true }); }
async function loadBrands() {
  brands = await api("/api/brands");
  if (!brands.find(b => b.id == BR) && brands.length) { BR = brands[0].id; LS.set("brand", BR); }
}
async function render(opts = {}) {
  const seq = ++renderSeq, v = $("#view");
  if (opts.skeleton) v.innerHTML = skeleton(tab);
  try {
    await loadBrands();
    O = await api(`/api/overview?brand=${BR}`); paused = O.paused; drawChrome();
    const html = await VIEWS[tab](O);
    if (seq !== renderSeq) return;
    v.innerHTML = `<div class="${opts.skeleton ? "view-in" : ""}">${html}</div>`;
    if (AFTER[tab]) AFTER[tab](O);
  } catch (e) {
    if (seq !== renderSeq) return;
    v.innerHTML = `<div class="card card-pad">${empty("alert", "Couldn't load this page", esc(e.message || "The studio engine didn't answer. Is it running?"), `<button class="btn btn-secondary" onclick="render({skeleton:true})">${ic("refresh")}Try again</button>`)}</div>`;
  }
}
async function togglePause(btn) {
  const r = await run(btn, () => post("/api/pause", { paused: !paused }));
  if (!r) return; paused = r.paused; if (O) O.paused = paused; drawChrome();
  toast(paused ? "Autopilot paused. Nothing will be posted." : "Autopilot is running again.", paused ? "info" : "success");
}

// ───────────────────────── shared building blocks ─────────────────────────
const head = (title, sub, actions = "") => `<div class="mb-6 flex flex-col gap-4 sm:mb-8 sm:flex-row sm:items-end sm:justify-between">
  <div class="min-w-0"><h1 class="text-[22px] font-semibold tracking-tight text-slate-900 dark:text-white sm:text-[26px]">${title}</h1>${sub ? `<p class="mt-1.5 max-w-2xl text-sm leading-relaxed text-slate-500 dark:text-slate-400">${sub}</p>` : ""}</div>
  ${actions ? `<div class="flex shrink-0 flex-wrap items-center gap-2">${actions}</div>` : ""}</div>`;
const empty = (icon, title, text, cta = "") => `<div class="flex flex-col items-center justify-center px-6 py-12 text-center">
  <div class="mb-4 grid h-12 w-12 place-items-center rounded-2xl bg-slate-50 text-slate-400 ring-1 ring-slate-200 dark:bg-white/[.04] dark:text-slate-500 dark:ring-white/10">${ic(icon, "h-5 w-5")}</div>
  <div class="text-[15px] font-semibold text-slate-900 dark:text-white">${title}</div><p class="mt-1 max-w-sm text-sm leading-relaxed text-slate-500 dark:text-slate-400">${text}</p>${cta ? `<div class="mt-5 flex flex-wrap justify-center gap-2">${cta}</div>` : ""}</div>`;
const cardHead = (icon, title, sub = "", right = "") => `<div class="mb-5 flex items-start gap-3">
  ${icon ? `<div class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-600 dark:bg-white/[.06] dark:text-slate-300">${ic(icon)}</div>` : ""}
  <div class="min-w-0 flex-1"><h3 class="card-title">${title}</h3>${sub ? `<p class="card-sub">${sub}</p>` : ""}</div>${right}</div>`;
const field = (label, inner, hint = "") => `<div><label class="label">${label}</label>${inner}${hint ? `<p class="hint">${hint}</p>` : ""}</div>`;
const STATUS = {
  review: ["pill-amber", "Needs review"], scheduled: ["pill-blue", "Scheduled"], posted: ["pill-green", "Posted"],
  held: ["pill-orange", "Held"], failed: ["pill-red", "Failed"], new: ["pill-sun", "New"], skipped: ["pill-gray", "Skipped"], produced: ["pill-green", "Created"], used: ["pill-green", "Created"], rejected: ["pill-red", "Rejected by Greenlight"],
};
function statusPill(s) {
  if (WORKING.includes(s)) return `<span class="pill pill-violet">${spin("h-3 w-3")}${esc(s.charAt(0).toUpperCase() + s.slice(1))}</span>`;
  const [c, l] = STATUS[s] || ["pill-gray", s]; return `<span class="pill ${c}">${esc(l)}</span>`;
}
function skeleton(t) {
  const bar = (w, h = "h-4") => `<div class="skel ${h} ${w}"></div>`;
  const cards = (n, h) => [...Array(n)].map(() => `<div class="card card-pad space-y-3">${bar("w-1/3", "h-3")}${bar("w-2/3", "h-6")}${h ? `<div class="skel ${h} w-full"></div>` : bar("w-1/2", "h-3")}</div>`).join("");
  const top = `<div class="mb-8 space-y-3">${bar("w-48", "h-7")}${bar("w-80 max-w-full", "h-4")}</div>`;
  if (t === "home") return top + `<div class="grid grid-cols-2 gap-4 lg:grid-cols-4">${cards(8)}</div><div class="mt-5 grid gap-5 lg:grid-cols-3"><div class="lg:col-span-2">${cards(1, "h-24")}</div>${cards(1, "h-24")}</div>`;
  if (t === "posts" || t === "learn") return top + `<div class="mb-5">${bar("w-96 max-w-full", "h-9")}</div><div class="grid gap-5 lg:grid-cols-2 2xl:grid-cols-3">${cards(4, "h-52")}</div>`;
  if (t === "calendar") return top + `<div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">${cards(7, "h-28")}</div>`;
  return top + `<div class="grid gap-5 lg:grid-cols-2">${cards(2, "h-40")}</div><div class="mt-5">${cards(1, "h-48")}</div>`;
}
function ring(score, size = 44) {
  const s = Math.max(0, Math.min(100, +score || 0)), r = 16, c = 2 * Math.PI * r;
  const col = s >= 80 ? "text-emerald-500" : s >= 60 ? "text-amber-500" : "text-red-500";
  return `<div class="relative shrink-0" style="width:${size}px;height:${size}px"><svg viewBox="0 0 40 40" class="h-full w-full -rotate-90"><circle cx="20" cy="20" r="${r}" fill="none" stroke="currentColor" stroke-width="4" class="text-slate-100 dark:text-white/10"/><circle cx="20" cy="20" r="${r}" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" class="${col}" stroke-dasharray="${(c * s / 100).toFixed(1)} ${c.toFixed(1)}"/></svg><span class="absolute inset-0 grid place-items-center text-[12px] font-bold tabular text-slate-800 dark:text-white">${Math.round(s)}</span></div>`;
}
function areaChart(hist, id) {
  const pts = (hist || []).filter(x => x && x[1] != null); if (pts.length < 2) return "";
  const W = 600, H = 180, xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), pad = (y1 - y0) * .2 || 1;
  const X = t => x1 === x0 ? 0 : (t - x0) / (x1 - x0) * W, Y = v => H - 4 - (v - (y0 - pad)) / ((y1 + pad) - (y0 - pad)) * (H - 8);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" class="h-full w-full overflow-visible text-brand-500 dark:text-brand-400"><defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="currentColor" stop-opacity=".22"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
    ${[.25, .5, .75].map(f => `<line x1="0" x2="${W}" y1="${H * f}" y2="${H * f}" stroke="currentColor" class="text-slate-200 dark:text-white/[.06]" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"/>`).join("")}
    <path d="${d}L${W},${H}L0,${H}Z" fill="url(#${id})"/><path d="${d}" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>`;
}
function bars(hist) {
  const pts = (hist || []).filter(x => x && x[1] != null).slice(-24); if (pts.length < 2) return "";
  const ys = pts.map(p => p[1]), mx = Math.max(...ys), mn = Math.min(...ys);
  return `<div class="flex h-12 items-end gap-[3px]">${pts.map((p, i) => `<div title="${num(p[1])}" class="flex-1 rounded-sm ${i === pts.length - 1 ? "bg-sun" : "bg-brand-500/25 dark:bg-brand-400/30"}" style="height:${(15 + 85 * (p[1] - mn) / Math.max(1, mx - mn)).toFixed(0)}%"></div>`).join("")}</div>`;
}

// ───────────────────────── views ─────────────────────────
const acc = (o, p) => (o.accounts && o.accounts[p]) || { connected: false };
const VIEWS = {};
const AFTER = {};

// HOME
async function loadLangs() { if (!LANGS) LANGS = await opt(api("/api/languages")).catch(() => null); return LANGS; }
const langName = c => ((LANGS || []).find(l => l.code === c) || {}).name || c;
function langSelect(cls) {
  if (!LANGS || !LANGS.length) return "";
  const cur = B().language || "sw";
  return `<select id="clang" class="input h-11 w-full ${cls}" title="Language of the post" aria-label="Post language">${LANGS.map(l => `<option value="${esc(l.code)}" ${l.code === cur ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select>`;
}
VIEWS.home = async o => {
  await loadLangs();
  const b = B(), anyConn = acc(o, "instagram").connected || acc(o, "tiktok").connected;
  const pb = anyConn ? null : await opt(api(`/api/playbook?brand=${BR}`)).catch(() => null);
  const hr = new Date().getHours(), greet = hr < 12 ? "Habari za asubuhi" : hr < 17 ? "Habari za mchana" : "Habari za jioni";
  const kpi = (icon, label, value, foot = "", tone = "") => `<div class="card card-pad group transition hover:shadow-lift">
    <div class="flex items-center justify-between gap-2"><span class="truncate text-[13px] font-medium text-slate-500 dark:text-slate-400">${label}</span><span class="grid h-8 w-8 shrink-0 place-items-center rounded-lg ${tone || "bg-slate-100 text-slate-500 dark:bg-white/[.06] dark:text-slate-400"}">${ic(icon)}</span></div>
    <div class="mt-3 text-[26px] font-semibold leading-none tracking-tight tabular text-slate-900 dark:text-white sm:text-[30px]">${value}</div>${foot ? `<div class="mt-2 text-xs text-slate-500 dark:text-slate-400">${foot}</div>` : ""}</div>`;
  const d7 = o.followers_7d;
  const delta = d7 == null ? `<span class="text-slate-400">No history yet</span>` : `<span class="inline-flex items-center gap-1 font-semibold ${d7 >= 0 ? "text-emerald-600 dark:text-emerald-400" : "text-red-600 dark:text-red-400"}">${ic("trend", "h-3.5 w-3.5")}${d7 >= 0 ? "+" : ""}${num(d7)}</span> last 7 days`;
  const followers = `<div class="card card-pad col-span-2 flex flex-col justify-between gap-4 transition hover:shadow-lift sm:flex-row sm:items-end">
    <div><div class="flex items-center gap-2 text-[13px] font-medium text-slate-500 dark:text-slate-400">${ic("users")}Followers</div>
      <div class="mt-3 text-[30px] font-semibold leading-none tracking-tight tabular text-slate-900 dark:text-white sm:text-[34px]">${num(o.followers)}</div><div class="mt-2 text-xs text-slate-500 dark:text-slate-400">${delta}</div></div>
    <div class="w-full sm:w-48">${bars(o.followers_hist) || `<div class="flex h-12 items-end gap-[3px] opacity-60">${[30, 45, 38, 52, 48, 60, 58, 70, 66, 80].map(h => `<div class="flex-1 rounded-sm bg-slate-100 dark:bg-white/[.05]" style="height:${h}%"></div>`).join("")}</div>`}</div></div>`;

  // onboarding
  let onboarding = "";
  if (!anyConn) {
    const steps = [
      { done: anyConn, t: "Connect Instagram or TikTok", d: "Log in once — the studio remembers it and posts for you.", btn: `<button class="btn btn-primary btn-sm" onclick="go('brand')">Connect accounts</button>` },
      { done: !!(pb && !pb.is_default), t: "Teach the AI your style", d: "Add screenshots or creators you love so every post follows a proven playbook.", btn: `<button class="btn btn-secondary btn-sm" onclick="go('learn')">Open Learn</button>` },
      { done: (o.posted + o.scheduled + o.review) > 0, t: "Make your first post", d: "Type any topic — research, Swahili writing, design, voice and video are automatic.", btn: `<button class="btn btn-secondary btn-sm" onclick="document.getElementById('ct').focus()">Write a topic</button>` },
    ];
    const done = steps.filter(s => s.done).length;
    onboarding = `<div class="card mb-5 overflow-hidden">
      <div class="relative overflow-hidden bg-gradient-to-br from-navy via-navy-800 to-brand px-5 py-5 text-white sm:px-6">
        <div class="pointer-events-none absolute -right-10 -top-16 h-48 w-48 rounded-full bg-sun/20 blur-3xl"></div>
        <div class="relative flex flex-wrap items-center justify-between gap-3"><div><div class="text-[11px] font-semibold uppercase tracking-[.1em] text-sun">Getting started</div><h3 class="mt-1 text-lg font-semibold tracking-tight">Set up ${esc(b.name)} in 3 steps</h3></div>
        <div class="flex items-center gap-3"><div class="h-2 w-32 overflow-hidden rounded-full bg-white/15"><div class="h-full rounded-full bg-sun transition-all" style="width:${done / 3 * 100}%"></div></div><span class="text-sm font-semibold tabular text-white/80">${done}/3</span></div></div></div>
      <ol class="divide-y divide-slate-100 dark:divide-white/[.06]">${steps.map((s, i) => `<li class="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:px-6">
        <div class="flex flex-1 items-start gap-3.5"><span class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-bold ${s.done ? "bg-emerald-500 text-white" : "bg-slate-100 text-slate-500 ring-1 ring-slate-200 dark:bg-white/[.06] dark:text-slate-300 dark:ring-white/10"}">${s.done ? ic("check", "h-3.5 w-3.5") : i + 1}</span>
        <div><div class="text-sm font-semibold ${s.done ? "text-slate-400 line-through dark:text-slate-500" : "text-slate-900 dark:text-white"}">${s.t}</div><div class="mt-0.5 text-[13px] text-slate-500 dark:text-slate-400">${s.d}</div></div></div>
        ${s.done ? "" : `<div class="pl-10 sm:pl-0">${s.btn}</div>`}</li>`).join("")}</ol></div>`;
  }

  const np = o.next_post;
  const next = np ? `<div class="flex flex-1 flex-col"><div class="flex items-center gap-2"><span class="pill pill-blue">${ic("clock", "h-3 w-3")}in ${until(np.at)}</span></div>
      <div class="mt-3 text-[15px] font-semibold leading-snug text-slate-900 dark:text-white">${esc(np.title)}</div><div class="mt-1 text-sm text-slate-500 dark:text-slate-400">${esc(when(np.at))}</div>
      <div class="mt-auto flex flex-wrap gap-2 pt-5"><button class="btn btn-secondary btn-sm" onclick="go('calendar')">${ic("calendar", "h-3.5 w-3.5")}Calendar</button><button class="btn btn-ghost btn-sm" onclick="postFilter='scheduled';go('posts')">View post ${ic("chevR", "h-3.5 w-3.5")}</button></div></div>`
    : `<div class="py-2 text-sm text-slate-500 dark:text-slate-400">Nothing scheduled yet. <b class="text-slate-700 dark:text-slate-200">${o.topics_new}</b> fresh trends are waiting.</div><button class="btn btn-secondary btn-sm mt-3" onclick="go('create')">${ic("flame", "h-3.5 w-3.5")}See trends</button>`;

  const accRow = (icon, tone, name, a, sub) => `<div class="flex items-center gap-3 py-3">
    <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl text-white ${tone}">${ic(icon)}</span>
    <div class="min-w-0 flex-1"><div class="text-sm font-medium text-slate-900 dark:text-white">${name}</div><div class="truncate text-xs text-slate-500 dark:text-slate-400">${sub}</div></div>
    ${a ? `<span class="pill pill-green"><span class="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>Active</span>` : `<span class="pill pill-gray">Off</span>`}</div>`;
  const ig = acc(o, "instagram"), tt = acc(o, "tiktok");

  const chart = areaChart(o.followers_hist, "fg");
  const hist = (o.followers_hist || []).filter(x => x[1] != null);
  return head(`${greet} 👋`, `${esc(b.name)} · autopilot ${paused ? `<b class="font-semibold text-red-600 dark:text-red-400">is paused</b> — nothing will be posted` : "is finding trends, creating and posting for you"}.`,
    `<button class="btn btn-secondary" onclick="go('posts')">${ic("grid")}Posts${o.review ? `<span class="rounded-full bg-sun px-1.5 text-[11px] font-bold text-navy">${o.review}</span>` : ""}</button><button class="btn btn-primary" onclick="document.getElementById('ct').focus()">${ic("plus")}New post</button>`)
    + onboarding
    + (o.in_progress ? `<button onclick="postFilter='working';go('posts')" class="mb-5 flex w-full items-center gap-3 rounded-2xl border border-violet-200 bg-violet-50/70 px-4 py-3 text-left text-sm text-violet-800 transition hover:bg-violet-50 dark:border-violet-400/20 dark:bg-violet-400/[.07] dark:text-violet-200">${spin()}<span class="flex-1"><b>${o.in_progress} post${o.in_progress > 1 ? "s" : ""}</b> being made right now — research, writing, design, voice &amp; video.</span>${ic("chevR")}</button>` : "")
    + `<div class="grid grid-cols-2 gap-4 lg:grid-cols-4">${followers}
        ${kpi("send", "Posted", num(o.posted), "All time", "bg-emerald-50 text-emerald-600 dark:bg-emerald-400/10 dark:text-emerald-400")}
        ${kpi("calendar", "Scheduled", num(o.scheduled), o.next_post ? "Next in " + until(o.next_post.at) : "Queue is empty", "bg-blue-50 text-blue-600 dark:bg-blue-400/10 dark:text-blue-400")}
        ${kpi("eye", "Needs review", num(o.review), o.review ? `<button class="font-semibold text-amber-700 hover:underline dark:text-sun" onclick="postFilter='review';go('posts')">Review now →</button>` : "All clear", "bg-amber-50 text-amber-600 dark:bg-amber-400/10 dark:text-amber-400")}
        ${kpi("msg", "Auto DMs · 24h", num(o.dms_24h), `${num(o.dms_sent)} sent in total`)}
        ${kpi("click", "Link clicks", num(o.clicks), "Tracked links + bio")}
        ${kpi("userPlus", "Leads", num(o.leads), "From your bio page")}
      </div>
      <div class="mt-5 grid gap-5 lg:grid-cols-3">
        <div class="card card-pad lg:col-span-2">${cardHead("sparkles", "Make a post about anything", "Type a topic in any language. The agents research it, write it, design the carousel, record the voice and make the video.")}
          <div class="flex flex-col gap-2 sm:flex-row"><input id="ct" class="input h-11 w-full sm:flex-1" placeholder="e.g. Jinsi ya kutumia AI kutafuta kazi" onkeydown="if(event.key==='Enter')customTopic(document.getElementById('ctBtn'))">${langSelect("sm:w-48")}<button id="ctBtn" class="btn btn-primary h-11" onclick="customTopic(this)" data-busy="Starting">${ic("wand")}Create post</button></div>
          <div class="mt-3 flex flex-wrap gap-2">${["Jinsi ya kujikinga na matapeli wa M-Pesa", "AI tools 5 za bure kwa wanafunzi", "Simu bora chini ya 300k"].map(s => `<button class="rounded-full border border-slate-200 px-3 py-1 text-xs text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 dark:border-white/10 dark:text-slate-300 dark:hover:bg-white/[.05]" data-v="${esc(s)}" onclick="document.getElementById('ct').value=this.dataset.v;document.getElementById('ct').focus()">${esc(s)}</button>`).join("")}</div></div>
        <div class="card card-pad flex flex-col">${cardHead("clock", "Next post")}${next}
          <div class="mt-5 border-t border-slate-100 pt-4 text-xs text-slate-500 dark:border-white/[.06] dark:text-slate-400">Posting times <span class="ml-1 inline-flex flex-wrap gap-1">${(o.best_hours || []).map(h => `<span class="code">${String(h).padStart(2, "0")}:00</span>`).join("")}</span><div class="mt-1.5">Adjusts automatically to your results.</div></div></div>
      </div>
      <div class="mt-5 grid gap-5 lg:grid-cols-3">
        <div class="card card-pad lg:col-span-2">${cardHead("trend", "Follower growth", hist.length > 1 ? `${num(hist[0][1])} → <b class="text-slate-700 dark:text-slate-200">${num(hist[hist.length - 1][1])}</b> since ${new Date(hist[0][0] * 1000).toLocaleDateString([], { day: "numeric", month: "short" })}` : "")}
          ${chart ? `<div class="h-44">${chart}</div><div class="mt-2 flex justify-between text-[11px] text-slate-400 tabular"><span>${new Date(hist[0][0] * 1000).toLocaleDateString([], { day: "numeric", month: "short" })}</span><span>Today</span></div>`
            : empty("trend", "No follower data yet", "The chart fills in once Instagram is connected with the official login. It updates every 3 hours.", `<button class="btn btn-secondary btn-sm" onclick="go('brand')">Connect Instagram</button>`)}</div>
        <div class="card card-pad">${cardHead("link", "Accounts", "", `<button class="btn btn-ghost btn-sm -mr-2" onclick="go('brand')">Manage</button>`)}
          <div class="-my-3 divide-y divide-slate-100 dark:divide-white/[.06]">
            ${accRow("ig", "bg-gradient-to-br from-amber-400 via-pink-500 to-purple-600", "Instagram", ig.connected, ig.connected ? `${ig.username ? "@" + esc(ig.username) + " · " : ""}${ig.mode === "api" ? "official" : "browser login"}` : "Not connected")}
            ${accRow("music", "bg-slate-900 dark:bg-black dark:ring-1 dark:ring-white/10", "TikTok", tt.connected, tt.connected ? `${esc(tt.username || "")}${tt.username ? " · " : ""}${tt.mode === "api" ? "official" : "browser login"}` : "Not connected")}
            ${accRow("msg", "bg-brand", "Comment → DM", ig.dm_automation, ig.dm_automation ? "Replying to keywords automatically" : "Needs official Instagram connect")}
          </div></div>
      </div>`;
};

// CREATE
const GATE = { go: ["pill-green", "Greenlight"], maybe: ["pill-amber", "Maybe"], skip: ["pill-red", "Skip"] };
function gatePill(g) {
  if (!g || !g.verdict) return "";
  const [c, l] = GATE[g.verdict] || ["pill-gray", g.verdict];
  return `<span class="pill ${c}" title="${esc([g.reason, g.best_angle ? "Best angle: " + g.best_angle : ""].filter(Boolean).join("\n"))}">${ic(g.verdict === "go" ? "checkCircle" : g.verdict === "skip" ? "ban" : "info", "h-3 w-3")}${l}${g.score != null ? ` · ${Math.round(g.score)}` : ""}</span>`;
}
function gateDetails(g) {
  if (!g || !g.verdict) return "";
  const subs = [["Trend", g.trend], ["Audience fit", g.audience_fit], ["Freshness", g.freshness], ["Hook potential", g.hook_potential], ["Risk", g.risk]].filter(([, v]) => v != null);
  return `<details class="group mt-2"><summary class="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white">Greenlight report${ic("chevD", "h-3.5 w-3.5 transition group-open:rotate-180")}</summary>
    <div class="mt-2 space-y-2.5 rounded-xl bg-slate-50 p-3 text-[13px] leading-relaxed ring-1 ring-inset ring-slate-200/70 dark:bg-white/[.03] dark:ring-white/[.06]">
      ${subs.length ? `<div class="flex flex-wrap gap-1.5">${subs.map(([k, v]) => `<span class="rounded-md bg-white px-2 py-0.5 text-[11.5px] text-slate-600 ring-1 ring-slate-200 dark:bg-white/[.04] dark:text-slate-300 dark:ring-white/10">${k} <b class="tabular text-slate-900 dark:text-white">${esc(typeof v === "number" ? Math.round(v) : v)}</b></span>`).join("")}</div>` : ""}
      ${g.reason ? `<p class="text-slate-600 dark:text-slate-300">${esc(g.reason)}</p>` : ""}
      ${g.best_angle ? `<p class="text-slate-600 dark:text-slate-300"><b class="font-semibold text-slate-800 dark:text-white">Best angle:</b> ${esc(g.best_angle)}</p>` : ""}</div></details>`;
}
async function checkAll(btn) { const r = await run(btn, () => post(`/api/topics/check-all?brand=${BR}`)); if (r) { toast("Greenlight is checking the topics — results in about 30 s.", "success"); setTimeout(() => { if (tab === "create" && !modalOpen()) render(); }, 30000); } }
VIEWS.create = async () => {
  await loadLangs();
  const t = await api(`/api/topics?brand=${BR}`);
  const fresh = t.filter(x => x.status === "new").length;
  const scoreTone = s => s >= 75 ? "bg-emerald-50 text-emerald-700 ring-emerald-200 dark:bg-emerald-400/10 dark:text-emerald-300 dark:ring-emerald-400/20" : s >= 55 ? "bg-amber-50 text-amber-700 ring-amber-200 dark:bg-amber-400/10 dark:text-amber-300 dark:ring-amber-400/20" : "bg-slate-100 text-slate-600 ring-slate-200 dark:bg-white/5 dark:text-slate-300 dark:ring-white/10";
  const row = x => { const href = safeUrl(x.url); return `<div class="flex flex-col gap-3 px-5 py-4 transition hover:bg-slate-50/70 dark:hover:bg-white/[.02] sm:flex-row sm:items-center sm:gap-4 sm:px-6 ${x.status !== "new" ? "opacity-60" : ""}">
    <div class="flex min-w-0 flex-1 items-start gap-4">
      <span class="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-[15px] font-bold tabular ring-1 ring-inset ${scoreTone(x.score)}" title="Trend score">${Math.round(x.score)}</span>
      <div class="min-w-0 flex-1">${href !== "#" ? `<a href="${esc(href)}" target="_blank" rel="noopener" class="text-[14.5px] font-semibold leading-snug text-slate-900 hover:text-brand-500 dark:text-white dark:hover:text-brand-400">${esc(x.title)}</a>` : `<div class="text-[14.5px] font-semibold leading-snug text-slate-900 dark:text-white">${esc(x.title)}</div>`}
        ${x.summary ? `<p class="mt-1 line-clamp-2 text-[13px] leading-relaxed text-slate-500 dark:text-slate-400">${esc(x.summary)}</p>` : ""}
        <div class="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-400">${gatePill(x.gate)}<span class="pill pill-gray">${esc(x.source)}</span><span>${ago(x.created)}</span></div>${gateDetails(x.gate)}</div></div>
    <div class="flex shrink-0 gap-2 pl-[60px] sm:pl-0">${x.status === "new" ? `<button class="btn btn-primary btn-sm" onclick="produce(this,${x.id})" data-busy="Starting">${ic("wand", "h-3.5 w-3.5")}Create</button><button class="btn btn-secondary btn-sm" onclick="skipTopic(this,${x.id})">${ic("skip", "h-3.5 w-3.5")}Skip</button>` : statusPill(x.status)}</div></div>`; };
  return head("Create", "Pick a trending topic, or give the agents your own idea.")
    + `<div class="card mb-6 overflow-hidden"><div class="card-pad">${cardHead("sparkles", "Your own idea", "Any language works. Add an angle to steer the story — e.g. “for students”, “warn about scams”.")}
       <div class="grid gap-3 ${LANGS ? "md:grid-cols-[1fr_220px_190px_auto]" : "md:grid-cols-[1fr_260px_auto]"}"><input id="ct" class="input h-11" placeholder="Your topic or idea…" onkeydown="if(event.key==='Enter')customTopic(document.getElementById('ctBtn'))"><input id="ca" class="input h-11" placeholder="Angle (optional)" onkeydown="if(event.key==='Enter')customTopic(document.getElementById('ctBtn'))">${langSelect("")}<button id="ctBtn" class="btn btn-primary h-11" onclick="customTopic(this)" data-busy="Starting">${ic("wand")}Create post</button></div></div></div>
     <div class="card overflow-hidden"><div class="flex flex-wrap items-center gap-3 border-b border-slate-100 px-5 py-4 dark:border-white/[.06] sm:px-6">
       <div class="grid h-9 w-9 place-items-center rounded-xl bg-orange-50 text-orange-500 dark:bg-orange-400/10">${ic("flame")}</div>
       <div class="flex-1"><h3 class="card-title">Trending now</h3><p class="text-[13px] text-slate-500 dark:text-slate-400">${fresh} fresh topic${fresh === 1 ? "" : "s"} · scored for your audience</p></div>
       <div class="flex flex-wrap gap-2"><button class="btn btn-secondary btn-sm" onclick="checkAll(this)" data-busy="Checking">${ic("shield", "h-3.5 w-3.5")}Check all topics</button><button class="btn btn-secondary btn-sm" onclick="scan(this)" data-busy="Scanning">${ic("refresh", "h-3.5 w-3.5")}Scan trends now</button></div></div>
       ${t.length ? `<div class="divide-y divide-slate-100 dark:divide-white/[.05]">${t.map(row).join("")}</div>` : empty("flame", "No topics yet", "Scan the web for trending tech stories your audience will care about.", `<button class="btn btn-primary btn-sm" onclick="scan(this)" data-busy="Scanning">${ic("refresh", "h-3.5 w-3.5")}Scan trends now</button>`)}</div>`;
};

// POSTS
const FILTERS = [["review", "Needs review", "eye"], ["scheduled", "Scheduled", "calendar"], ["posted", "Posted", "send"], ["working", "In progress", "loader"], ["held", "Held", "pause"], ["failed", "Failed", "alert"]];
VIEWS.posts = async () => {
  await loadLangs();
  const all = await api(`/api/content?brand=${BR}`);
  const match = (x, f) => f === "working" ? WORKING.includes(x.status) : x.status === f;
  const counts = Object.fromEntries(FILTERS.map(([k]) => [k, all.filter(x => match(x, k)).length]));
  POSTS = all; const c = all.filter(x => match(x, postFilter));
  const emptyMsg = { review: ["eye", "Nothing to review", "When a post is ready and approval is on, it waits here for you."], scheduled: ["calendar", "Nothing scheduled", "Approved posts are queued here for the next posting slot."], posted: ["send", "No posts published yet", "Published posts appear here with their media."], working: ["sparkles", "Nothing in progress", "Start a new post from Home or Create — the agents take 3–6 minutes."], held: ["shield", "Nothing held", "Posts with facts the AI isn't sure about are held here for you to check."], failed: ["checkCircle", "No failures", "Great — every post went out fine."] }[postFilter];
  return head("Posts", "Everything the agents made. Review, edit or reschedule anything before it goes out.", `<button class="btn btn-primary" onclick="go('create')">${ic("plus")}New post</button>`)
    + `<div class="mb-6"><div class="seg no-scrollbar">${FILTERS.map(([k, l]) => `<button class="seg-btn ${k === postFilter ? "on" : ""}" onclick="postFilter='${k}';render()">${l}${counts[k] ? `<span class="rounded-md px-1.5 text-[11px] font-semibold tabular ${k === postFilter ? "bg-slate-100 text-slate-700 dark:bg-white/10 dark:text-white" : "bg-slate-200/70 text-slate-600 dark:bg-white/[.06] dark:text-slate-400"} ${k === "review" ? "!bg-sun !text-navy" : ""}">${counts[k]}</span>` : ""}</button>`).join("")}</div></div>`
    + (c.length ? `<div class="grid items-start gap-5 lg:grid-cols-2 2xl:grid-cols-3">${c.map(postCard).join("")}</div>` : `<div class="card">${empty(...emptyMsg, postFilter === "working" || postFilter === "review" ? `<button class="btn btn-secondary btn-sm" onclick="go('create')">${ic("sparkles", "h-3.5 w-3.5")}Create a post</button>` : "")}</div>`);
};
const scoreBar = (k, v) => v == null ? "" : `<div><div class="mb-1 flex justify-between text-xs"><span class="text-slate-500 dark:text-slate-400">${k}</span><span class="font-semibold tabular text-slate-700 dark:text-slate-200">${Math.round(v)}</span></div><div class="h-1.5 overflow-hidden rounded-full bg-slate-100 dark:bg-white/[.06]"><div class="h-full rounded-full ${v >= 80 ? "bg-emerald-500" : v >= 60 ? "bg-amber-500" : "bg-red-500"}" style="width:${Math.max(0, Math.min(100, v))}%"></div></div></div>`;
function reviewBlock(r, title, icon, keys, fixes) {
  if (!r) return "";
  const fx = Array.isArray(fixes) ? fixes.join("\n") : fixes;
  return `<details class="group border-b border-slate-100 dark:border-white/[.06]"><summary class="acc">${ic(icon, "h-3.5 w-3.5 text-slate-400")}<span class="flex-1">${title}${r.round ? ` <span class="text-slate-400">· round ${esc(r.round)}</span>` : ""}</span>${r.score != null ? `<span class="pill ${r.score >= 80 ? "pill-green" : r.score >= 60 ? "pill-amber" : "pill-red"}">${Math.round(r.score)}/100</span>` : ""}${ic("chevD", "h-4 w-4 text-slate-400 transition group-open:rotate-180")}</summary>
    <div class="space-y-4 px-5 pb-5 pt-1"><div class="grid grid-cols-2 gap-x-5 gap-y-3 sm:grid-cols-3">${keys.map(([l, k]) => scoreBar(l, r[k])).join("")}</div>
    ${fx ? `<div class="rounded-xl bg-blue-50 text-[13px] leading-relaxed text-blue-900 dark:bg-blue-400/10 dark:text-blue-100"><div class="flex items-center gap-2 px-3.5 pt-3 font-semibold">${ic("wand", "h-3.5 w-3.5")}What the AI will fix</div><div class="max-h-56 overflow-y-auto whitespace-pre-line break-words px-3.5 pb-3 pt-1.5">${esc(fx)}</div></div>` : ""}
    ${(r.notes || []).length ? `<ul class="space-y-1.5">${r.notes.map(n => `<li class="flex gap-2 text-[13px] leading-relaxed text-slate-600 dark:text-slate-300"><span class="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-slate-300 dark:bg-slate-600"></span>${esc(n)}</li>`).join("")}</ul>` : ""}</div></details>`;
}
function progressLine(msg) {
  if (!msg) return "";
  const s = String(msg).trim(), m = s.match(/(\d{1,3}(?:\.\d+)?)\s*%/), pct = m ? Math.min(100, +m[1]) : null;
  const text = (pct != null ? s.replace(m[0], "").replace(/\s{2,}/g, " ").replace(/[\s:–-]+$/, "") : s).replace(/\s+-\s+/g, " — ");
  return `<div class="mt-1.5 pl-7"><div class="flex items-center justify-between gap-3 text-[13px] text-violet-600/90 dark:text-violet-300/80"><span>${esc(text.charAt(0).toUpperCase() + text.slice(1))}</span>${pct != null ? `<span class="font-semibold tabular">${Math.round(pct)}%</span>` : ""}</div>
    ${pct != null ? `<div class="mt-2 h-1.5 overflow-hidden rounded-full bg-violet-100 dark:bg-violet-400/15"><div class="h-full rounded-full bg-violet-500 transition-all" style="width:${pct}%"></div></div>` : ""}</div>`;
}
const postLang = x => x.language || x.topic_language || null; // only fields the API actually exposes
const mmss = t => { t = Math.max(0, +t || 0); return `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`; };
function qaBlock(x) {
  const q = x.qa; if (!q) return "";
  const issues = (q.issues || []).slice().sort((a, b) => (b.severity || 0) - (a.severity || 0));
  const vc = q.voice_check || [];
  const sevTone = s => s >= 4 ? "pill-red" : s >= 3 ? "pill-amber" : "pill-gray";
  const lowVoice = vc.filter(v => v.similarity != null && v.similarity < 0.75).length;
  return `<details class="group border-b border-slate-100 dark:border-white/[.06]"><summary class="acc">${ic("eye", "h-3.5 w-3.5 text-slate-400")}<span class="flex-1">Video QA${q.pass ? ` <span class="text-slate-400">· pass ${esc(q.pass)}</span>` : ""}</span>${issues.length ? `<span class="pill pill-gray">${issues.length} issue${issues.length === 1 ? "" : "s"}</span>` : ""}${q.score != null ? `<span class="pill ${q.score >= 80 ? "pill-green" : q.score >= 60 ? "pill-amber" : "pill-red"}">${Math.round(q.score)}/100</span>` : ""}${ic("chevD", "h-4 w-4 text-slate-400 transition group-open:rotate-180")}</summary>
    <div class="space-y-4 px-5 pb-5 pt-1">
      ${q.verdict ? `<p class="text-[13.5px] leading-relaxed text-slate-700 dark:text-slate-200">${esc(q.verdict)}</p>` : ""}
      ${q.vs_references ? `<div class="rounded-xl bg-slate-50 p-3.5 ring-1 ring-inset ring-slate-200/70 dark:bg-white/[.03] dark:ring-white/[.06]"><div class="eyebrow mb-1.5">Compared with the best references</div><div class="max-h-44 overflow-y-auto whitespace-pre-line text-[13px] leading-relaxed text-slate-600 dark:text-slate-300">${esc(q.vs_references)}</div></div>` : ""}
      ${issues.length ? `<div><div class="eyebrow mb-2">Issues · most serious first</div><ul class="max-h-[420px] space-y-2 overflow-y-auto pr-1">${issues.map(it => `<li class="rounded-xl p-3 ring-1 ring-inset ring-slate-200/70 dark:ring-white/[.06]">
        <div class="flex flex-wrap items-center gap-1.5">${it.t != null ? `<button type="button" class="pill pill-blue cursor-pointer hover:bg-blue-100 dark:hover:bg-blue-400/20" onclick="seekVid(${x.id},${+it.t || 0})" title="Jump to this moment">${ic("play", "h-2.5 w-2.5")}${mmss(it.t)}</button>` : ""}<span class="pill ${sevTone(it.severity)}">Severity ${esc(it.severity)}/5</span>${it.type ? `<span class="pill pill-gray">${esc(String(it.type).replace(/_/g, " "))}</span>` : ""}${it.scene != null ? `<span class="text-[11px] text-slate-400">scene ${esc(+it.scene + 1)}</span>` : ""}</div>
        <p class="mt-2 text-[13px] leading-relaxed text-slate-700 dark:text-slate-200">${esc(it.problem)}</p>
        ${it.fix_action || it.new_text || it.visual_query ? `<div class="mt-2 flex flex-wrap items-start gap-1.5 text-[12.5px] text-slate-500 dark:text-slate-400"><span class="font-semibold text-emerald-700 dark:text-emerald-400">Fix:</span>${it.fix_action ? `<span>${esc(String(it.fix_action).replace(/_/g, " "))}</span>` : ""}${it.new_text ? `<span class="w-full text-slate-600 dark:text-slate-300">“${esc(it.new_text)}”</span>` : ""}${it.visual_query ? `<span class="code">${ic("search", "inline h-3 w-3")} ${esc(it.visual_query)}</span>` : ""}</div>` : ""}</li>`).join("")}</ul></div>` : ""}
      ${vc.length ? `<div><div class="mb-2 flex items-center justify-between"><span class="eyebrow">Voice check</span><span class="text-[11.5px] ${lowVoice ? "text-red-600 dark:text-red-400" : "text-emerald-600 dark:text-emerald-400"}">${lowVoice ? `${lowVoice} unclear line${lowVoice === 1 ? "" : "s"}` : "All lines clear"}</span></div>
        <ul class="max-h-80 divide-y divide-slate-100 overflow-y-auto rounded-xl ring-1 ring-inset ring-slate-200/70 dark:divide-white/[.05] dark:ring-white/[.06]">${vc.map(v => { const s = v.similarity, bad = s != null && s < 0.75; return `<li class="flex gap-3 p-3"><span class="mt-0.5 shrink-0 text-[11px] text-slate-400 tabular">#${esc(+v.scene + 1)}</span><div class="min-w-0 flex-1 text-[12.5px] leading-relaxed"><div class="text-slate-700 dark:text-slate-200">${esc(v.script)}</div><div class="mt-0.5 text-slate-400"><span class="font-medium">Heard:</span> ${esc(v.heard)}</div></div>${s != null ? `<span class="pill ${bad ? "pill-red" : "pill-green"} shrink-0 self-start tabular">${Math.round(s * 100)}%</span>` : ""}</li>`; }).join("")}</ul></div>` : ""}
    </div></details>`;
}
function seekVid(id, t) { const v = $("#vid-" + id); if (!v) return toast("No video on this post yet.", "error"); v.scrollIntoView({ behavior: "smooth", block: "center" }); try { v.currentTime = t; } catch (e) { /* not loaded */ } }
async function runQA(btn, id) { const r = await run(btn, () => post(`/api/content/${id}/qa`)); if (r) { toast("Video QA started — it watches, fixes and re-renders (several minutes).", "success"); postFilter = "working"; render(); } }
function switchLang(id) {
  const x = POSTS.find(p => p.id == id), cur = x && postLang(x);
  const ls = (LANGS || []).filter(l => l.code !== cur);
  if (!ls.length) return toast("Languages aren't available — restart the studio service.", "error");
  modal({ title: "Switch language", sub: "Makes a new version of this post. The original is kept.", icon: "globe", size: "sm",
    body: `<div class="grid gap-1.5">${ls.map(l => `<button class="flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-left text-sm font-medium text-slate-700 ring-1 ring-slate-200 transition hover:bg-slate-50 hover:ring-brand-500/40 dark:text-slate-200 dark:ring-white/10 dark:hover:bg-white/[.04]" onclick="doTranslate(this,${id},'${esc(l.code)}')" data-busy="Starting">${esc(l.name)}${ic("chevR", "h-4 w-4 text-slate-400")}</button>`).join("")}</div>` });
}
async function doTranslate(btn, id, code) {
  const r = await run(btn, () => post(`/api/content/${id}/translate`, { language: code }));
  if (r) { closeModal(); toast(`Making the ${langName(code)} version — it appears in In progress.`, "success"); postFilter = "working"; render(); }
}
function postCard(x) {
  const p = x.plan || {}, busy = WORKING.includes(x.status), rv = x.review, sr = x.script_review, qa = x.qa;
  const hooks = (Array.isArray(p.hook_candidates) ? p.hook_candidates : []).slice().sort((a, b) => (b.score || 0) - (a.score || 0));
  const chosenHook = ((p.scenes || [])[0] || {}).on_screen;
  GAL["p" + x.id] = x.slides || [];
  const btn = (cls, act, icon, label, busyLbl = "") => `<button class="btn ${cls} btn-sm" onclick="${act}" ${busyLbl ? `data-busy="${busyLbl}"` : ""}>${ic(icon, "h-3.5 w-3.5")}${label}</button>`;
  const acts = [];
  if (x.status === "review") acts.push(btn("btn-primary", `approve(this,${x.id})`, "check", "Approve &amp; schedule", "Approving"), btn("btn-blue", `pub(this,${x.id})`, "send", "Post now", "Posting"));
  if (x.status === "scheduled") acts.push(btn("btn-blue", `pub(this,${x.id})`, "send", "Post now", "Posting"), btn("btn-secondary", `resched(${x.id},${x.scheduled || 0})`, "calendar", "Reschedule"), btn("btn-secondary", `unschedule(this,${x.id})`, "x", "Unschedule"));
  if (x.status === "held") acts.push(btn("btn-primary", `approve(this,${x.id})`, "shield", "Facts OK → make it", "Starting"));
  if (x.status === "failed" && (x.slides || []).length) acts.push(btn("btn-blue", `pub(this,${x.id})`, "refresh", "Retry posting", "Posting"));
  if (x.plan && !busy && x.status !== "posted") acts.push(btn("btn-secondary", `editPost(${x.id})`, "pencil", "Edit"), btn("btn-secondary", `revisePost(${x.id})`, "wand", "Ask AI to change"), btn("btn-secondary", `autoVisuals(this,${x.id})`, "sparkles", "Find new visuals", "Starting"));
  if (x.video_url && !busy && x.status !== "posted") acts.push(btn("btn-secondary", `runQA(this,${x.id})`, "eye", "Run Video QA", "Starting"));
  if (x.plan && !busy) acts.push(btn("btn-secondary", `switchLang(${x.id})`, "globe", "Switch language"));
  const sub = (k, v) => v == null ? "" : `<div><div class="mb-1 flex justify-between text-xs"><span class="text-slate-500 dark:text-slate-400">${k}</span><span class="font-semibold tabular text-slate-700 dark:text-slate-200">${Math.round(v)}</span></div><div class="h-1.5 overflow-hidden rounded-full bg-slate-100 dark:bg-white/[.06]"><div class="h-full rounded-full ${v >= 80 ? "bg-emerald-500" : v >= 60 ? "bg-amber-500" : "bg-red-500"}" style="width:${Math.max(0, Math.min(100, v))}%"></div></div></div>`;
  return `<article class="card flex flex-col overflow-hidden">
    <div class="px-5 pb-4 pt-5">
      <div class="flex items-start gap-3"><div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-2">${statusPill(x.status)}${postLang(x) ? `<span class="pill pill-gray">${ic("globe", "h-3 w-3")}${esc(langName(postLang(x)))}</span>` : ""}<span class="text-xs text-slate-400 tabular">#${x.id} · ${ago(x.created)}</span></div>
        <h3 class="mt-2.5 text-[15.5px] font-semibold leading-snug tracking-tight text-slate-900 dark:text-white">${esc(p.title_sw || x.topic || "Untitled")}</h3>
        ${x.topic ? `<p class="mt-1 line-clamp-1 text-[13px] text-slate-500 dark:text-slate-400">${safeUrl(x.topic_url) !== "#" ? `<a class="hover:text-brand-500 hover:underline" href="${esc(safeUrl(x.topic_url))}" target="_blank" rel="noopener">${esc(x.topic)}</a>` : esc(x.topic)}</p>` : ""}</div>
        ${[[sr, "Script", "Script check"], [rv, "Visuals", "Creative Director visual review"], [qa, "QA", "Video QA"]].some(([r]) => r && r.score != null) ? `<div class="flex shrink-0 gap-2.5">${[[sr, "Script", "Script check"], [rv, "Visuals", "Creative Director visual review"], [qa, "QA", "Video QA"]].filter(([r]) => r && r.score != null).map(([r, l, t]) => `<div class="flex flex-col items-center gap-1" title="${t}">${ring(r.score, 40)}<span class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">${l}</span></div>`).join("")}</div>` : ""}</div>
      ${x.status === "scheduled" && x.scheduled ? `<div class="mt-3 inline-flex items-center gap-2 rounded-lg bg-blue-50 px-2.5 py-1.5 text-xs font-medium text-blue-700 dark:bg-blue-400/10 dark:text-blue-300">${ic("calendar", "h-3.5 w-3.5")}${esc(when(x.scheduled))} · in ${until(x.scheduled)}</div>` : ""}
      ${x.status === "posted" && x.posted ? `<div class="mt-3 inline-flex items-center gap-2 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-xs font-medium text-emerald-700 dark:bg-emerald-400/10 dark:text-emerald-300">${ic("check", "h-3.5 w-3.5")}Posted ${esc(when(x.posted))}</div>` : ""}
      ${x.error && !busy ? `<div class="mt-3 flex gap-2 rounded-xl px-3 py-2.5 text-[13px] leading-snug ${x.status === "failed" ? "bg-red-50 text-red-700 dark:bg-red-400/10 dark:text-red-300" : "bg-amber-50 text-amber-800 dark:bg-amber-400/10 dark:text-amber-200"}">${ic("alert", "mt-0.5 h-3.5 w-3.5")}<span class="min-w-0 break-words">${esc(x.error)}</span></div>` : ""}
    </div>
    ${busy ? `<div class="mx-5 mb-5 rounded-xl border border-dashed border-violet-200 bg-violet-50/50 p-5 dark:border-violet-400/20 dark:bg-violet-400/[.05]"><div class="flex items-center gap-3 text-sm font-medium text-violet-700 dark:text-violet-300">${spin()}<span>Agents are ${esc(x.status)}…</span></div>${progressLine(x.error)}
        <div class="mt-4 flex gap-2">${[...Array(5)].map(() => `<div class="skel aspect-[4/5] flex-1 !rounded-lg"></div>`).join("")}</div></div>` : ""}
    ${!busy && (x.slides || []).length ? `<div class="flex snap-x scroll-px-5 gap-2 overflow-x-auto px-5 pb-1 no-scrollbar">${x.slides.map((s, i) => `<button onclick="lb('p${x.id}',${i})" class="group relative shrink-0 snap-start overflow-hidden rounded-lg ring-1 ring-slate-200 dark:ring-white/10" aria-label="Open slide ${i + 1}"><img loading="lazy" src="${esc(s)}" alt="" class="h-40 w-32 object-cover transition duration-300 group-hover:scale-105"><span class="absolute bottom-1 left-1 rounded bg-black/55 px-1.5 text-[10px] font-semibold text-white tabular">${i + 1}</span></button>`).join("")}</div>` : ""}
    ${!busy && x.video_url ? `<div class="mx-5 mt-3 flex justify-center rounded-xl bg-slate-100 p-3 dark:bg-white/[.03]"><video id="vid-${x.id}" controls preload="metadata" playsinline src="${esc(x.video_url)}" class="block h-[360px] w-auto max-w-full rounded-lg shadow-md"></video></div>` : ""}
    <div class="mt-4 border-t border-slate-100 dark:border-white/[.06]">
      ${reviewBlock(sr, "Script check", "file", [["Hook", "hook"], ["Clarity", "clarity"], ["Virality", "virality"], ["Accuracy", "accuracy"], ["Language", "language"], ["Human sound", "human_sound"]], sr && sr.fixes)}
      ${reviewBlock(rv, "Creative Director · visuals", "target", [["Hook", "hook"], ["Clarity", "clarity"], ["Design", "design"], ["Virality", "virality"], ["Language", "language"]], rv && rv.fix_instructions)}
      ${qaBlock(x)}
      ${hooks.length ? `<details class="group border-b border-slate-100 dark:border-white/[.06]"><summary class="acc">${ic("zap", "h-3.5 w-3.5 text-slate-400")}<span class="flex-1">Hook options</span><span class="pill pill-gray">${hooks.length}</span>${ic("chevD", "h-4 w-4 text-slate-400 transition group-open:rotate-180")}</summary>
        <ol class="space-y-2 px-5 pb-5 pt-1">${hooks.map(h => { const chosen = chosenHook && h.on_screen === chosenHook; return `<li class="rounded-xl p-3 ring-1 ring-inset ${chosen ? "bg-sun/10 ring-sun/50 dark:bg-sun/[.07] dark:ring-sun/30" : "bg-slate-50 ring-slate-200/70 dark:bg-white/[.02] dark:ring-white/[.06]"}">
          <div class="flex items-start gap-3"><span class="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-[12px] font-bold tabular ${h.score >= 80 ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-400/15 dark:text-emerald-300" : h.score >= 60 ? "bg-amber-100 text-amber-700 dark:bg-amber-400/15 dark:text-amber-300" : "bg-slate-200 text-slate-600 dark:bg-white/10 dark:text-slate-300"}">${h.score != null ? Math.round(h.score) : "–"}</span>
          <div class="min-w-0 flex-1"><div class="flex flex-wrap items-center gap-1.5">${h.formula ? `<span class="pill pill-gray">${esc(h.formula)}</span>` : ""}${chosen ? `<span class="pill pill-sun">${ic("check", "h-3 w-3")}Chosen</span>` : ""}</div>
          ${h.on_screen ? `<div class="mt-1.5 text-[13.5px] font-semibold leading-snug text-slate-900 dark:text-white">${esc(h.on_screen)}</div>` : ""}${h.spoken ? `<div class="mt-0.5 text-[13px] leading-relaxed text-slate-500 dark:text-slate-400">“${esc(h.spoken)}”</div>` : ""}</div></div></li>`; }).join("")}</ol></details>` : ""}
      ${x.caption ? `<details class="group border-b border-slate-100 dark:border-white/[.06]"><summary class="acc">${ic("file", "h-3.5 w-3.5 text-slate-400")}<span class="flex-1">Caption &amp; DM</span>${x.keyword ? `<span class="pill pill-gray font-mono">${esc(x.keyword)}</span>` : ""}${ic("chevD", "h-4 w-4 text-slate-400 transition group-open:rotate-180")}</summary>
        <div class="space-y-3 px-5 pb-5 pt-1"><div class="prose-pre">${esc(x.caption)}</div>
        <dl class="grid gap-2 text-[13px]">${[["DM", p.dm_text_sw], ["Link", p.resource_url], ["Offer idea", p.offer_idea]].filter(r => r[1]).map(([k, v]) => `<div class="flex gap-3"><dt class="w-20 shrink-0 text-slate-400">${k}</dt><dd class="min-w-0 break-words text-slate-700 dark:text-slate-300">${k === "Link" && safeUrl(v) !== "#" ? `<a class="text-brand-500 hover:underline dark:text-brand-400" href="${esc(safeUrl(v))}" target="_blank" rel="noopener">${esc(v)}</a>` : esc(v)}</dd></div>`).join("")}</dl></div></details>` : ""}
      ${Array.isArray(p.credits) && p.credits.length ? `<div class="flex gap-2 border-b border-slate-100 px-5 py-2.5 text-[11.5px] leading-relaxed text-slate-400 dark:border-white/[.06]">${ic("image", "mt-0.5 h-3 w-3")}<span><b class="font-semibold text-slate-500 dark:text-slate-300">Photo credits:</b> ${esc(p.credits.join(" · "))}</span></div>` : ""}
      <details class="group" data-research="${x.id}"><summary class="acc">${ic("book", "h-3.5 w-3.5 text-slate-400")}<span class="flex-1">Research &amp; sources</span>${ic("chevD", "h-4 w-4 text-slate-400 transition group-open:rotate-180")}</summary>
        <div class="px-5 pb-5 pt-1"><div class="prose-pre" data-r="${x.id}"><div class="space-y-2"><div class="skel h-3 w-full"></div><div class="skel h-3 w-5/6"></div><div class="skel h-3 w-2/3"></div></div></div></div></details>
    </div>
    <div class="mt-auto flex flex-wrap items-center gap-2 border-t border-slate-100 bg-slate-50/60 px-5 py-3.5 dark:border-white/[.06] dark:bg-white/[.015]">${acts.join("")}
      <button class="btn btn-danger btn-sm btn-icon ml-auto !h-8 !w-8" title="Delete post" aria-label="Delete post" onclick="delPost(${x.id})">${ic("trash", "h-3.5 w-3.5")}</button></div>
  </article>`;
}

// CALENDAR
VIEWS.calendar = async () => {
  const c = (await api(`/api/content?brand=${BR}`)).filter(x => (x.status === "scheduled" && x.scheduled) || (x.status === "posted" && x.posted));
  POSTS = c;
  const start = new Date(); start.setHours(0, 0, 0, 0); start.setDate(start.getDate() - 1);
  const days = [...Array(7)].map((_, i) => { const d = new Date(start); d.setDate(d.getDate() + i); return d; });
  const today = new Date().toDateString(), ts = x => x.status === "posted" ? x.posted : x.scheduled;
  const nSched = c.filter(x => x.status === "scheduled").length;
  return head("Calendar", "Yesterday and the next 6 days. Click a scheduled post to move it.",
    `<div class="flex items-center gap-4 text-xs text-slate-500 dark:text-slate-400"><span class="flex items-center gap-1.5"><span class="h-2.5 w-2.5 rounded-full bg-blue-500"></span>Scheduled (${nSched})</span><span class="flex items-center gap-1.5"><span class="h-2.5 w-2.5 rounded-full bg-emerald-500"></span>Posted</span></div>`)
    + `<div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">${days.map(d => {
      const items = c.filter(x => new Date(ts(x) * 1000).toDateString() === d.toDateString()).sort((a, b) => ts(a) - ts(b));
      const isToday = d.toDateString() === today, past = d < new Date(new Date().toDateString());
      return `<div class="card flex min-h-[200px] flex-col p-3 ${isToday ? "!border-brand-500/50 ring-4 ring-brand-500/10 dark:!border-brand-400/40" : ""} ${past ? "opacity-75" : ""}">
        <div class="mb-3 flex items-baseline justify-between px-1"><div><div class="text-[11px] font-semibold uppercase tracking-wider ${isToday ? "text-brand-500 dark:text-brand-400" : "text-slate-400"}">${d.toLocaleDateString([], { weekday: "short" })}</div><div class="text-xl font-semibold tabular text-slate-900 dark:text-white">${d.getDate()}</div></div>${isToday ? `<span class="pill pill-blue">Today</span>` : `<span class="text-xs text-slate-400">${d.toLocaleDateString([], { month: "short" })}</span>`}</div>
        <div class="flex flex-1 flex-col gap-2">${items.map(x => { const sch = x.status === "scheduled"; return `<button ${sch ? `onclick="resched(${x.id},${x.scheduled})"` : "disabled"} class="w-full rounded-lg border-l-[3px] px-2.5 py-2 text-left text-xs transition ${sch ? "border-blue-500 bg-blue-50 hover:bg-blue-100 dark:bg-blue-400/10 dark:hover:bg-blue-400/[.15]" : "cursor-default border-emerald-500 bg-emerald-50 dark:bg-emerald-400/10"}">
            <div class="flex items-center gap-1 font-semibold tabular ${sch ? "text-blue-700 dark:text-blue-300" : "text-emerald-700 dark:text-emerald-300"}">${ic(sch ? "clock" : "check", "h-3 w-3")}${hhmm(ts(x))}</div>
            <div class="mt-0.5 line-clamp-3 font-medium leading-snug text-slate-700 dark:text-slate-200">${esc((x.plan || {}).title_sw || x.topic || "")}</div></button>`; }).join("") || `<div class="grid flex-1 place-items-center rounded-lg border border-dashed border-slate-200 py-6 text-xs text-slate-400 dark:border-white/[.07]">No posts</div>`}</div></div>`;
    }).join("")}</div>`;
};

// LEARN
const CREATOR_SUGGESTIONS = ["MKBHD", "Tech Burner", "Marques Brownlee shorts", "Mrwhosetheboss", "Africa Tech Summit", "TechCabal", "Mwananchi Digital"];
const PB_SECTIONS = [
  ["virality_tactics", "Why it goes viral", "flame"],
  ["hook_formulas", "Hook formulas", "zap"], ["carousel_structure", "Carousel structure", "layers"], ["slide_text_rules", "Slide text rules", "type"],
  ["video_rules", "Video rules", "film"], ["design_rules", "Design rules", "palette"], ["caption_rules", "Caption rules", "file"],
  ["cta_patterns", "Call-to-action patterns", "megaphone"], ["script_templates", "Script templates", "quote"], ["avoid", "Avoid", "ban"],
];
function jobLine(j, kind) {
  if (!j || !j.state) return `<span class="text-white/55">${kind === "study" ? "Not run yet for this brand." : "Not run yet."}</span>`;
  if (j.state === "running") return `<span class="inline-flex items-center gap-2 font-medium text-sun">${spin("h-3.5 w-3.5")}${kind === "study" ? "Studying your inspiration… usually 2–5 min" : "Researching design galleries… usually 2–4 min"}</span>`;
  if (j.state === "done") return `<span class="inline-flex items-center gap-2 text-emerald-300">${ic("checkCircle", "h-3.5 w-3.5")}Done ${ago(j.t)}</span>`;
  return `<span class="inline-flex items-start gap-2 text-red-300">${ic("alert", "mt-0.5 h-3.5 w-3.5")}<span class="break-words">${esc(String(j.state).replace(/^error:\s*/, "Failed: "))}</span></span>`;
}
VIEWS.learn = async () => {
  const [insp, pbr] = await Promise.all([opt(api(`/api/inspiration?brand=${BR}`)), opt(api(`/api/playbook?brand=${BR}`))]);
  if (insp === null && pbr === null) {
    return head("Learn", "Teach the AI from the best creators.") + `<div class="card">${empty("refresh", "Restart the studio to enable Learn", "This page needs the latest Sauti Studio engine. Restart the Sauti Studio service, then reload this page.", `<button class="btn btn-secondary btn-sm" onclick="render({skeleton:true})">${ic("refresh", "h-3.5 w-3.5")}Reload</button>`)}</div>`;
  }
  const items = insp || [], pb = (pbr && pbr.playbook) || {}, jobs = (pbr && pbr.jobs) || {};
  items.forEach(it => { GAL["i" + it.id] = it.media_urls || []; });
  const studyRunning = jobs.study && jobs.study.state === "running", designRunning = jobs.design && jobs.design.state === "running";
  const lf = pb.learned_from;
  const kindPill = k => k === "tiktok" ? `<span class="pill bg-black/70 text-white ring-white/10 backdrop-blur">${ic("music", "h-3 w-3")}TikTok</span>` : k === "creator" ? `<span class="pill bg-brand/85 text-white ring-white/10 backdrop-blur">${ic("user", "h-3 w-3")}Creator</span>` : `<span class="pill bg-white/85 text-slate-700 ring-slate-900/5 backdrop-blur">${ic("upload", "h-3 w-3")}Upload</span>`;
  const tile = it => { const m = it.media_urls || []; return `<div class="card group relative flex flex-col overflow-hidden">
      <div class="relative aspect-[4/5] overflow-hidden bg-slate-100 dark:bg-white/[.04]">${m.length ? `<button class="h-full w-full" onclick="lb('i${it.id}',0)" aria-label="View"><img loading="lazy" src="${esc(m[0])}" alt="" class="h-full w-full object-cover transition duration-300 group-hover:scale-[1.04]"></button>` : `<div class="grid h-full w-full place-items-center bg-gradient-to-br from-navy to-brand"><span class="grid h-16 w-16 place-items-center rounded-full bg-white/10 text-xl font-bold text-white ring-1 ring-white/20">${esc(initials(it.title))}</span></div>`}
        <div class="pointer-events-none absolute left-2 top-2">${kindPill(it.kind)}</div>
        ${m.length > 1 ? `<span class="pointer-events-none absolute bottom-2 left-2 rounded-md bg-black/60 px-1.5 py-0.5 text-[10px] font-semibold text-white tabular">${ic("image", "inline h-3 w-3")} ${m.length}</span>` : ""}
        <button onclick="delInsp(${it.id})" aria-label="Remove" title="Remove" class="absolute right-2 top-2 grid h-8 w-8 place-items-center rounded-lg bg-white/90 text-slate-600 opacity-100 shadow-sm transition hover:text-red-600 sm:opacity-0 sm:group-hover:opacity-100 dark:bg-ink-800/90 dark:text-slate-300">${ic("trash", "h-3.5 w-3.5")}</button></div>
      <div class="p-3"><div class="line-clamp-2 text-[13px] font-semibold leading-snug text-slate-900 dark:text-white">${esc(it.title || it.ref)}</div>${it.notes ? `<div class="mt-1 line-clamp-2 text-xs text-slate-500 dark:text-slate-400">${esc(it.notes)}</div>` : ""}<div class="mt-1.5 text-[11px] text-slate-400">${ago(it.created)}</div></div>
      ${it.transcript ? `<details class="group mt-auto border-t border-slate-100 dark:border-white/[.06]"><summary class="flex cursor-pointer items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:text-slate-300 dark:hover:bg-white/[.03]">${ic("msg", "h-3.5 w-3.5 text-slate-400")}<span class="flex-1">What they say</span>${ic("chevD", "h-3.5 w-3.5 text-slate-400 transition group-open:rotate-180")}</summary><div class="max-h-48 overflow-y-auto whitespace-pre-wrap px-3 pb-3 text-xs leading-relaxed text-slate-600 dark:text-slate-300">${esc(it.transcript)}</div></details>` : ""}</div>`; };
  const list = arr => `<ul class="space-y-2">${arr.map(r => `<li class="flex gap-2.5 text-[13.5px] leading-relaxed text-slate-600 dark:text-slate-300"><span class="mt-[8px] h-1.5 w-1.5 shrink-0 rounded-full bg-sun"></span><span>${esc(r)}</span></li>`).join("")}</ul>`;
  const dr = pb.design_research;
  const swatches = s => (String(s).match(/#[0-9a-f]{6}\b|#[0-9a-f]{3}\b/gi) || []).map(h => `<span class="inline-block h-4 w-4 rounded ring-1 ring-black/10" style="background:${esc(h)}"></span>`).join("");
  const tabBtn = (k, i, l) => `<button class="seg-btn ${learnTab === k ? "on" : ""}" data-lt="${k}" onclick="setLearnTab('${k}')">${ic(i, "h-3.5 w-3.5")}${l}</button>`;

  return head("Learn", "Teach the AI from the best creators. Add posts you love, then let it study them and update the playbook every agent follows.",
    `<button class="btn btn-primary btn-lg" onclick="study(this)" data-busy="Starting" ${studyRunning ? "disabled" : ""}>${studyRunning ? spin() : ic("cap")}Study &amp; update playbook</button>`)
    + `<div class="grid gap-5 lg:grid-cols-5">
      <div class="card card-pad lg:col-span-3">${cardHead("plus", "Add inspiration", "Screenshots, carousels, screen recordings, TikTok links or whole creators. The more examples, the sharper the playbook.")}
        <div class="seg mb-5 w-full sm:w-auto">${tabBtn("upload", "upload", "Screenshots &amp; videos")}${tabBtn("tiktok", "link", "TikTok link")}${tabBtn("creator", "user", "Creator")}</div>
        <div data-lp="upload" class="${learnTab === "upload" ? "" : "hidden"}">
          <label id="dz" for="fileIn" class="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50/50 px-6 py-9 text-center transition hover:border-brand-500/50 hover:bg-blue-50/40 dark:border-white/10 dark:bg-white/[.02] dark:hover:border-brand-400/40 dark:hover:bg-brand-400/[.04]">
            <span class="grid h-12 w-12 place-items-center rounded-2xl bg-white text-brand-500 shadow-sm ring-1 ring-slate-200 dark:bg-ink-800 dark:text-brand-400 dark:ring-white/10">${ic("upload", "h-5 w-5")}</span>
            <span class="mt-3 text-sm font-semibold text-slate-900 dark:text-white">Drop screenshots or screen recordings</span>
            <span class="mt-1 max-w-sm text-xs leading-relaxed text-slate-500 dark:text-slate-400">Screen recordings of creators you love — we transcribe how they talk, locally. Carousel screenshots work too.</span><span class="mt-2 text-xs text-slate-400">or <span class="font-semibold text-brand-500 dark:text-brand-400">browse files</span> · PNG, JPG, WEBP, MP4, MOV · up to 20</span></label>
          <input id="fileIn" type="file" multiple accept="image/png,image/jpeg,image/webp,video/mp4,video/quicktime,video/webm,.m4v,.mov" class="hidden" onchange="addFiles(this.files);this.value=''">
          <div id="pendingList" class="mt-3"></div>
          <div class="mt-4 flex flex-col gap-2 sm:flex-row"><input id="upNote" class="input flex-1" placeholder="What do you like about these? (optional)"><button id="upBtn" class="btn btn-primary" onclick="uploadInsp(this)" data-busy="Uploading" disabled>${ic("upload")}Add to library</button></div></div>
        <div data-lp="tiktok" class="${learnTab === "tiktok" ? "" : "hidden"} space-y-4">
          ${field("TikTok video link", `<input id="ttUrl" class="input" placeholder="https://www.tiktok.com/@creator/video/…" inputmode="url">`, "Public videos only — we read the title, creator and cover through TikTok's official embed.")}
          ${field("Why you like it (optional)", `<input id="ttNote" class="input" placeholder="e.g. the first 2 seconds hook, the captions style">`)}
          <button class="btn btn-primary" onclick="addTikTok(this)" data-busy="Adding">${ic("plus")}Add TikTok</button></div>
        <div data-lp="creator" class="${learnTab === "creator" ? "" : "hidden"} space-y-4">
          ${field("Creator or page to study", `<input id="crName" class="input" placeholder="e.g. MKBHD">`)}
          <div class="flex flex-wrap gap-2">${CREATOR_SUGGESTIONS.map(s => `<button class="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600 transition hover:border-brand-500/40 hover:text-brand-500 dark:border-white/10 dark:bg-white/[.03] dark:text-slate-300 dark:hover:text-white" data-v="${esc(s)}" onclick="document.getElementById('crName').value=this.dataset.v">+ ${esc(s)}</button>`).join("")}</div>
          ${field("What to learn from them (optional)", `<input id="crNote" class="input" placeholder="e.g. clean explainer pacing, honest reviews">`)}
          <button class="btn btn-primary" onclick="addCreator(this)" data-busy="Adding">${ic("plus")}Add creator</button></div>
      </div>
      <div class="flex flex-col gap-5 lg:col-span-2">
        <div class="relative overflow-hidden rounded-2xl bg-gradient-to-br from-navy via-navy-800 to-brand p-5 text-white shadow-lift sm:p-6">
          <div class="pointer-events-none absolute -right-12 -top-12 h-40 w-40 rounded-full bg-sun/25 blur-3xl"></div>
          <div class="relative"><div class="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[.1em] text-sun">${ic("cap", "h-3.5 w-3.5")}Creator intelligence</div>
          <h3 class="mt-2 text-lg font-semibold tracking-tight">Study &amp; update playbook</h3>
          <p class="mt-1.5 text-sm leading-relaxed text-white/70">The AI looks at every screenshot, video frame and creator in your library — plus your own best posts — and writes the rules every agent follows.</p>
          <div class="mt-4 grid grid-cols-3 gap-2 text-center">${[[items.length, "examples"], [items.filter(i => i.kind === "creator").length, "creators"], [lf ? lf.images : 0, "images studied"]].map(([n, l]) => `<div class="rounded-xl bg-white/[.07] px-2 py-2.5 ring-1 ring-white/10"><div class="text-lg font-semibold tabular">${n}</div><div class="text-[11px] text-white/55">${l}</div></div>`).join("")}</div>
          <div id="studyState" class="mt-4 min-h-[20px] text-[13px]">${jobLine(jobs.study, "study")}</div>
          <button class="btn btn-primary mt-4 w-full" onclick="study(this)" data-busy="Starting" ${studyRunning ? "disabled" : ""}>${studyRunning ? spin() : ic("sparkles")}${studyRunning ? "Studying…" : "Study now"}</button></div></div>
        <div class="card card-pad">${cardHead("palette", "Design research", "Researches what top designers do right now on Dribbble, Behance, Pinterest, Awwwards and Motion Array — then turns it into slide and animation rules.")}
          <div class="mb-4 flex flex-wrap gap-1.5">${["Dribbble", "Behance", "Pinterest", "Awwwards", "Motion Array"].map(s => `<span class="pill pill-gray">${s}</span>`).join("")}</div>
          <div class="flex flex-col gap-2 sm:flex-row"><input id="drFocus" class="input flex-1" placeholder="Focus (optional), e.g. bold news carousels"><button class="btn btn-secondary" onclick="designResearch(this)" data-busy="Starting" ${designRunning ? "disabled" : ""}>${designRunning ? spin() : ic("search")}Research</button></div>
          <div id="designState" class="mt-3 rounded-lg bg-navy px-3 py-2 text-[12.5px] dark:bg-white/[.04] ${jobs.design && jobs.design.state ? "" : "hidden"}">${jobLine(jobs.design, "design")}</div></div>
      </div></div>

    <div class="mb-4 mt-10 flex items-end justify-between gap-3"><div><h2 class="text-lg font-semibold tracking-tight text-slate-900 dark:text-white">Inspiration library</h2><p class="text-sm text-slate-500 dark:text-slate-400">${items.length} item${items.length === 1 ? "" : "s"} the AI learns from</p></div></div>
    ${items.length ? `<div class="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">${items.map(tile).join("")}</div>` : `<div class="card">${empty("image", "Your library is empty", "Add 5–10 posts you wish you had made. Screenshots of carousels and screen recordings of Reels work best.")}</div>`}

    <div class="mb-4 mt-10 flex flex-wrap items-end justify-between gap-3"><div><div class="flex flex-wrap items-center gap-2"><h2 class="text-lg font-semibold tracking-tight text-slate-900 dark:text-white">Your playbook</h2>${pbr && pbr.is_default ? `<span class="pill pill-blue">${ic("shield", "h-3 w-3")}Built-in best practices</span>` : pbr ? `<span class="pill pill-green">${ic("sparkles", "h-3 w-3")}Learned for ${esc(B().name)}</span>` : ""}</div>
      <p class="text-sm text-slate-500 dark:text-slate-400">Every writer, designer and video agent follows these rules.${lf && lf.t ? ` Last studied ${ago(lf.t)} from ${lf.items} examples.` : ""}</p></div>
      ${pbr && !pbr.is_default ? `<button class="btn btn-secondary btn-sm" onclick="resetPlaybook()">${ic("reset", "h-3.5 w-3.5")}Reset to defaults</button>` : ""}</div>
    ${pbr ? `${pb.summary ? `<div class="card card-pad mb-5 flex gap-4"><span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-sun/15 text-amber-600 dark:text-sun">${ic("quote")}</span><p class="text-[14.5px] leading-relaxed text-slate-700 dark:text-slate-200">${esc(pb.summary)}</p></div>` : ""}
      ${(pb.speaking_style || []).length || (pb.explanation_techniques || []).length ? `<div class="card card-pad mb-5">${cardHead("msg", "How they speak &amp; explain", "The voice, rhythm and teaching tricks the writer and voice-over copy.")}<div class="grid gap-6 md:grid-cols-2">${(pb.speaking_style || []).length ? `<div><div class="eyebrow mb-2.5">Speaking style</div>${list(pb.speaking_style)}</div>` : ""}${(pb.explanation_techniques || []).length ? `<div><div class="eyebrow mb-2.5">Explanation techniques</div>${list(pb.explanation_techniques)}</div>` : ""}</div></div>` : ""}
      <div class="grid gap-5 md:grid-cols-2">${PB_SECTIONS.filter(([k]) => (pb[k] || []).length).map(([k, l, i]) => `<div class="card card-pad">${cardHead(i, l, "", `<span class="pill pill-gray">${pb[k].length}</span>`)}${list(pb[k])}</div>`).join("")}</div>
      ${(pb.examples || []).length ? `<div class="card card-pad mt-5">${cardHead("quote", "Model lines", "Concrete examples the writer copies the style of.")}<div class="grid gap-3 sm:grid-cols-2">${pb.examples.map(e => `<div class="rounded-xl bg-slate-50 p-3.5 text-[13.5px] leading-relaxed text-slate-700 ring-1 ring-inset ring-slate-200/70 dark:bg-white/[.03] dark:text-slate-300 dark:ring-white/[.06]">${esc(e)}</div>`).join("")}</div></div>` : ""}
      ${dr ? `<div class="card card-pad mt-5">${cardHead("palette", "Design research", `${dr.focus ? "Focus: " + esc(dr.focus) + " · " : ""}${dr.t ? "updated " + ago(dr.t) : ""}`)}
        <div class="grid gap-6 md:grid-cols-2">${[["trends", "Trends"], ["carousel_ideas", "Carousel ideas"], ["animation_ideas", "Animation ideas"], ["typography", "Typography"]].filter(([k]) => (dr[k] || []).length).map(([k, l]) => `<div><div class="eyebrow mb-2.5">${l}</div>${list(dr[k])}</div>`).join("")}
        ${(dr.palettes || []).length ? `<div><div class="eyebrow mb-2.5">Palettes</div><ul class="space-y-2">${dr.palettes.map(p => `<li class="flex flex-wrap items-center gap-2 text-[13.5px] text-slate-600 dark:text-slate-300"><span class="flex gap-1">${swatches(p)}</span>${esc(p)}</li>`).join("")}</ul></div>` : ""}</div>
        ${(dr.sources || []).length ? `<div class="mt-6 border-t border-slate-100 pt-4 dark:border-white/[.06]"><div class="eyebrow mb-2">Sources</div><div class="flex flex-wrap gap-2">${dr.sources.map(s => { const u = safeUrl(s); let host = s; try { host = new URL(s).hostname.replace(/^www\./, ""); } catch (e) { /* not a URL */ } return u !== "#" ? `<a href="${esc(u)}" target="_blank" rel="noopener" class="pill pill-gray hover:text-brand-500">${ic("ext", "h-3 w-3")}${esc(host)}</a>` : `<span class="pill pill-gray">${esc(s)}</span>`; }).join("")}</div></div>` : ""}</div>` : ""}`
      : `<div class="card">${empty("book", "Playbook unavailable", "Restart the Sauti Studio service to load the playbook.")}</div>`}`;
};
AFTER.learn = () => {
  const dz = $("#dz");
  if (dz) {
    const on = e => { e.preventDefault(); dz.classList.add("!border-brand-500", "!bg-blue-50/60", "dark:!bg-brand-400/[.08]"); };
    const off = () => dz.classList.remove("!border-brand-500", "!bg-blue-50/60", "dark:!bg-brand-400/[.08]");
    dz.addEventListener("dragenter", on); dz.addEventListener("dragover", on); dz.addEventListener("dragleave", off);
    dz.addEventListener("drop", e => { e.preventDefault(); off(); addFiles(e.dataTransfer.files); });
  }
  drawPending();
  const st = $("#studyState"), ds = $("#designState");
  if ((st && st.textContent.includes("Studying")) || (ds && ds.textContent.includes("Researching"))) startJobs();
};
function setLearnTab(k) { learnTab = k; $$("[data-lt]").forEach(b => b.classList.toggle("on", b.dataset.lt === k)); $$("[data-lp]").forEach(p => p.classList.toggle("hidden", p.dataset.lp !== k)); }
const OK_EXT = /\.(png|jpe?g|webp|mp4|mov|m4v|webm)$/i;
function addFiles(fl) {
  const add = [...(fl || [])].filter(f => OK_EXT.test(f.name));
  if (fl && fl.length && !add.length) toast("Use PNG, JPG, WEBP, MP4 or MOV files.", "error");
  pendingFiles = pendingFiles.concat(add).slice(0, 20); drawPending();
}
function drawPending() {
  const el = $("#pendingList"), b = $("#upBtn"); if (!el) return;
  if (b) b.disabled = !pendingFiles.length;
  el.innerHTML = pendingFiles.length ? `<div class="flex flex-wrap gap-2">${pendingFiles.map((f, i) => `<span class="inline-flex max-w-full items-center gap-2 rounded-lg bg-slate-100 py-1 pl-2.5 pr-1 text-xs text-slate-700 dark:bg-white/[.06] dark:text-slate-200">${ic(/^video/.test(f.type) || /\.(mp4|mov|m4v|webm)$/i.test(f.name) ? "film" : "image", "h-3.5 w-3.5 text-slate-400")}<span class="max-w-[180px] truncate">${esc(f.name)}</span><span class="text-slate-400">${(f.size / 1048576).toFixed(1)} MB</span><button class="grid h-5 w-5 place-items-center rounded hover:bg-slate-200 dark:hover:bg-white/10" onclick="pendingFiles.splice(${i},1);drawPending()" aria-label="Remove">${ic("x", "h-3 w-3")}</button></span>`).join("")}</div>` : "";
}
async function uploadInsp(btn) {
  if (!pendingFiles.length) return;
  const fd = new FormData(); fd.append("brand", BR); fd.append("note", ($("#upNote") || {}).value || "");
  pendingFiles.forEach(f => fd.append("files", f, f.name));
  const r = await run(btn, () => api("/api/inspiration/upload", { method: "POST", form: fd }));
  if (r) { pendingFiles = []; toast(`Added ${r.added} item${r.added === 1 ? "" : "s"} to your library`, "success"); render(); }
}
async function addTikTok(btn) {
  const url = $("#ttUrl").value.trim(); if (!url) return toast("Paste a TikTok link first.", "error");
  const r = await run(btn, () => post("/api/inspiration/tiktok", { brand: BR, url, note: $("#ttNote").value }));
  if (r) { toast("TikTok added to your library", "success"); render(); }
}
async function addCreator(btn) {
  const name = $("#crName").value.trim(); if (!name) return toast("Type a creator name first.", "error");
  const r = await run(btn, () => post("/api/inspiration/creator", { brand: BR, name, note: $("#crNote").value }));
  if (r) { toast(name + " added — they'll be researched on the next study", "success"); render(); }
}
async function delInsp(id) { if (!await confirmDlg("Remove from library?", "The AI won't learn from this example any more.", "Remove")) return; await run(null, () => del(`/api/inspiration/${id}`), "Removed"); render(); }
async function study(btn) { const r = await run(btn, () => post(`/api/playbook/study?brand=${BR}`)); if (r) { toast("Studying started — this takes a few minutes. You can keep working.", "success"); await render(); startJobs(); } }
async function designResearch(btn) { const r = await run(btn, () => post("/api/playbook/design-research", { brand: BR, focus: ($("#drFocus") || {}).value || "" })); if (r) { toast("Design research started", "success"); await render(); startJobs(); } }
async function resetPlaybook() { if (!await confirmDlg("Reset playbook?", "Your learned playbook for this brand will be replaced by the built-in best practices. Your inspiration library stays.", "Reset")) return; const r = await run(null, () => post(`/api/playbook/reset?brand=${BR}`)); if (r) { toast("Playbook reset to defaults", "success"); render(); } }
let lastJobs = {};
function startJobs() {
  stopJobs();
  const brandAtStart = BR;
  jobTimer = setInterval(async () => {
    if (tab !== "learn" || BR !== brandAtStart) return stopJobs();
    try {
      const r = await api(`/api/playbook?brand=${BR}`), j = r.jobs || {};
      const st = $("#studyState"), ds = $("#designState");
      if (st) st.innerHTML = jobLine(j.study, "study"); if (ds) { ds.innerHTML = jobLine(j.design, "design"); ds.classList.toggle("hidden", !(j.design && j.design.state)); }
      const running = ["study", "design"].some(k => j[k] && j[k].state === "running");
      const finished = ["study", "design"].filter(k => lastJobs[k] === "running" && j[k] && j[k].state !== "running");
      lastJobs = { study: j.study && j.study.state, design: j.design && j.design.state };
      if (finished.length) {
        finished.forEach(k => { const s = j[k].state; s === "done" ? toast(k === "study" ? "Playbook updated from your inspiration" : "Design research finished — rules updated", "success") : toast(String(s), "error"); });
        if (!modalOpen()) render();
      }
      if (!running) stopJobs();
    } catch (e) { /* keep polling */ }
  }, 4000);
  lastJobs = { study: "running", design: "running" };
}
function stopJobs() { if (jobTimer) clearInterval(jobTimer); jobTimer = null; }

// COMMENT → DM
VIEWS.growth = async o => {
  const [r, d] = await Promise.all([api(`/api/rules?brand=${BR}`), api(`/api/dms?brand=${BR}`)]);
  const live = acc(o, "instagram").dm_automation;
  const dmTone = s => /sent/.test(s) ? "pill-green" : /fail|error/.test(s) ? "pill-red" : "pill-gray";
  return head("Comment → DM", "Like ManyChat: someone comments a keyword, gets your link in their DMs, plus a public reply.",
    live ? `<button class="btn btn-secondary" onclick="pollComments(this)" data-busy="Checking">${ic("refresh")}Check comments now</button>` : "")
    + (live ? "" : `<div class="mb-6 flex flex-col gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-400/20 dark:bg-amber-400/[.07] dark:text-amber-100 sm:flex-row sm:items-center">
        <span class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-amber-100 text-amber-600 dark:bg-amber-400/15 dark:text-amber-300">${ic("alert")}</span>
        <div class="flex-1 leading-relaxed"><b>Not active yet.</b> Automatic DMs only work with the <b>official Instagram connection</b>. Browser login is for posting only — automating DMs through the website gets accounts blocked.</div>
        <button class="btn btn-primary btn-sm shrink-0" onclick="go('brand')">Connect officially</button></div>`)
    + `<div class="grid gap-5 lg:grid-cols-5">
      <div class="card card-pad lg:col-span-2">${cardHead("plus", "New keyword", "Every post also gets its own keyword automatically (on the last slide and in the caption).")}
        <div class="space-y-4">${field("Keyword people comment", `<input id="kw" class="input font-mono uppercase" placeholder="NATAKA">`)}
        ${field("Link to send", `<input id="kl" class="input" placeholder="https://…" inputmode="url">`)}
        ${field("DM message", `<textarea id="kd" rows="3" class="input">Mambo! 🙌 Asante kwa ku-comment. Hii hapa link uliyoomba: {link}</textarea>`, "<span class='code'>{link}</span> becomes your tracked link.")}
        ${field("Public reply (optional)", `<input id="kp" class="input" placeholder="Nimekutumia DM 📩">`)}
        <button class="btn btn-primary w-full sm:w-auto" onclick="addRule(this)" data-busy="Saving">${ic("check")}Save keyword</button></div></div>
      <div class="card overflow-hidden lg:col-span-3"><div class="card-pad pb-0">${cardHead("zap", "Active keywords", "", `<span class="pill pill-gray">${r.length}</span>`)}</div>
        ${r.length ? `<div class="divide-y divide-slate-100 dark:divide-white/[.05]">${r.map(x => `<div class="flex items-center gap-4 px-5 py-3.5 sm:px-6"><span class="rounded-lg bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold tracking-wide text-sun dark:bg-white/10">${esc(x.keyword)}</span>
            <div class="min-w-0 flex-1"><div class="truncate text-[13px] text-slate-600 dark:text-slate-300">${esc(x.dm_text || "")}</div>${x.link_url ? `<div class="truncate text-xs text-slate-400">${esc(x.link_url)}</div>` : ""}</div>
            <div class="text-right"><div class="text-sm font-semibold tabular text-slate-900 dark:text-white">${num(x.hits || 0)}</div><div class="text-[11px] text-slate-400">DMs</div></div>
            <button class="btn btn-danger btn-icon btn-sm !h-8 !w-8" title="Remove" aria-label="Remove keyword" onclick="delRule(${x.id})">${ic("trash", "h-3.5 w-3.5")}</button></div>`).join("")}</div>`
          : empty("zap", "Only per-post keywords for now", "Add an always-on keyword like NATAKA or LINK on the left.")}</div></div>
    <div class="card mt-5 overflow-hidden"><div class="card-pad pb-4">${cardHead("inbox", "DM log", "Latest automatic replies.")}</div>
      ${d.length ? `<div class="overflow-x-auto"><table class="tbl"><thead><tr><th>User</th><th>Comment</th><th class="hidden sm:table-cell">Keyword</th><th>Status</th><th class="text-right">When</th></tr></thead><tbody>
        ${d.map(x => `<tr><td class="font-medium text-slate-900 dark:text-white">@${esc(x.username)}</td><td class="max-w-[280px]"><div class="line-clamp-2">${esc(x.text)}</div></td><td class="hidden sm:table-cell"><span class="code">${esc(x.keyword)}</span></td><td><span class="pill ${dmTone(x.status)}">${esc(x.status)}</span></td><td class="whitespace-nowrap text-right text-xs text-slate-400">${ago(x.created)}</td></tr>`).join("")}</tbody></table></div>`
        : empty("inbox", "No DMs yet", "When someone comments a keyword, the reply shows up here.")}</div>`;
};

// MONEY
VIEWS.money = async o => {
  const [l, leads] = await Promise.all([api(`/api/links?brand=${BR}`), api(`/api/leads?brand=${BR}`)]);
  const bio = (o.public_url ? o.public_url.replace(/\/$/, "") : location.origin) + "/bio/" + (B().slug || "");
  const offers = l.filter(x => x.kind === "offer");
  return head("Money &amp; Leads", "Offers, tracked links, your link-in-bio page and WhatsApp leads.",
    `<a class="btn btn-secondary" href="/api/leads.csv?brand=${BR}">${ic("download")}Export leads</a>`)
    + `<div class="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">${[["userPlus", "Leads", leads.length], ["click", "Link clicks", l.reduce((a, x) => a + (x.clicks || 0), 0)], ["wallet", "Offers", offers.length], ["link", "Tracked links", l.length]].map(([i, k, v]) => `<div class="card flex items-center gap-3 p-4"><span class="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-500 dark:bg-white/[.06] dark:text-slate-400">${ic(i)}</span><div><div class="text-xl font-semibold tabular text-slate-900 dark:text-white">${num(v)}</div><div class="text-xs text-slate-500 dark:text-slate-400">${k}</div></div></div>`).join("")}</div>
    <div class="grid gap-5 lg:grid-cols-2">
      <div class="card card-pad">${cardHead("wallet", "Add an offer or affiliate link", "The money agent adds the best-matching offer to DMs automatically, using the words in the name.")}
        <div class="space-y-4">${field("Offer name", `<input id="ol" class="input" placeholder="e.g. Kozi ya AI ChatGPT">`, "Include topic words so it matches the right posts.")}
        <div class="grid gap-4 sm:grid-cols-3"><div class="sm:col-span-2">${field("Link", `<input id="ou" class="input" placeholder="https://…" inputmode="url">`)}</div>${field("Price", `<input id="op" class="input" placeholder="TSh 20,000">`)}</div>
        <button class="btn btn-primary" onclick="addOffer(this)" data-busy="Adding">${ic("plus")}Add offer</button></div></div>
      <div class="card card-pad">${cardHead("link", "Link in bio", "Put this in your TikTok and Instagram bio. It shows your latest posts, offers and WhatsApp — and collects leads.")}
        <div class="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-1.5 pl-3.5 dark:border-white/10 dark:bg-white/[.03]"><span class="text-slate-400">${ic("globe")}</span><span class="min-w-0 flex-1 truncate font-mono text-[13px] text-slate-700 dark:text-slate-200">${esc(bio)}</span><button class="btn btn-secondary btn-sm" data-v="${esc(bio)}" onclick="copyText(this.dataset.v)">${ic("copy", "h-3.5 w-3.5")}Copy</button></div>
        ${o.public_url ? "" : `<p class="mt-3 flex gap-2 text-xs leading-relaxed text-amber-700 dark:text-amber-300">${ic("info", "mt-px h-3.5 w-3.5")}This link only works on this Mac until you set a Public URL in Settings.</p>`}
        <div class="mt-4 flex flex-wrap gap-2"><button class="btn btn-secondary btn-sm" onclick="bioPreview()">${ic("eye", "h-3.5 w-3.5")}Preview</button><a class="btn btn-ghost btn-sm" href="/bio/${esc(B().slug || "")}" target="_blank" rel="noopener">${ic("ext", "h-3.5 w-3.5")}Open in new tab</a></div></div></div>
    <div class="card mt-5 overflow-hidden"><div class="card-pad pb-4">${cardHead("userPlus", "Leads", "People who left their WhatsApp number on your bio page.", `<span class="pill pill-gray">${leads.length}</span>`)}</div>
      ${leads.length ? `<div class="overflow-x-auto"><table class="tbl"><thead><tr><th>Name</th><th>WhatsApp</th><th class="hidden sm:table-cell">Interest</th><th class="text-right">When</th></tr></thead><tbody>${leads.slice(0, 100).map(x => `<tr><td class="font-medium text-slate-900 dark:text-white">${esc(x.name)}</td><td><a class="inline-flex items-center gap-1.5 text-emerald-600 hover:underline dark:text-emerald-400" href="https://wa.me/${esc(String(x.phone || "").replace(/\D/g, ""))}" target="_blank" rel="noopener">${ic("msg", "h-3.5 w-3.5")}${esc(x.phone)}</a></td><td class="hidden sm:table-cell">${esc(x.interest)}</td><td class="whitespace-nowrap text-right text-xs text-slate-400">${ago(x.created)}</td></tr>`).join("")}</tbody></table></div>`
        : empty("userPlus", "No leads yet", "Share your bio link — new WhatsApp leads land here and can be exported to CSV.")}</div>
    <div class="card mt-5 overflow-hidden"><div class="card-pad pb-4">${cardHead("link", "Tracked links", "Every link the agents send is shortened and counted.")}</div>
      ${l.length ? `<div class="overflow-x-auto"><table class="tbl"><thead><tr><th>Name</th><th class="hidden md:table-cell">Type</th><th>Clicks</th><th class="hidden sm:table-cell">Short link</th><th></th></tr></thead><tbody>${l.map(x => `<tr><td class="max-w-[320px]"><div class="flex flex-wrap items-center gap-2 font-medium text-slate-900 dark:text-white">${esc(x.label)}${x.price ? `<span class="pill pill-sun">${esc(x.price)}</span>` : ""}</div><div class="truncate text-xs text-slate-400">${esc(x.url)}</div></td><td class="hidden md:table-cell"><span class="pill pill-gray">${esc(x.kind)}</span></td><td class="font-semibold tabular text-slate-900 dark:text-white">${num(x.clicks)}</td><td class="hidden sm:table-cell"><button class="code inline-flex items-center gap-1.5 hover:bg-slate-200 dark:hover:bg-white/10" data-v="${esc(x.short)}" onclick="copyText(this.dataset.v)" title="Copy">${esc(x.short)}${ic("copy", "h-3 w-3 opacity-60")}</button></td><td class="text-right"><button class="btn btn-danger btn-icon btn-sm !h-8 !w-8" aria-label="Remove link" title="Remove" data-v="${esc(x.code)}" onclick="delLink(this.dataset.v)">${ic("trash", "h-3.5 w-3.5")}</button></td></tr>`).join("")}</tbody></table></div>`
        : empty("link", "No links yet", "Add an offer above — or links appear here as the agents send DMs.")}</div>`;
};
function bioPreview() {
  const slug = B().slug || "";
  modal({ title: "Bio page preview", sub: "This is what your followers see.", size: "md", icon: "eye",
    body: `<div class="mx-auto w-full max-w-[380px] overflow-hidden rounded-[28px] border-[6px] border-slate-900 bg-slate-900 shadow-xl dark:border-black"><iframe src="/bio/${esc(slug)}" title="Bio page" class="block h-[600px] w-full bg-white"></iframe></div>`,
    foot: `<a class="btn btn-secondary" href="/bio/${esc(slug)}" target="_blank" rel="noopener">${ic("ext")}Open in new tab</a><button class="btn btn-primary" onclick="closeModal()">Done</button>` });
}

// BRAND & ACCOUNTS
VIEWS.brand = async o => {
  const b = B();
  if (!LANGS) LANGS = await opt(api("/api/languages")).catch(() => null);
  const langs = LANGS || [{ code: "sw", name: "Kiswahili (Tanzania)" }];
  const curLang = b.language || "sw";
  if (!PALS) PALS = await opt(api("/api/palettes")).catch(() => null);
  const pals = PALS && PALS.length ? PALS : null, curPal = b.palette || "brand";
  const energy = Math.min(0.9, Math.max(0.3, +b.voice_energy || 0.6));
  const inp =(k, ph = "", extra = "") => `<input id="b_${k}" class="input" value="${esc(b[k])}" placeholder="${esc(ph)}" ${extra}>`;
  const sel = (k, opts, onch = "") => `<select id="b_${k}" class="input" ${onch}>${opts.map(([v, t]) => `<option value="${esc(v)}" ${String(b[k]) === String(v) ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
  const connBox = (p, icon, tone, name) => {
    const a = acc(o, p);
    return `<div class="flex flex-col gap-3 rounded-xl border border-slate-200/80 p-4 dark:border-white/[.07] sm:flex-row sm:items-center">
      <div class="flex flex-1 items-center gap-3"><span class="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-white ${tone}">${ic(icon, "h-5 w-5")}</span>
      <div class="min-w-0"><div class="flex items-center gap-2 font-semibold text-slate-900 dark:text-white">${name}${a.connected ? `<span class="pill pill-green">${a.mode === "api" ? "Official" : "Browser"}</span>` : ""}</div>
      <div class="truncate text-[13px] text-slate-500 dark:text-slate-400">${a.connected ? `Connected${a.username ? " as " + esc(a.username) : ""}` : "Not connected"}</div></div></div>
      <div class="flex gap-2">${a.connected ? `<button class="btn btn-secondary btn-sm" onclick="disconnect('${p}')">${ic("logout", "h-3.5 w-3.5")}Disconnect</button>`
        : `<button class="btn btn-primary btn-sm" onclick="connect(this,'${p}','browser')" data-busy="Opening">${ic("login", "h-3.5 w-3.5")}Log in</button><button class="btn btn-secondary btn-sm" onclick="connect(this,'${p}','api')" data-busy="Starting">${ic("shield", "h-3.5 w-3.5")}Official connect</button>`}</div></div>`;
  };
  const color = (k, l) => `<div><label class="label">${l}</label><div class="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-1.5 shadow-sm dark:border-white/10 dark:bg-white/[.03]"><input type="color" id="b_${k}" value="${esc(/^#[0-9a-f]{6}$/i.test(b[k] || "") ? b[k] : "#0a3d91")}" class="h-8 w-10 shrink-0" oninput="this.nextElementSibling.value=this.value;livePreview()"><input class="w-full min-w-0 bg-transparent font-mono text-[13px] uppercase text-slate-700 outline-none dark:text-slate-200" value="${esc(b[k] || "")}" maxlength="7" aria-label="${l} hex" oninput="if(/^#[0-9a-f]{6}$/i.test(this.value)){this.previousElementSibling.value=this.value;livePreview()}"></div></div>`;
  const style = (name, opts) => `<div class="grid grid-cols-3 gap-2">${opts.map(([v, t, sw]) => `<label class="cursor-pointer"><input type="radio" name="b_${name}" value="${v}" class="peer sr-only" ${String(b[name] || opts[0][0]) === v ? "checked" : ""} onchange="livePreview()">
      <span class="block rounded-xl border border-slate-200 p-2 text-center text-xs font-medium text-slate-600 transition peer-checked:border-brand-500 peer-checked:bg-blue-50/60 peer-checked:text-slate-900 peer-checked:ring-2 peer-checked:ring-brand-500/15 hover:border-slate-300 dark:border-white/10 dark:text-slate-300 dark:peer-checked:border-brand-400 dark:peer-checked:bg-brand-400/10 dark:peer-checked:text-white"><span class="mb-1.5 block h-8 rounded-md ${sw}"></span>${t}</span></label>`).join("")}</div>`;
  return head("Brand &amp; Accounts", `How ${esc(b.name)} looks, sounds, and where it posts.`, `<button class="btn btn-primary" onclick="saveBrand(this)" data-busy="Saving">${ic("check")}Save changes</button>`)
    + `<div class="grid gap-5 lg:grid-cols-2">
      <div class="card card-pad">${cardHead("link", "Accounts", "Where this brand posts.")}
        <div class="space-y-3">${connBox("instagram", "ig", "bg-gradient-to-br from-amber-400 via-pink-500 to-purple-600", "Instagram")}${connBox("tiktok", "music", "bg-slate-900 dark:bg-black dark:ring-1 dark:ring-white/10", "TikTok")}</div>
        <div class="mt-4 grid gap-3 text-[13px] leading-relaxed text-slate-500 dark:text-slate-400 sm:grid-cols-2"><div class="rounded-xl bg-slate-50 p-3 dark:bg-white/[.03]"><b class="text-slate-700 dark:text-slate-200">Log in</b> opens a Chrome window. Log in normally — the studio remembers it and posts for you.</div><div class="rounded-xl bg-slate-50 p-3 dark:bg-white/[.03]"><b class="text-slate-700 dark:text-slate-200">Official connect</b> uses the platform's approval screen. Required for auto-DMs; needs developer keys in Settings.</div></div></div>
      <div class="card card-pad">${cardHead("calendar", "Posting", "When and how often the autopilot posts.")}
        <div class="space-y-4">${field("When a post is ready", sel("approval", [["auto", "Post automatically at the next slot"], ["review", "Wait for my approval"]]))}
          <div class="grid gap-4 sm:grid-cols-3">${field("Posts per day", inp("posts_per_day", "3", 'inputmode="numeric"'))}<div class="sm:col-span-2">${field("Posting hours (24h)", inp("post_hours", "9,13,19"), "Comma-separated, e.g. 9,13,19")}</div></div>
          ${field("Autopilot for this brand", sel("active", [["1", "On — find, create and post"], ["0", "Off"]]))}</div></div>
      <div class="card card-pad">${cardHead("user", "Identity", "What the AI knows about this brand.")}
        <div class="space-y-4"><div class="grid gap-4 sm:grid-cols-2">${field("Brand name", inp("name"))}${field("Handle", inp("handle", "@yourname"))}</div>
          ${field("Niche (what you post about)", `<textarea id="b_niche" rows="2" class="input">${esc(b.niche)}</textarea>`)}
          ${field("Audience", inp("audience", "young Tanzanians and East Africans"))}
          <div class="grid gap-4 sm:grid-cols-2">${field("Content language", `<select id="b_language" class="input" onchange="loadVoices();livePreview()">${langs.map(x => `<option value="${esc(x.code)}" ${x.code === curLang ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select>`, LANGS ? "Writing and voice-over use this language." : "Restart the studio service to load all languages.")}
          ${field("WhatsApp number", inp("whatsapp", "2557…", 'inputmode="tel"'), "Shown on your bio page.")}</div>
          ${field("Focus topics <span class='font-normal text-slate-400'>· one per line</span>", `<textarea id="b_focus" rows="3" class="input" placeholder="AI replacing jobs&#10;AI agents replacing software">${esc(b.focus || "")}</textarea>`, "The scout hunts the most-discussed debates on these themes, e.g. AI replacing jobs, AI agents replacing software. Leave empty to use the built-in debate list.")}
          ${field("Extra news feeds (optional)", `<textarea id="b_feeds" rows="2" class="input font-mono text-[12.5px]" placeholder="One RSS link per line">${esc(b.feeds)}</textarea>`)}</div></div>
      <div class="card card-pad">${cardHead("palette", "Look", "Colours, styles and logo for carousels and videos.")}
        <div class="space-y-4">${pals ? `<div><label class="label">Palette</label><div class="grid grid-cols-2 gap-2">${pals.map(pl => { const dots = pl.id === "brand" ? [b.primary_color, b.dark_color, b.accent_color] : [pl.primary, pl.dark, pl.accent]; return `<label class="cursor-pointer"><input type="radio" name="b_palette" value="${esc(pl.id)}" class="peer sr-only" ${pl.id === curPal ? "checked" : ""} onchange="paletteChanged()">
            <span class="flex items-center gap-2.5 rounded-xl border border-slate-200 p-2.5 text-[13px] font-medium text-slate-600 transition hover:border-slate-300 peer-checked:border-brand-500 peer-checked:bg-blue-50/60 peer-checked:text-slate-900 peer-checked:ring-2 peer-checked:ring-brand-500/15 dark:border-white/10 dark:text-slate-300 dark:peer-checked:border-brand-400 dark:peer-checked:bg-brand-400/10 dark:peer-checked:text-white"><span class="flex shrink-0 -space-x-1.5">${dots.map(c => `<span class="h-5 w-5 rounded-full ring-2 ring-white dark:ring-ink-900" style="background:${esc(/^#[0-9a-f]{3,8}$/i.test(c || "") ? c : "#94a3b8")}"></span>`).join("")}</span><span class="min-w-0 truncate">${esc(pl.name || pl.id)}</span></span></label>`; }).join("")}</div></div>` : ""}
          <div id="customColors" class="grid grid-cols-1 gap-3 sm:grid-cols-3 ${pals && curPal !== "brand" ? "hidden" : ""}">${color("primary_color", "Main")}${color("dark_color", "Dark")}${color("accent_color", "Accent")}</div>
          <div><label class="label">Carousel style</label>${style("carousel_style", [["bold", "Bold gradient", "bg-gradient-to-br from-brand to-navy"], ["clean", "Clean light", "bg-slate-100 ring-1 ring-inset ring-slate-200 dark:bg-slate-200"], ["news", "News dark", "bg-slate-900 ring-1 ring-inset ring-white/10"]])}</div>
          <div><label class="label">Video style</label>${style("video_style", [["kinetic", "Kinetic", "bg-gradient-to-r from-sun via-amber-400 to-brand"], ["news", "News studio", "bg-gradient-to-b from-red-600 to-slate-900"]])}</div>
          <div><label class="label">Logo</label><div class="flex items-center gap-3">${b.logo_url ? `<img src="${esc(b.logo_url)}" alt="" class="h-12 w-12 rounded-xl object-cover ring-1 ring-slate-200 dark:ring-white/10">` : `<span class="grid h-12 w-12 place-items-center rounded-xl border border-dashed border-slate-300 text-slate-400 dark:border-white/15">${ic("image")}</span>`}
            <label class="btn btn-secondary btn-sm cursor-pointer">${ic("upload", "h-3.5 w-3.5")}${b.logo_url ? "Replace logo" : "Upload logo"}<input type="file" id="logo" accept="image/png,image/jpeg,image/webp" class="sr-only" onchange="uploadLogo(this)"></label><span class="text-xs text-slate-400">PNG or JPG</span></div></div></div></div>
      <div class="card card-pad lg:col-span-2">${cardHead("megaphone", "Voice", "How the voice-over sounds in every video.")}
        <div class="grid gap-6 lg:grid-cols-2">
          <div class="space-y-5">
            ${field("Voice", `<div class="flex gap-2"><select id="b_voice" class="input min-w-0 flex-1" data-cur="${esc(b.voice || "")}"><option value="${esc(b.voice || "")}">${b.voice ? esc(b.voice) : "Loading voices…"}</option></select><button class="btn btn-secondary shrink-0" onclick="previewVoice(this)" data-busy="Warming up" title="Preview voice">${ic("play", "h-3.5 w-3.5")}Preview</button></div><div id="voiceAudio"></div>`, "Options depend on the content language.")}
            <div><div class="mb-1.5 flex items-center justify-between"><label class="label !mb-0" for="b_voice_energy">Energy</label><span id="energyVal" class="code tabular">${energy.toFixed(2)}</span></div>
              <input type="range" id="b_voice_energy" min="0.3" max="0.9" step="0.05" value="${energy}" class="w-full cursor-pointer accent-brand-500" oninput="document.getElementById('energyVal').textContent=(+this.value).toFixed(2)">
              <div class="mt-1 flex justify-between text-xs text-slate-400"><span>Calm</span><span>Hype</span></div></div>
          </div>
          <div class="rounded-xl border border-slate-200/80 bg-slate-50/60 p-4 dark:border-white/[.07] dark:bg-white/[.02]" id="cloneBox">
            <div class="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">${ic("user", "h-4 w-4 text-slate-400")}Clone my voice</div>
            ${b.voice_ref ? `<div class="mt-3 flex flex-wrap items-center gap-3 rounded-lg bg-emerald-50 px-3 py-2.5 text-sm text-emerald-800 dark:bg-emerald-400/10 dark:text-emerald-200">${ic("checkCircle", "h-4 w-4")}<span class="flex-1 font-medium">Your voice is active</span><button class="btn btn-secondary btn-sm" onclick="removeVoiceSample(this)" data-busy="Removing">${ic("trash", "h-3.5 w-3.5")}Remove</button></div>`
              : `<p class="mt-1.5 text-[13px] leading-relaxed text-slate-500 dark:text-slate-400">Upload or record 10–30 seconds of clear speech. The ★ Human voice will then sound like you.</p>
              <div class="mt-3 flex flex-wrap gap-2"><label class="btn btn-secondary btn-sm cursor-pointer">${ic("upload", "h-3.5 w-3.5")}Upload audio<input type="file" accept="audio/*" class="sr-only" onchange="uploadVoiceSample(this.files[0], this.parentElement)"></label>
              <button id="recBtn" class="btn btn-secondary btn-sm" onclick="toggleRecord(this)">${ic("msg", "h-3.5 w-3.5")}Record in browser</button></div><div id="recState" class="mt-2 text-xs text-slate-500 dark:text-slate-400"></div>`}
            <p class="mt-3 flex gap-1.5 text-xs leading-relaxed text-slate-400">${ic("shield", "mt-px h-3.5 w-3.5")}Only upload your own voice or one you have permission to use.</p></div>
        </div></div>
    </div>
    <div class="card card-pad mt-5">${cardHead("eye", "Live preview", "Updates as you change colours and styles. Click a slide to enlarge.", `<button class="btn btn-primary btn-sm" onclick="saveBrand(this)" data-busy="Saving">${ic("check", "h-3.5 w-3.5")}Save look</button>`)}
      <div id="prev" class="flex gap-3 overflow-x-auto pb-1 no-scrollbar">${[0, 1, 2].map(() => `<div class="skel h-64 w-52 shrink-0 !rounded-xl"></div>`).join("")}</div></div>
    ${brands.length > 1 ? `<div class="mt-5 flex flex-col gap-3 rounded-2xl border border-red-200 bg-red-50/40 p-5 dark:border-red-400/20 dark:bg-red-400/[.04] sm:flex-row sm:items-center"><div class="flex-1"><div class="font-semibold text-red-700 dark:text-red-300">Delete this brand</div><div class="text-[13px] text-red-600/80 dark:text-red-300/70">Removes ${esc(b.name)} and its connected accounts. This can't be undone.</div></div><button class="btn btn-danger-solid btn-sm" onclick="delBrand()">${ic("trash", "h-3.5 w-3.5")}Delete brand</button></div>` : ""}`;
};
AFTER.brand = () => { livePreview(true); loadVoices(); };
let voiceSeq = 0;
async function loadVoices() {
  const sel = $("#b_voice"), lang = ($("#b_language") || {}).value || "sw"; if (!sel) return;
  const seq = ++voiceSeq, cur = sel.value || sel.dataset.cur || "";
  const v = await opt(api(`/api/voices?lang=${encodeURIComponent(lang)}`)).catch(() => null);
  if (seq !== voiceSeq || !$("#b_voice")) return;
  if (!v || !v.length) { sel.innerHTML = `<option value="${esc(cur)}">${cur ? esc(cur) : "Default voice"}</option>`; return; }
  sel.innerHTML = v.map(x => `<option value="${esc(x.id)}" ${x.id === cur ? "selected" : ""}>${esc(x.name)}</option>`).join("");
  if (!v.some(x => x.id === cur)) sel.value = v[0].id;
}
async function previewVoice(btn) {
  const body = { language: ($("#b_language") || {}).value, voice: ($("#b_voice") || {}).value };
  const box = $("#voiceAudio"); if (box) box.innerHTML = `<p class="hint flex items-center gap-1.5">${spin("h-3 w-3")}Warming up the voice model… the first preview can take 30–90 s.</p>`;
  const r = await run(btn, () => post(`/api/brands/${BR}/voice-preview`, body));
  const el = $("#voiceAudio"); if (!el) return;
  if (!r || !r.url) { el.innerHTML = ""; return; }
  el.innerHTML = `<audio controls autoplay src="${esc(safeUrl(r.url))}" class="mt-2 h-10 w-full"></audio>`;
}
function paletteChanged() { const r = $('input[name="b_palette"]:checked'); const cc = $("#customColors"); if (cc) cc.classList.toggle("hidden", !!r && r.value !== "brand"); livePreview(); }
async function uploadVoiceSample(file, btn) {
  if (!file) return;
  const fd = new FormData(); fd.append("file", file, file.name || "voice.webm");
  const st = $("#recState"); if (st) st.innerHTML = `<span class="inline-flex items-center gap-1.5">${spin("h-3 w-3")}Uploading and cleaning your sample…</span>`;
  const r = await run(null, () => api(`/api/brands/${BR}/voice-sample`, { method: "POST", form: fd }));
  if (r) { toast("Your voice is active — previews and new videos use it.", "success"); render(); }
  else if ($("#recState")) $("#recState").textContent = "";
}
async function removeVoiceSample(btn) { if (!await confirmDlg("Remove your cloned voice?", "Videos go back to the built-in voice.", "Remove")) return; const r = await run(null, () => del(`/api/brands/${BR}/voice-sample`)); if (r) { toast("Cloned voice removed", "success"); render(); } }
let REC = null;
async function toggleRecord(btn) {
  if (REC) { REC.stop(); return; }
  if (!navigator.mediaDevices || !window.MediaRecorder) return toast("Recording isn't supported in this browser — upload a file instead.", "error");
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch (e) { return toast("Microphone access was blocked.", "error"); }
  const chunks = [], mr = new MediaRecorder(stream), t0 = Date.now();
  REC = mr;
  const tick = setInterval(() => { const s = Math.round((Date.now() - t0) / 1000); const st = $("#recState"); if (st) st.innerHTML = `<span class="inline-flex items-center gap-1.5 font-medium text-red-600 dark:text-red-400"><span class="h-2 w-2 animate-pulse rounded-full bg-red-500"></span>Recording ${s}s / 30s — speak naturally</span>`; if (s >= 30) mr.stop(); }, 250);
  mr.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
  mr.onstop = () => {
    clearInterval(tick); stream.getTracks().forEach(t => t.stop()); REC = null;
    const secs = (Date.now() - t0) / 1000, b = $("#recBtn"); if (b) b.innerHTML = ic("msg", "h-3.5 w-3.5") + "Record in browser";
    if (secs < 8) { const st = $("#recState"); if (st) st.textContent = "Too short — record at least 10 seconds."; return; }
    uploadVoiceSample(new File([new Blob(chunks, { type: mr.mimeType || "audio/webm" })], "voice.webm", { type: mr.mimeType || "audio/webm" }));
  };
  mr.start(); btn.innerHTML = `<span class="h-2 w-2 rounded-full bg-red-500"></span>Stop recording`;
}

// SETTINGS
VIEWS.settings = async () => {
  const s = await api("/api/settings");
  const f = (k, l, ph = "", type = "text", hint = "") => field(l, `<input data-k="${k}" type="${type}" class="input ${type === "password" ? "font-mono" : ""}" value="${esc(s[k])}" placeholder="${esc(ph)}" autocomplete="off" spellcheck="false">`, hint);
  const redirect = (l, v) => { const ok = /^https?:/.test(v || ""); return `<div class="rounded-xl bg-slate-50 p-3 dark:bg-white/[.03]"><div class="mb-1.5 text-xs font-medium text-slate-500 dark:text-slate-400">${l}</div><div class="flex items-center gap-2"><code class="min-w-0 flex-1 truncate font-mono text-[12.5px] ${ok ? "text-slate-800 dark:text-slate-200" : "text-amber-600 dark:text-amber-300"}">${esc(v)}</code>${ok ? `<button class="btn btn-ghost btn-sm btn-icon !h-7 !w-7" data-v="${esc(v)}" onclick="copyText(this.dataset.v)" title="Copy" aria-label="Copy">${ic("copy", "h-3.5 w-3.5")}</button>` : ""}</div></div>`; };
  return head("Settings", "Shared by all brands.", `<button class="btn btn-secondary" onclick="runChecks(this)" data-busy="Testing">${ic("shield")}Test everything</button><button class="btn btn-primary" onclick="saveSettings(this)" data-busy="Saving">${ic("check")}Save</button>`)
    + `<div class="grid gap-5 lg:grid-cols-2">
      <div class="space-y-5"><div class="card card-pad">${cardHead("globe", "Public URL", "Optional. Needed for tracked links, the bio page on phones, official Instagram posting and official connect.")}
        <div class="space-y-4">${f("PUBLIC_BASE_URL", "Public URL", "https://yourname.ngrok-free.app", "text", `Free option: <span class="code">ngrok http --url=YOURNAME.ngrok-free.app 8800</span>`)}</div></div>
        <div class="card card-pad">${cardHead("refresh", "Trend scout", "How often the agents look for new topics.")}${f("SCOUT_EVERY_MIN", "Look for trends every (minutes)", "180", "number", "Minimum 30 minutes.")}</div>
        <div class="card card-pad">${cardHead("image", "Stock photos", "The Visual Hunter uses free Wikimedia photos, icons and logos out of the box.")}${f("PEXELS_API_KEY", "Pexels API key (free, optional — adds pro stock photos)", "Paste your key", "password", `Get one free at <span class="code">pexels.com/api</span>.`)}</div>
        <div class="card card-pad" id="chkCard">${cardHead("shield", "System check", "Brain, video engine, accounts and public URL.", `<button class="btn btn-secondary btn-sm" onclick="runChecks(this)" data-busy="Testing">Run</button>`)}<div id="chk">${empty("shield", "Not tested yet", "Press “Test everything” to check that every part of the studio works.")}</div></div></div>
      <div class="card card-pad self-start">${cardHead("key", "Developer apps", "For Official connect. Set up once by the owner.")}
        <div class="space-y-4"><div class="eyebrow">Meta · Instagram</div>${f("META_APP_ID", "App ID")}${f("META_APP_SECRET", "App Secret", "", "password")}${redirect("Redirect URL to paste in Meta", s.redirects && s.redirects.instagram)}
        <div class="h-px bg-slate-100 dark:bg-white/[.06]"></div><div class="eyebrow">TikTok</div>${f("TIKTOK_CLIENT_KEY", "Client Key")}${f("TIKTOK_CLIENT_SECRET", "Client Secret", "", "password")}${redirect("Redirect URL to paste in TikTok", s.redirects && s.redirects.tiktok)}</div></div>
    </div>`;
};

// ACTIVITY
VIEWS.activity = async () => {
  const all = await api(`/api/logs?brand=${BR}`);
  const l = activityFilter === "issues" ? all.filter(x => x.level === "error" || x.level === "warn") : all;
  const agentTone = a => ["pill-blue", "pill-violet", "pill-green", "pill-amber", "pill-orange", "pill-gray"][[...String(a)].reduce((h, c) => h + c.charCodeAt(0), 0) % 6];
  const dayKey = t => { const d = new Date(t * 1000), td = new Date(); const y = new Date(); y.setDate(td.getDate() - 1); return d.toDateString() === td.toDateString() ? "Today" : d.toDateString() === y.toDateString() ? "Yesterday" : d.toLocaleDateString([], { weekday: "long", day: "numeric", month: "short" }); };
  let lastDay = "", out = "";
  l.forEach(x => {
    const k = dayKey(x.t); if (k !== lastDay) { out += `<li class="px-5 pb-2 pt-5 sm:px-6"><span class="eyebrow">${k}</span></li>`; lastDay = k; }
    const lv = x.level === "error" ? ["bg-red-500", "text-red-700 dark:text-red-300"] : x.level === "warn" ? ["bg-amber-500", "text-amber-800 dark:text-amber-200"] : ["bg-slate-300 dark:bg-slate-600", "text-slate-700 dark:text-slate-300"];
    out += `<li class="relative flex gap-4 px-5 py-2.5 sm:px-6"><div class="relative flex w-3 justify-center"><span class="absolute bottom-[-10px] top-[18px] w-px bg-slate-200 dark:bg-white/[.07]"></span><span class="relative mt-1.5 h-2.5 w-2.5 rounded-full ring-4 ring-white dark:ring-ink-900 ${lv[0]}"></span></div>
      <div class="flex min-w-0 flex-1 flex-col gap-1 sm:flex-row sm:items-start sm:gap-3"><span class="pill ${agentTone(x.agent)} shrink-0 self-start">${esc(x.agent)}</span><span class="min-w-0 flex-1 break-words text-[13.5px] leading-relaxed ${lv[1]}">${esc(x.msg)}</span><time class="shrink-0 whitespace-nowrap text-xs text-slate-400 tabular" title="${esc(new Date(x.t * 1000).toLocaleString())}">${hhmm(x.t)} · ${ago(x.t)}</time></div></li>`;
  });
  const nIss = all.filter(x => x.level === "error" || x.level === "warn").length;
  return head("Activity", "What the agents are doing, live.", `<div class="seg"><button class="seg-btn ${activityFilter === "all" ? "on" : ""}" onclick="activityFilter='all';render()">All</button><button class="seg-btn ${activityFilter === "issues" ? "on" : ""}" onclick="activityFilter='issues';render()">Warnings &amp; errors${nIss ? `<span class="rounded-md bg-amber-100 px-1.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-400/15 dark:text-amber-200">${nIss}</span>` : ""}</button></div>`)
    + `<div class="card overflow-hidden">${l.length ? `<ul class="pb-4">${out}</ul>` : empty("activity", activityFilter === "issues" ? "No warnings or errors" : "No activity yet", activityFilter === "issues" ? "Everything is running smoothly." : "Agent actions appear here as they happen.")}</div>`;
};

// ───────────────────────── actions ─────────────────────────
function copyText(t) {
  const done = () => toast("Copied to clipboard", "success");
  try { navigator.clipboard.writeText(t).then(done, () => fallbackCopy(t)); } catch (e) { fallbackCopy(t); }
}
function fallbackCopy(t) { const a = document.createElement("textarea"); a.value = t; document.body.appendChild(a); a.select(); try { document.execCommand("copy"); toast("Copied to clipboard", "success"); } catch (e) { toast(t); } a.remove(); }
async function produce(btn, id) { const r = await run(btn, () => post(`/api/topics/${id}/produce`)); if (r) { toast("Agents started: research → writing → design → voice → video (3–6 min)", "success"); render(); } }
async function skipTopic(btn, id) { const r = await run(btn, () => post(`/api/topics/${id}/skip`)); if (r) render(); }
async function scan(btn) { const r = await run(btn, () => post(`/api/scout?brand=${BR}`)); if (r) toast("Scanning trends… new topics appear in about a minute.", "success"); }
async function customTopic(btn) {
  const el = $("#ct"), t = el ? el.value.trim() : ""; if (!t) { el && el.focus(); return toast("Type a topic first.", "error"); }
  const body = { title: t, angle: ($("#ca") || {}).value || "", brand: BR }; if ($("#clang")) body.language = $("#clang").value;
  const r = await run(btn, () => post("/api/topics/custom", body));
  if (r) { toast("Started! It'll show up in Posts → In progress in a few minutes.", "success"); el.value = ""; if ($("#ca")) $("#ca").value = ""; render(); }
}
async function pub(btn, id) { if (!await confirmDlg("Post this now?", "It will be published to the connected accounts right away.", "Post now", false)) return; const r = await run(null, () => post(`/api/content/${id}/publish`)); if (r) { toast("Posting… follow progress in Activity.", "success"); setTimeout(render, 1500); } }
async function approve(btn, id) { const r = await run(btn, () => post(`/api/content/${id}/approve`)); if (r) { toast("Approved and scheduled", "success"); render(); } }
async function unschedule(btn, id) { const r = await run(btn, () => post(`/api/content/${id}/unschedule`)); if (r) { toast("Moved back to review", "success"); render(); } }
async function delPost(id) { if (!await confirmDlg("Delete this post?", "The post and its media files will be removed permanently.", "Delete")) return; const r = await run(null, () => del(`/api/content/${id}`)); if (r) { toast("Post deleted", "success"); render(); } }
function resched(id, ts) {
  const local = d => { const x = new Date(d); x.setMinutes(x.getMinutes() - x.getTimezoneOffset()); return x.toISOString().slice(0, 16); };
  const base = (ts || Date.now() / 1000 + 3600) * 1000;
  const at = (dDays, h) => { const d = new Date(); d.setDate(d.getDate() + dDays); d.setHours(h, 0, 0, 0); return d; };
  const quick = [["In 1 hour", new Date(Date.now() + 3600e3)], ["Today 19:00", at(0, 19)], ["Tomorrow 09:00", at(1, 9)], ["Tomorrow 13:00", at(1, 13)]].filter(([, d]) => d > new Date());
  const p = POSTS.find(x => x.id == id), title = p ? ((p.plan || {}).title_sw || p.topic || "") : "";
  modal({ title: "Reschedule post", sub: esc(title), icon: "calendar", size: "sm",
    body: `${field("Post at", `<input type="datetime-local" id="rs" class="input" value="${local(base)}">`)}
      <div class="mt-4 flex flex-wrap gap-2">${quick.map(([l, d]) => `<button class="rounded-full border border-slate-200 px-3 py-1 text-xs font-medium text-slate-600 transition hover:border-brand-500/40 hover:text-brand-500 dark:border-white/10 dark:text-slate-300" data-v="${local(d)}" onclick="document.getElementById('rs').value=this.dataset.v">${l}</button>`).join("")}</div>`,
    foot: `<button class="btn btn-secondary" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="doResched(this,${id})" data-busy="Saving">${ic("check")}Save</button>` });
}
async function doResched(btn, id) { const v = $("#rs").value; if (!v) return; const t = new Date(v).getTime() / 1000; const r = await run(btn, () => post(`/api/content/${id}/schedule`, { at: t })); if (r) { closeModal(); toast("Rescheduled for " + when(t), "success"); render(); } }
function revisePost(id) {
  modal({ title: "Ask AI to change this post", sub: "Say what to change. The writer rewrites it, then the design, voice and video are made again.", icon: "wand", size: "md",
    body: `<textarea id="fb" rows="5" class="input" placeholder="e.g. Make it funnier and shorter, add a tip about M-Pesa, use the keyword NATAKA"></textarea>
      <div class="mt-3 flex flex-wrap gap-2">${["Make the hook stronger", "Shorter slides", "More Tanzanian examples", "Add a warning about scams"].map(s => `<button class="rounded-full border border-slate-200 px-3 py-1 text-xs text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 dark:border-white/10 dark:text-slate-300 dark:hover:bg-white/[.05]" data-v="${s}" onclick="const t=document.getElementById('fb');t.value=(t.value?t.value.trim()+'. ':'')+this.dataset.v">${s}</button>`).join("")}</div>`,
    foot: `<button class="btn btn-secondary" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="doRevise(this,${id})" data-busy="Sending">${ic("wand")}Rewrite</button>` });
}
async function doRevise(btn, id) { const fb = $("#fb").value.trim(); if (!fb) return toast("Tell the AI what to change.", "error"); const r = await run(btn, () => post(`/api/content/${id}/revise`, { feedback: fb })); if (r) { closeModal(); toast("Rewriting… about 3–5 minutes", "success"); postFilter = "working"; render(); } }

// edit modal
const lines = v => Array.isArray(v) ? v.map(x => typeof x === "string" ? x : JSON.stringify(x)).join("\n") : (v ?? "");
let EDIT = null; // draft of the post being edited: {id, plan, caption, keyword, touched}
function editPost(id) {
  const x = POSTS.find(p => p.id == id); if (!x || !x.plan) return;
  EDIT = { id: x.id, plan: JSON.parse(JSON.stringify(x.plan)), caption: x.caption, keyword: x.keyword, touched: false };
  drawEdit();
}
const mediaUrl = m => m ? (m.url || m.media_url || "") : "";
function visBox(target, i, s) {
  const m = s.media, u = mediaUrl(m), photo = m && m.kind === "photo";
  const kindLbl = m ? ({ photo: "Photo", icon: "Icon", logo: "Logo" }[m.kind] || "Picture") : "No picture";
  return `<div id="vis-${target}-${i}" class="mb-3 flex flex-wrap items-center gap-3 rounded-xl bg-white p-2 pr-3 ring-1 ring-slate-200/80 dark:bg-white/[.03] dark:ring-white/[.07]">
    <button type="button" onclick="openPicker('${target}',${i})" title="Change image" class="grid h-14 w-14 shrink-0 place-items-center overflow-hidden rounded-lg transition hover:opacity-80 ${m && !photo ? "bg-white ring-1 ring-slate-200" : "bg-slate-100 dark:bg-white/[.06]"}">${u ? `<img src="${esc(u)}" alt="" class="h-full w-full ${photo ? "object-cover" : "object-contain p-1.5"}">` : (s.emoji ? `<span class="text-2xl">${esc(s.emoji)}</span>` : ic("image", "h-5 w-5 text-slate-400"))}</button>
    <div class="min-w-0 flex-1"><div class="text-[13px] font-medium text-slate-800 dark:text-slate-100">${kindLbl}</div><div class="truncate text-[11.5px] text-slate-400">${m ? esc([m.source, m.license, m.credit].filter(Boolean).join(" · ")) : "Uses the emoji"}</div></div>
    <div class="flex gap-1.5"><button type="button" class="btn btn-secondary btn-sm" onclick="openPicker('${target}',${i})">${ic("image", "h-3.5 w-3.5")}Change image</button>${m ? `<button type="button" class="btn btn-ghost btn-sm" onclick="removeVisual(this,'${target}',${i})" data-busy="Removing">Remove</button>` : ""}</div></div>`;
}
function drawEdit() {
  if (!EDIT) return;
  const id = EDIT.id, x = EDIT, p = EDIT.plan, slides = p.slides || [], scenes = p.scenes || [];
  const ta = (attr, v, rows = 2, ph = "") => `<textarea ${attr} rows="${rows}" class="input" placeholder="${esc(ph)}">${esc(v)}</textarea>`;
  const slideEd = (s, i) => {
    const has = v => Array.isArray(v) ? v.length > 0 : !!(v && String(v).trim());
    const isCmp = s.type === "compare" || has(s.left) || has(s.right) || has(s.left_title) || has(s.right_title);
    const showItems = ["list", "steps", "warning", "checklist"].includes(s.type) || has(s.items);
    const showStat = s.type === "stat" || s.type === "number" || has(s.stat);
    return `<div class="rounded-xl border border-slate-200/80 bg-slate-50/50 p-4 dark:border-white/[.07] dark:bg-white/[.02]">
      <div class="mb-3 flex items-center gap-2"><span class="grid h-6 w-6 place-items-center rounded-md bg-navy text-[11px] font-bold text-white tabular dark:bg-white/10">${i + 1}</span>${s.type || s.visual ? `<span class="pill pill-gray">${esc(s.type || s.visual)}</span>` : ""}</div>
      ${visBox("slide", i, s)}
      <div class="grid gap-3 ${showStat ? "sm:grid-cols-[1fr_84px_120px]" : "sm:grid-cols-[1fr_84px]"}"><div><label class="label">Heading</label><input data-sh="${i}" class="input" value="${esc(s.heading)}"></div><div><label class="label">Emoji</label><input data-se="${i}" class="input text-center" value="${esc(s.emoji)}"></div>${showStat ? `<div><label class="label">Stat</label><input data-ss="${i}" class="input" value="${esc(s.stat)}" placeholder="e.g. 59%"></div>` : ""}</div>
      <div class="mt-3"><label class="label">Body</label>${ta(`data-sb="${i}"`, s.body, 2)}</div>
      ${showItems ? `<div class="mt-3"><label class="label">Items <span class="font-normal text-slate-400">· one per line</span></label>${ta(`data-si="${i}"`, lines(s.items), 3)}</div>` : ""}
      ${isCmp ? `<div class="mt-3 grid gap-3 sm:grid-cols-2"><div class="space-y-2"><label class="label">Left title</label><input data-slt="${i}" class="input" value="${esc(s.left_title)}">${ta(`data-sl="${i}"`, lines(s.left), 3, "One per line")}</div><div class="space-y-2"><label class="label">Right title</label><input data-srt="${i}" class="input" value="${esc(s.right_title)}">${ta(`data-sr="${i}"`, lines(s.right), 3, "One per line")}</div></div>` : ""}</div>`;
  };
  const sceneEd = (s, i) => `<div class="rounded-xl border border-slate-200/80 bg-slate-50/50 p-4 dark:border-white/[.07] dark:bg-white/[.02]"><div class="mb-3 flex items-center gap-2"><span class="grid h-6 w-6 place-items-center rounded-md bg-brand text-[11px] font-bold text-white tabular">${i + 1}</span>${s.emoji ? `<span>${esc(s.emoji)}</span>` : ""}${s.animation ? `<span class="pill pill-gray">${esc(s.animation)}</span>` : ""}</div>
    ${visBox("scene", i, s)}
    <div class="space-y-3"><div><label class="label">On-screen text</label><input data-vo="${i}" class="input" value="${esc(s.on_screen)}"></div><div><label class="label">Voice-over</label>${ta(`data-vv="${i}"`, s.voiceover, 2)}</div></div></div>`;
  const sec = (t, sub = "") => `<div class="mb-3 mt-8 flex items-baseline justify-between border-b border-slate-100 pb-2 first:mt-0 dark:border-white/[.06]"><h3 class="text-sm font-semibold text-slate-900 dark:text-white">${t}</h3>${sub ? `<span class="text-xs text-slate-400">${sub}</span>` : ""}</div>`;
  modal({ title: `Edit post #${id}`, sub: "Changes re-render the carousel, voice and video (2–4 min).", icon: "pencil", size: "xl",
    body: sec("Basics") + `<div class="space-y-4"><div class="grid gap-4 sm:grid-cols-[1fr_180px]"><div><label class="label">Title</label><input id="e_title" class="input" value="${esc(p.title_sw)}"></div><div><label class="label">Comment keyword</label><input id="e_kw" class="input font-mono uppercase" value="${esc(x.keyword)}"></div></div><div><label class="label">Hook</label><input id="e_hook" class="input" value="${esc(p.hook_sw)}"></div></div>`
      + (slides.length ? sec("Carousel slides", `${slides.length} slides`) + `<div class="space-y-3">${slides.map(slideEd).join("")}</div>` : "")
      + (scenes.length ? sec("Video scenes", `${scenes.length} scenes`) + `<div class="space-y-3">${scenes.map(sceneEd).join("")}</div>` : "")
      + sec("Caption &amp; DM") + `<div class="space-y-4"><div><label class="label">Caption</label>${ta('id="e_cap"', x.caption, 7)}</div><div><label class="label">DM message</label>${ta('id="e_dm"', p.dm_text_sw, 2)}<p class="hint"><span class="code">{link}</span> becomes the tracked link.</p></div><div><label class="label">Link to send</label><input id="e_url" class="input" value="${esc(p.resource_url)}" inputmode="url"></div></div>`,
    foot: `<button class="btn btn-secondary" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="saveEdit(this,${id})" data-busy="Saving">${ic("check")}Save &amp; re-render</button>`,
    onClose: () => { const t = EDIT && EDIT.touched; EDIT = null; if (t) render(); } });
}
// read the form into the EDIT draft (keeps unknown fields + media objects untouched)
function captureEdit() {
  if (!EDIT || !$("#e_title")) return;
  const p = EDIT.plan, v = s => { const e = $(s); return e ? e.value : undefined; };
  const setIf = (o, k, val, list = false) => { if (val === undefined) return; if (list) { const arr = val.split("\n").map(s => s.trim()).filter(Boolean); if (k in o || arr.length) o[k] = arr; } else if (k in o || val !== "") o[k] = val; };
  (p.slides || []).forEach((s, i) => {
    setIf(s, "heading", v(`[data-sh="${i}"]`)); setIf(s, "body", v(`[data-sb="${i}"]`)); setIf(s, "emoji", v(`[data-se="${i}"]`)); setIf(s, "stat", v(`[data-ss="${i}"]`));
    setIf(s, "items", v(`[data-si="${i}"]`), true); setIf(s, "left_title", v(`[data-slt="${i}"]`)); setIf(s, "right_title", v(`[data-srt="${i}"]`));
    const L = v(`[data-sl="${i}"]`), R = v(`[data-sr="${i}"]`);
    if (L !== undefined) setIf(s, "left", L, Array.isArray(s.left) || !("left" in s) ? true : false);
    if (R !== undefined) setIf(s, "right", R, Array.isArray(s.right) || !("right" in s) ? true : false);
  });
  (p.scenes || []).forEach((s, i) => { setIf(s, "on_screen", v(`[data-vo="${i}"]`)); setIf(s, "voiceover", v(`[data-vv="${i}"]`)); });
  [["title_sw", "#e_title"], ["hook_sw", "#e_hook"], ["dm_text_sw", "#e_dm"], ["resource_url", "#e_url"]].forEach(([k, s]) => { const val = v(s); if (val !== undefined) p[k] = val; });
  EDIT.caption = v("#e_cap"); EDIT.keyword = v("#e_kw");
}
async function saveEdit(btn, id) {
  if (!EDIT) return;
  captureEdit();
  const p = EDIT.plan;
  const body = { title_sw: p.title_sw, hook_sw: p.hook_sw, caption: EDIT.caption, keyword: EDIT.keyword, dm_text_sw: p.dm_text_sw, resource_url: p.resource_url };
  if (p.slides) body.slides = p.slides; if (p.scenes) body.scenes = p.scenes;
  const r = await run(btn, () => api(`/api/content/${id}`, { method: "PUT", body }));
  if (r) { EDIT = null; closeModal(); toast("Saved — re-rendering media…", "success"); postFilter = "working"; render(); }
}

// Visual Hunter: image picker
let PK = null, pkSeq = 0;
const seqOf = t => t === "slide" ? EDIT.plan.slides : EDIT.plan.scenes;
function openPicker(target, i) {
  if (!EDIT) return;
  captureEdit();
  const s = seqOf(target)[i] || {};
  PK = { target, index: i, kind: (s.media && s.media.kind) || "photo", q: ((target === "slide" ? s.heading : s.on_screen) || EDIT.plan.title_sw || "").trim(), results: [], busy: false };
  modal({ title: `Choose a picture · ${target} ${i + 1}`, sub: "Free photos, icons and brand logos. Licenses and credits are tracked for you.", icon: "image", size: "xl",
    onClose: () => { if (PK) { const t = PK.target, ix = PK.index; PK = null; drawEdit(); scrollVis(t, ix); } },
    body: `<div class="flex flex-col gap-3 sm:flex-row sm:items-center"><div class="seg shrink-0">${[["photo", "image", "Photos"], ["icon", "sparkles", "Icons"], ["logo", "shield", "Logos"]].map(([k, ii, l]) => `<button type="button" class="seg-btn ${PK.kind === k ? "on" : ""}" data-pk="${k}" onclick="pkKind('${k}')">${ic(ii, "h-3.5 w-3.5")}${l}</button>`).join("")}</div>
      <form class="flex flex-1 gap-2" onsubmit="event.preventDefault();pkSearch()"><input id="pkQ" class="input flex-1" value="${esc(PK.q)}" placeholder="Search pictures…" autocomplete="off"><button class="btn btn-primary">${ic("search")}<span class="hidden sm:inline">Search</span></button></form></div>
      <div id="pkRes" class="mt-5"></div>`,
    foot: `<button class="btn btn-secondary" onclick="closeModal()">${ic("chevL")}Back to editing</button>` });
  pkSearch();
}
function scrollVis(t, i) { setTimeout(() => { const el = $(`#vis-${t}-${i}`); if (el) el.scrollIntoView({ block: "center" }); }, 40); }
function pkKind(k) { if (!PK || PK.busy) return; PK.kind = k; $$("[data-pk]").forEach(b => b.classList.toggle("on", b.dataset.pk === k)); pkSearch(); }
async function pkSearch() {
  if (!PK) return;
  const q = (($("#pkQ") || {}).value || "").trim(), box = $("#pkRes"); PK.q = q;
  if (!q) { box.innerHTML = empty("search", "Type what you want to show", "e.g. “hacker laptop”, “M-Pesa”, “OpenAI”."); return; }
  const seq = ++pkSeq, photo = PK.kind === "photo";
  box.innerHTML = `<div class="grid gap-3 ${photo ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-3 sm:grid-cols-5"}">${[...Array(photo ? 6 : 10)].map(() => `<div class="skel ${photo ? "aspect-[4/3]" : "aspect-square"} !rounded-xl"></div>`).join("")}</div>`;
  let res;
  try { res = await api(`/api/visuals/search?q=${encodeURIComponent(q)}&kind=${PK.kind}`); }
  catch (e) { if (seq === pkSeq && $("#pkRes")) $("#pkRes").innerHTML = empty("alert", "Search failed", esc(e.message)); return; }
  if (seq !== pkSeq || !PK || !$("#pkRes")) return;
  PK.results = Array.isArray(res) ? res : [];
  const ov = `<div data-ov class="absolute inset-0 hidden place-items-center bg-white/70 backdrop-blur-[1px] dark:bg-black/60">${spin("h-6 w-6 text-brand-500")}</div>`;
  const tile = (r, i) => {
    if (photo) {
      const w = +r.width || 0, h = +r.height || 0, short = Math.min(w, h), tier = short >= 2160 ? "4K" : short >= 1080 ? "HD" : "";
      return `<button type="button" onclick="pkPick(${i})" data-pki="${i}" class="group relative overflow-hidden rounded-xl bg-white text-left ring-1 ring-slate-200 transition hover:shadow-lift hover:ring-2 hover:ring-brand-500 dark:bg-white/[.03] dark:ring-white/10">
        <div class="aspect-[4/3] overflow-hidden bg-slate-100 dark:bg-white/5"><img loading="lazy" src="${esc(safeUrl(r.thumb || r.url))}" alt="${esc(r.title || "")}" class="h-full w-full object-cover transition duration-300 group-hover:scale-[1.04]"></div>
        ${w ? `<span class="absolute left-2 top-2 rounded-md bg-black/65 px-1.5 py-0.5 text-[10.5px] font-semibold text-white tabular backdrop-blur">${w}×${h}${tier ? ` · <span class="${tier === "4K" ? "text-sun" : ""}">${tier}</span>` : ""}</span>` : ""}
        <div class="p-2.5"><div class="flex flex-wrap gap-1">${r.license ? `<span class="pill pill-green max-w-full truncate">${esc(r.license)}</span>` : ""}</div><div class="mt-1.5 truncate text-[11.5px] text-slate-500 dark:text-slate-400">${esc([r.source, r.credit].filter(Boolean).join(" · "))}</div></div>${ov}</button>`;
    }
    return `<button type="button" onclick="pkPick(${i})" data-pki="${i}" title="${esc([r.id, r.license].filter(Boolean).join(" · "))}" class="group relative overflow-hidden rounded-xl bg-slate-50 p-2 text-center ring-1 ring-slate-200 transition hover:ring-2 hover:ring-brand-500 dark:bg-white/[.03] dark:ring-white/10">
      <div class="grid aspect-square place-items-center rounded-lg bg-white p-3"><img loading="lazy" src="${esc(safeUrl(r.thumb))}" alt="" class="h-full max-h-16 w-full object-contain transition group-hover:scale-110"></div>
      <div class="mt-1.5 truncate text-[10.5px] text-slate-500 dark:text-slate-400">${esc(String(r.id || "").split(":").pop())}</div>${ov}</button>`;
  };
  $("#pkRes").innerHTML = PK.results.length
    ? `<div class="grid gap-3 ${photo ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-3 sm:grid-cols-5"}">${PK.results.map(tile).join("")}</div><p class="mt-4 text-xs text-slate-400">Click a picture to use it. The post re-renders in the background.</p>`
    : empty("search", "No results", "Try a shorter or English search, or switch between Photos, Icons and Logos.");
}
async function pkPick(i) {
  if (!PK || PK.busy || !EDIT) return;
  const cand = PK.results[i]; if (!cand) return;
  PK.busy = true;
  const tileEl = $(`[data-pki="${i}"]`), grid = $("#pkRes");
  if (tileEl) { const o = tileEl.querySelector("[data-ov]"); if (o) { o.classList.remove("hidden"); o.classList.add("grid"); } }
  if (grid) grid.classList.add("pointer-events-none");
  const { target, index, kind } = PK;
  const r = await run(null, () => post(`/api/content/${EDIT.id}/visual`, { target, index, kind, candidate: cand }));
  if (!r) { PK.busy = false; if (grid && grid.isConnected) grid.classList.remove("pointer-events-none"); if (tileEl && tileEl.isConnected) { const o = tileEl.querySelector("[data-ov]"); if (o) { o.classList.add("hidden"); o.classList.remove("grid"); } } return; }
  let fresh = null;
  try { const all = await api(`/api/content?brand=${BR}`); POSTS = all; const fp = all.find(x => x.id === EDIT.id); fresh = fp && fp.plan && (target === "slide" ? fp.plan.slides : fp.plan.scenes)[index]; } catch (e) { /* fall back below */ }
  const item = seqOf(target)[index];
  item.media = (fresh && fresh.media) ? Object.assign({}, fresh.media, { url: mediaUrl(fresh.media) || r.media_url }) : { kind, url: r.media_url, source: cand.source, license: cand.license, credit: cand.credit, id: cand.id };
  EDIT.touched = true; PK = null;
  toast("Picture updated — the post re-renders in the background.", "success");
  drawEdit(); scrollVis(target, index);
}
async function removeVisual(btn, target, i) {
  if (!EDIT) return;
  captureEdit();
  const r = await run(btn, () => post(`/api/content/${EDIT.id}/visual`, { target, index: i, kind: "none" }));
  if (!r || !EDIT) return;
  delete seqOf(target)[i].media; EDIT.touched = true;
  toast("Picture removed — the emoji is used instead.", "success");
  drawEdit(); scrollVis(target, i);
}
async function autoVisuals(btn, id) { const r = await run(btn, () => post(`/api/content/${id}/visuals/auto`)); if (r) { toast("Visual Hunter started — new photos, icons and logos in 2–4 min.", "success"); postFilter = "working"; render(); } }

// comment → dm / money actions
async function addRule(btn) { if (!$("#kw").value.trim()) return toast("Type a keyword first.", "error"); const r = await run(btn, () => post("/api/rules", { brand: BR, keyword: $("#kw").value, link: $("#kl").value, dm_text: $("#kd").value, public_reply: $("#kp").value })); if (r) { toast("Keyword saved", "success"); render(); } }
async function delRule(id) { if (!await confirmDlg("Remove keyword?", "People who comment it will no longer get a DM.", "Remove")) return; const r = await run(null, () => del(`/api/rules/${id}`)); if (r) render(); }
async function pollComments(btn) { const r = await run(btn, () => post(`/api/growth/poll?brand=${BR}`)); if (r) { toast("Checking comments…", "info"); setTimeout(render, 4000); } }
async function addOffer(btn) { if (!$("#ou").value.trim()) return toast("Add the offer link.", "error"); const r = await run(btn, () => post("/api/links", { brand: BR, label: $("#ol").value, url: $("#ou").value, price: $("#op").value, kind: "offer" })); if (r) { toast("Offer added", "success"); render(); } }
async function delLink(code) { if (!await confirmDlg("Remove link?", "Its click count will be lost and the short link stops working.", "Remove")) return; const r = await run(null, () => del(`/api/links/${encodeURIComponent(code)}`)); if (r) render(); }

// brand actions
const BF = ["name", "handle", "niche", "audience", "language", "voice", "voice_energy", "focus", "palette","whatsapp", "feeds", "primary_color", "dark_color", "accent_color", "carousel_style", "video_style", "posts_per_day", "post_hours", "approval", "active"];
function brandForm() {
  const b = {};
  BF.forEach(k => { const el = $("#b_" + k); if (el) b[k] = el.value; else { const r = $(`input[name="b_${k}"]:checked`); if (r) b[k] = r.value; } });
  if (b.language && !LANGS) delete b.language; // server without language support
  if (b.voice_energy !== undefined) b.voice_energy = +b.voice_energy;
  return b;
}
async function saveBrand(btn) { const r = await run(btn, () => api(`/api/brands/${BR}`, { method: "PUT", body: brandForm() })); if (r) { toast("Brand saved", "success"); render(); } }
async function delBrand() { if (!await confirmDlg(`Delete ${esc(B().name)}?`, "This brand and its connected accounts will be removed. Posts already published stay on Instagram/TikTok.", "Delete brand")) return; const r = await run(null, () => del(`/api/brands/${BR}`)); if (r) { BR = (brands.find(b => b.id != BR) || {}).id || 1; LS.set("brand", BR); toast("Brand deleted", "success"); render({ skeleton: true }); } }
let pvTimer, pvSeq = 0;
function livePreview(now) {
  clearTimeout(pvTimer);
  pvTimer = setTimeout(async () => {
    const el = $("#prev"); if (!el) return; const seq = ++pvSeq;
    el.style.opacity = ".55";
    try {
      const r = await post(`/api/brands/${BR}/preview`, brandForm()); if (seq !== pvSeq || !$("#prev")) return;
      GAL.prev = r.slides || [];
      el.innerHTML = GAL.prev.map((s, i) => `<button onclick="lb('prev',${i})" class="group shrink-0 overflow-hidden rounded-xl ring-1 ring-slate-200 dark:ring-white/10"><img src="${esc(s)}" alt="Preview slide ${i + 1}" class="h-64 w-auto transition duration-300 group-hover:scale-[1.03]"></button>`).join("");
    } catch (e) { if ($("#prev")) el.innerHTML = `<div class="text-sm text-slate-500">Preview unavailable: ${esc(e.message)}</div>`; }
    el.style.opacity = "";
  }, now === true ? 0 : 450);
}
async function uploadLogo(inp) { const f = inp.files[0]; if (!f) return; const fd = new FormData(); fd.append("file", f); const r = await run(null, () => api(`/api/brands/${BR}/logo`, { method: "POST", form: fd })); if (r) { toast("Logo saved", "success"); render(); } }
function newBrand() {
  $("#brandMenu") && $("#brandMenu").classList.add("hidden"); closeDrawer();
  modal({ title: "Add a brand", sub: "Each brand has its own accounts, look, niche and autopilot.", icon: "plus", size: "md",
    body: `<div class="space-y-4">${field("Brand name", `<input id="nb_name" class="input" placeholder="e.g. Pesa Smart" autofocus>`)}${field("Handle", `<input id="nb_handle" class="input" placeholder="@pesasmart">`)}
      ${field("Niche", `<input id="nb_niche" class="input" placeholder="personal finance, M-Pesa, saving, side hustles">`)}${field("Audience", `<input id="nb_aud" class="input" value="young Tanzanians and East Africans">`)}</div>`,
    foot: `<button class="btn btn-secondary" onclick="closeModal()">Cancel</button><button class="btn btn-primary" onclick="createBrand(this)" data-busy="Creating">${ic("plus")}Create brand</button>` });
}
async function createBrand(btn) {
  if (!$("#nb_name").value.trim()) return toast("Give the brand a name.", "error");
  const r = await run(btn, () => post("/api/brands", { name: $("#nb_name").value, handle: $("#nb_handle").value, niche: $("#nb_niche").value, audience: $("#nb_aud").value }));
  if (r) { closeModal(); BR = r.id; LS.set("brand", BR); toast("Brand created", "success"); go("brand"); }
}
let connTimer = null;
async function connect(btn, p, mode) {
  const name = p === "instagram" ? "Instagram" : "TikTok";
  let r;
  try { if (btn) { btn.disabled = true; } r = await post(`/api/brands/${BR}/connect/${p}`, { mode }); }
  catch (e) {
    if (btn && btn.isConnected) btn.disabled = false;
    return modal({ title: "Official connect isn't set up yet", icon: "key", size: "md", body: `<p class="text-sm leading-relaxed text-slate-600 dark:text-slate-300">${esc(e.message)}</p><p class="mt-3 text-sm leading-relaxed text-slate-500 dark:text-slate-400">Use <b>Log in</b> instead to start posting right away, or add your developer app keys in Settings.</p>`,
      foot: `<button class="btn btn-secondary" onclick="closeModal()">Close</button><button class="btn btn-primary" onclick="closeModal();go('settings')">Open Settings</button>` });
  }
  if (btn && btn.isConnected) btn.disabled = false;
  if (r.url) {
    window.open(r.url, "_blank");
    return modal({ title: "Finish in the new tab", icon: "ext", size: "sm", body: `<p class="text-sm leading-relaxed text-slate-600 dark:text-slate-300">Approve access on ${name}, then come back here.</p>`, foot: `<button class="btn btn-primary" onclick="closeModal();render()">I'm done</button>` });
  }
  modal({ title: `Log in to ${name}`, icon: "login", size: "sm", onClose: () => { clearInterval(connTimer); connTimer = null; },
    body: `<p class="text-sm leading-relaxed text-slate-600 dark:text-slate-300">A Chrome window opened. Log in the normal way, including any 2-step code. It closes by itself once you're in.</p>
      <div id="cst" class="mt-4 flex items-center gap-2.5 rounded-xl bg-slate-50 px-3.5 py-3 text-sm text-slate-600 dark:bg-white/[.04] dark:text-slate-300">${spin()}Waiting for login…</div>`,
    foot: `<button class="btn btn-secondary" onclick="closeModal()">Close</button>` });
  clearInterval(connTimer);
  connTimer = setInterval(async () => {
    try {
      const s = await api(`/api/brands/${BR}/connect/${p}/status`);
      if (s.state === "done") { clearInterval(connTimer); connTimer = null; closeModal(); toast(name + " connected", "success"); render(); }
      else if (s.state && s.state.startsWith("error")) { clearInterval(connTimer); connTimer = null; const el = $("#cst"); if (el) { el.className = "mt-4 flex items-start gap-2.5 rounded-xl bg-red-50 px-3.5 py-3 text-sm text-red-700 dark:bg-red-400/10 dark:text-red-300"; el.innerHTML = ic("alert", "mt-0.5 h-4 w-4") + `<span class="break-words">${esc(s.state)}</span>`; } }
    } catch (e) { /* keep polling */ }
  }, 2500);
}
async function disconnect(p) { if (!await confirmDlg(`Disconnect ${p === "instagram" ? "Instagram" : "TikTok"}?`, "The studio will stop posting to this account until you connect it again.", "Disconnect")) return; const r = await run(null, () => post(`/api/brands/${BR}/disconnect/${p}`)); if (r) { toast("Disconnected", "success"); render(); } }

// settings actions
async function saveSettings(btn) { const b = {}; $$("[data-k]").forEach(i => { b[i.dataset.k] = i.value; }); const r = await run(btn, () => post("/api/settings", b)); if (r) { toast("Settings saved", "success"); render(); } }
async function runChecks(btn) {
  const box = $("#chk"); if (!box) return;
  $("#chkCard") && $("#chkCard").scrollIntoView({ behavior: "smooth", block: "nearest" });
  box.innerHTML = `<div class="mb-3 flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">${spin()}Testing… the brain check takes about 15 seconds.</div>${[...Array(5)].map(() => `<div class="flex items-center gap-3 py-2.5"><div class="skel h-5 w-5 !rounded-full"></div><div class="skel h-4 w-28"></div><div class="skel ml-auto h-4 w-40"></div></div>`).join("")}`;
  const r = await run(btn, () => api(`/api/checks?brand=${BR}`));
  if (!r || !$("#chk")) { if ($("#chk")) $("#chk").innerHTML = empty("alert", "Test failed", "The studio engine didn't answer."); return; }
  const ent = Object.entries(r), okN = ent.filter(([, v]) => String(v).startsWith("ok")).length;
  $("#chk").innerHTML = `<div class="mb-2 flex items-center justify-between text-sm"><span class="font-medium text-slate-700 dark:text-slate-200">${okN} of ${ent.length} passing</span><span class="text-xs text-slate-400">just now</span></div><div class="mb-3 h-1.5 overflow-hidden rounded-full bg-slate-100 dark:bg-white/[.06]"><div class="h-full rounded-full bg-emerald-500" style="width:${ent.length ? okN / ent.length * 100 : 0}%"></div></div>
    <ul class="divide-y divide-slate-100 dark:divide-white/[.06]">${ent.map(([k, v]) => { v = String(v); const ok = v.startsWith("ok"), neutral = /^not (connected|set)/.test(v); return `<li class="flex items-start gap-3 py-3"><span class="mt-px ${ok ? "text-emerald-500" : neutral ? "text-slate-400" : "text-amber-500"}">${ic(ok ? "checkCircle" : neutral ? "info" : "alert", "h-[18px] w-[18px]")}</span><div class="min-w-0 flex-1"><div class="text-sm font-medium text-slate-900 dark:text-white">${esc(k)}</div><div class="break-words text-[13px] text-slate-500 dark:text-slate-400">${esc(v)}</div></div></li>`; }).join("")}</ul>`;
}

// ───────────────────────── global events ─────────────────────────
document.addEventListener("toggle", e => {
  const d = e.target; if (!d || !d.dataset || !d.dataset.research || !d.open) return;
  const box = d.querySelector("[data-r]"); if (!box || box.dataset.loaded) return; box.dataset.loaded = "1";
  api(`/api/content/${d.dataset.research}/research`).then(t => { box.textContent = (typeof t === "string" ? t : JSON.stringify(t, null, 2)) || "No research notes saved for this post."; })
    .catch(err => { box.textContent = "Couldn't load research: " + err.message; delete box.dataset.loaded; });
}, true);
document.addEventListener("keydown", e => {
  if (lbOpen()) { if (e.key === "Escape") closeLB(); else if (e.key === "ArrowLeft") lbStep(-1); else if (e.key === "ArrowRight") lbStep(1); return; }
  if (e.key === "Escape") { if (modalOpen()) closeModal(); else if (drawerOpen()) closeDrawer(); else { const m = $("#brandMenu"); if (m) m.classList.add("hidden"); } }
});
window.addEventListener("hashchange", () => { const t = location.hash.slice(1); if (t && t !== tab && VIEWS[t]) go(t); });
window.addEventListener("resize", () => { if (window.innerWidth >= 1024) $("#scrim").classList.add("hidden"); });

// auto refresh — never while the user is in the middle of something
setInterval(() => {
  if (!["home", "posts", "activity", "calendar"].includes(tab) || document.hidden) return;
  if (modalOpen() || lbOpen() || drawerOpen()) return;
  if ($$("video,audio").some(v => !v.paused && !v.ended)) return;
  const a = document.activeElement; if (a && a.matches && a.matches("input,textarea,select,[contenteditable]")) return;
  if ($$("details").some(d => d.open) || $$("[data-expanded='true']").length) return;
  const m = $("#brandMenu"); if (m && !m.classList.contains("hidden")) return;
  render();
}, 15000);

if (!VIEWS[tab]) tab = "home";
applyTheme();
render({ skeleton: true });

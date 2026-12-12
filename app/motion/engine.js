/* Sauti motion engine: builds one paused GSAP timeline from scene data; Python seeks it frame by frame. */
(function () {
  const $ = (h) => { const t = document.createElement("template"); t.innerHTML = h.trim(); return t.content.firstChild; };
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const TL = gsap.timeline({ paused: true });
  const W = 1080, H = 1920;

  function textWidth(el) { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect().width; }
  function words(text, cls) {
    return String(text || "").split(/\s+/).filter(Boolean)
      .map((w) => `<span class="w ${cls || ""}">${esc(w)}</span>`).join(" ");
  }
  function markKey(el) { // highlight the most important word: number, or longest word
    const ws = [...el.querySelectorAll(".w")]; if (!ws.length) return;
    let k = ws.find((w) => /\d/.test(w.textContent)) || ws.slice().sort((a, b) => b.textContent.length - a.textContent.length)[0];
    k.classList.add("hl");
  }
  function fitHead(el, max, maxH) { // shrink until it fits: height, width (no cut-off words) and above the caption zone
    let s = max; el.style.fontSize = s + "px";
    const top = parseFloat(el.style.top) || 0;
    if (top > 0) maxH = Math.min(maxH, 1250 - top);
    const lim = el.clientWidth * 0.9;
    const tooWide = () => [...el.querySelectorAll(".w")].some((w) => w.getBoundingClientRect().width > lim) ||
      [...el.querySelectorAll(".ln")].some((l) => { const r = document.createRange(); r.selectNodeContents(l); return r.getBoundingClientRect().width > lim; }) ||
      el.scrollWidth > el.clientWidth + 2;
    while ((el.scrollHeight > maxH || tooWide()) && s > 44) { s -= 4; el.style.fontSize = s + "px"; }
  }

  // ---------- background: drifting colour blobs + film grain ----------
  function background(D) {
    const bg = document.getElementById("bg");
    const cols = [D.theme.accent, D.theme.primary, "#7c3aed", D.theme.primary];
    cols.forEach((c, i) => {
      const b = $(`<div class="blob" style="width:${700 + i * 120}px;height:${700 + i * 120}px;background:${c};left:${-200 + rnd() * 700}px;top:${-200 + rnd() * 1600}px;opacity:${i === 0 ? .28 : .5}"></div>`);
      bg.appendChild(b);
      TL.to(b, { x: (rnd() - .5) * 700, y: (rnd() - .5) * 900, scale: 0.8 + rnd() * 0.6, duration: D.total, ease: "sine.inOut" }, 0);
    });
    const g = document.getElementById("grain"), cx = g.getContext("2d"), img = cx.createImageData(g.width, g.height);
    for (let i = 0; i < img.data.length; i += 4) { const v = rnd() * 255; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = 255; }
    cx.putImageData(img, 0, 0);
    const steps = Math.ceil(D.total * 12);
    for (let i = 0; i < steps; i++) TL.set(g, { x: Math.round((rnd() - .5) * 200), y: Math.round((rnd() - .5) * 200) }, i / 12);
  }

  // ---------- scene builders (return root el; add tweens relative to t0) ----------
  function photoLayer(sc, el, t0, dur, strong) {
    const ph = $(`<div class="photo" style="background-image:url('${sc.media}')"></div>`);
    el.appendChild(ph); el.appendChild($(`<div class="vign"></div>`));
    const dir = rnd() > .5 ? 1 : -1;
    TL.fromTo(ph, { scale: strong ? 1.35 : 1.18, x: 40 * dir }, { scale: 1.04, x: -40 * dir, duration: dur + .6, ease: strong ? "expo.out" : "none" }, t0 - .3);
    if (sc.credit) el.appendChild($(`<div class="credit">Picha: ${esc(sc.credit)}</div>`));
  }

  function hook(sc, el, t0, dur, D) {
    if (sc.media && sc.mkind === "photo") photoLayer(sc, el, t0, dur, true);
    if (sc.media && sc.mkind === "video") brollLayer(sc, el, t0, dur);
    const kick = $(`<div style="position:absolute;left:0;right:0;top:470px;text-align:center"><span class="kicker"><i class="dot"></i>${esc(D.kicker || "SIKIA HII")}</span></div>`);
    const h = $(`<div class="head" style="top:600px">${words(sc.on_screen)}</div>`);
    el.appendChild(kick); el.appendChild(h); fitHead(h, 150, 640); markKey(h);
    const bar = $(`<div class="bar" style="left:330px;width:420px;top:${600 + h.scrollHeight + 40}px;transform-origin:left"></div>`);
    el.appendChild(bar);
    const fl = $(`<div class="flash"></div>`); el.appendChild(fl);
    const ws = h.querySelectorAll(".w");
    TL.fromTo(ws, { scale: 1.1, opacity: .9, filter: "blur(2px)" }, { scale: 1, opacity: 1, filter: "blur(0px)", duration: .25, stagger: .03, ease: "power3.out" }, t0);
    TL.fromTo(kick, { y: -60, opacity: 0 }, { y: 0, opacity: 1, duration: .35, ease: "back.out(2)" }, t0 + .1);
    TL.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: .4, ease: "power3.out" }, t0 + .3 + ws.length * .06);
    if (D.style !== "clean") TL.fromTo(fl, { opacity: .35 }, { opacity: 0, duration: .2, ease: "power2.out" }, t0);
    // camera shake on impact
    for (let i = 0; i < 6; i++) TL.to(el, { x: (rnd() - .5) * 26, y: (rnd() - .5) * 26, duration: .04 }, t0 + .05 + i * .04);
    TL.to(el, { x: 0, y: 0, duration: .06 }, t0 + .3);
    TL.fromTo(h, { scale: 1 }, { scale: 1.04, duration: dur, ease: "none" }, t0 + .3);
  }

  function photo(sc, el, t0, dur) {
    photoLayer(sc, el, t0, dur, false);
    const g = $(`<div class="glass" style="top:820px"><div class="head" style="position:static">${words(sc.on_screen)}</div></div>`);
    el.appendChild(g); const h = g.querySelector(".head"); fitHead(h, 100, 290); markKey(h);
    TL.fromTo(g, { y: 140, opacity: 0 }, { y: 0, opacity: 1, duration: .55, ease: "expo.out" }, t0 + .1);
    TL.fromTo(h.querySelectorAll(".w"), { y: 50, opacity: 0 }, { y: 0, opacity: 1, duration: .4, stagger: .05, ease: "power3.out" }, t0 + .2);
  }

  function icon(sc, el, t0, dur) {
    const wrap = $(`<div class="iconwrap"><div class="glow"></div>
      <svg class="ring" viewBox="0 0 500 500"><circle cx="250" cy="250" r="235" fill="none" stroke="rgba(255,255,255,.35)" stroke-width="5" stroke-dasharray="14 22"/></svg>
      ${sc.media ? `<img class="icon" src="${sc.media}">` : `<div class="emoji">${esc(sc.emoji || "✨")}</div>`}</div>`);
    el.appendChild(wrap);
    for (let i = 0; i < 14; i++) {
      const s = 8 + rnd() * 16, p = $(`<div class="particle" style="width:${s}px;height:${s}px;left:${540 - s / 2}px;top:${700 - s / 2}px;opacity:0"></div>`);
      el.appendChild(p); const a = Math.PI + rnd() * Math.PI, r = 280 + rnd() * 200;  // upper half only: never over the headline
      TL.fromTo(p, { x: 0, y: 0, opacity: 0 }, { x: Math.cos(a) * r, y: Math.sin(a) * r, opacity: .9, duration: .8, ease: "expo.out" }, t0 + .1);
      TL.to(p, { y: `-=${60 + rnd() * 120}`, opacity: 0, duration: dur, ease: "sine.in" }, t0 + .9);
    }
    const h = $(`<div class="head" style="top:990px">${words(sc.on_screen)}</div>`); el.appendChild(h); fitHead(h, 112, 260); markKey(h);
    const ic = wrap.querySelector(".icon,.emoji");
    TL.fromTo(ic, { scale: 0, rotation: -25 }, { scale: 1, rotation: 0, duration: .7, ease: "elastic.out(1,0.55)" }, t0);
    TL.to(ic, { y: -18, duration: 1.1, yoyo: true, repeat: Math.max(1, Math.floor(dur / 1.1)), ease: "sine.inOut" }, t0 + .7);
    TL.fromTo(wrap.querySelector(".ring"), { rotation: 0, scale: .6, opacity: 0 }, { rotation: 140, scale: 1, opacity: 1, duration: dur + .5, ease: "power1.out" }, t0);
    TL.fromTo(wrap.querySelector(".glow"), { scale: .3 }, { scale: 1.1, duration: .8, ease: "expo.out" }, t0);
    TL.fromTo(h.querySelectorAll(".w"), { y: 70, opacity: 0, rotationX: -70 }, { y: 0, opacity: 1, rotationX: 0, duration: .45, stagger: .06, ease: "back.out(1.7)" }, t0 + .2);
  }

  let statCount = 0;
  function stat(sc, el, t0, dur) {
    const variant = statCount++ % 3, long = String(sc.stat || "").length > 6;
    if (variant === 1 || long) return statBar(sc, el, t0, dur);
    const m = String(sc.stat || "").match(/^([^\d]*)([\d.,]+)(.*)$/);
    const n = $(`<div class="num">${esc(sc.stat)}</div>`); el.appendChild(n);
    let size = 300; n.style.fontSize = size + "px"; while (textWidth(n) > 600 && size > 110) { size -= 10; n.style.fontSize = size + "px"; }
    n.style.top = (470 - size / 2) + "px";
    const ring = $(`<svg style="position:absolute;left:190px;top:${470 + size * 0.05 - 350}px;width:700px;height:700px;transform:rotate(-90deg)" viewBox="0 0 800 800">
      <circle cx="400" cy="400" r="370" fill="none" stroke="rgba(255,255,255,.12)" stroke-width="22"/>
      <circle class="arc" cx="400" cy="400" r="370" fill="none" stroke="${getComputedStyle(document.documentElement).getPropertyValue('--a')}" stroke-width="22" stroke-linecap="round" stroke-dasharray="2325" stroke-dashoffset="2325"/></svg>`);
    el.insertBefore(ring, n);
    const h = $(`<div class="head" style="top:1010px">${words(sc.on_screen)}</div>`); el.appendChild(h); fitHead(h, 92, 240);
    TL.fromTo(ring.querySelector(".arc"), { attr: { "stroke-dashoffset": 2325 } }, { attr: { "stroke-dashoffset": 2325 * .22 }, duration: 1.1, ease: "power3.out" }, t0);
    TL.fromTo(n, { scale: .6, opacity: 0 }, { scale: 1, opacity: 1, duration: .45, ease: "back.out(2)" }, t0);
    if (m) {
      const pre = m[1], val = parseFloat(m[2].replace(/,/g, "")), suf = m[3], dec = (m[2].split(".")[1] || "").length;
      const o = { v: 0 };
      TL.to(o, { v: val, duration: 1.0, ease: "power2.out", onUpdate: () => { n.textContent = pre + o.v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suf; } }, t0);
      TL.set(n, { textContent: sc.stat }, t0 + 1.01);
    }
    TL.fromTo(h.querySelectorAll(".w"), { y: 60, opacity: 0 }, { y: 0, opacity: 1, duration: .4, stagger: .05, ease: "power3.out" }, t0 + .35);
    TL.to(n, { scale: 1.06, duration: dur - .5, ease: "none" }, t0 + .5);
  }

  function statBar(sc, el, t0, dur) {  // big number + growing bar (alternative stat look)
    const n = $(`<div class="num" style="top:360px">${esc(sc.stat)}</div>`); el.appendChild(n);
    let size = 280; n.style.fontSize = size + "px"; while (textWidth(n) > 920 && size > 90) { size -= 10; n.style.fontSize = size + "px"; }
    const track = $(`<div style="position:absolute;left:120px;right:120px;top:${400 + size + 40}px;height:26px;border-radius:13px;background:rgba(127,127,127,.18);overflow:hidden"><div class="fill" style="height:100%;width:0;border-radius:13px;background:var(--a)"></div></div>`);
    el.appendChild(track);
    const h = $(`<div class="head" style="top:${400 + size + 120}px">${words(sc.on_screen)}</div>`); el.appendChild(h); fitHead(h, 92, 240); markKey(h);
    TL.fromTo(n, { y: 60, opacity: 0 }, { y: 0, opacity: 1, duration: .45, ease: "expo.out" }, t0);
    TL.fromTo(track.querySelector(".fill"), { width: "0%" }, { width: "78%", duration: 1.0, ease: "power3.out" }, t0 + .15);
    TL.fromTo(h.querySelectorAll(".w"), { y: 40, opacity: 0 }, { y: 0, opacity: 1, duration: .35, stagger: .05, ease: "power3.out" }, t0 + .3);
  }

  function screenshot(sc, el, t0, dur) {
    const h = $(`<div class="head" style="top:200px">${words(sc.on_screen)}</div>`); el.appendChild(h); fitHead(h, 100, 300); markKey(h);
    const b = $(`<div class="browser"><div class="top"><i style="background:#ff5f56"></i><i style="background:#ffbd2e"></i><i style="background:#27c93f"></i><div class="url">${esc(sc.site || "")}</div></div><div class="shot" style="background-image:url('${sc.media}')"></div></div>`);
    el.appendChild(b); el.style.perspective = "1800px";
    const spot = $(`<div class="spot" style="left:120px;top:700px;width:840px;height:190px;opacity:0"></div>`); el.appendChild(spot);
    TL.fromTo(b, { rotationX: 38, rotationY: -14, y: 500, scale: .78, opacity: 0 }, { rotationX: 0, rotationY: 0, y: 0, scale: 1, opacity: 1, duration: .9, ease: "expo.out" }, t0);
    TL.to(b.querySelector(".shot"), { y: -180, duration: dur, ease: "sine.inOut" }, t0 + .9);
    TL.fromTo(spot, { opacity: 0, scale: 1.15 }, { opacity: 1, scale: 1, duration: .4, ease: "power2.out" }, t0 + 1.0);
    TL.fromTo(h.querySelectorAll(".w"), { y: -50, opacity: 0 }, { y: 0, opacity: 1, duration: .4, stagger: .05, ease: "power3.out" }, t0 + .1);
  }

  function text(sc, el, t0, dur) {
    const ws = String(sc.on_screen || "").split(/\s+/).filter(Boolean);
    const lines = []; for (let i = 0; i < ws.length; i += 2) lines.push(ws.slice(i, i + 2).join(" "));
    const box = $(`<div class="head" style="top:300px"></div>`); el.appendChild(box);
    lines.forEach((l, i) => {
      const line = $(`<div style="overflow:hidden;padding:6px 0"><div class="ln ${i % 2 ? "hl" : ""}">${esc(l)}</div></div>`);
      box.appendChild(line);
    });
    fitHead(box, 170, 880);
    box.style.top = Math.max(260, (1240 - box.scrollHeight) / 2) + "px";  // centre vertically above the captions
    box.querySelectorAll(".ln").forEach((ln, i) => TL.fromTo(ln, { yPercent: 110, x: i % 2 ? 80 : -80 }, { yPercent: 0, x: 0, duration: .5, ease: "expo.out" }, t0 + i * .12));
    TL.fromTo(box, { scale: 1 }, { scale: 1.04, duration: dur, ease: "none" }, t0);
  }

  function cta(sc, el, t0, dur, D) {
    const h = $(`<div class="head" style="top:420px">${words(sc.on_screen)}</div>`); el.appendChild(h); fitHead(h, 110, 320);
    const box = $(`<div class="cta-box"><small>COMMENT</small><b>“${esc(D.keyword)}”</b></div>`); el.appendChild(box);
    const f = $(`<div class="follow">＋ Follow ${esc(D.theme.handle)}</div>`); el.appendChild(f);
    const cur = $(`<svg class="cursor" viewBox="0 0 24 24"><path d="M4 2l16 10-7 1.5L9.5 21z" fill="#fff" stroke="#000" stroke-width="1.2"/></svg>`); el.appendChild(cur);
    TL.fromTo(h.querySelectorAll(".w"), { y: 60, opacity: 0 }, { y: 0, opacity: 1, duration: .4, stagger: .05, ease: "back.out(1.6)" }, t0);
    TL.fromTo(box, { scale: 0, rotation: -6 }, { scale: 1, rotation: 0, duration: .6, ease: "elastic.out(1,0.6)" }, t0 + .2);
    TL.to(box, { scale: 1.05, duration: .45, yoyo: true, repeat: Math.max(1, Math.floor((dur - 1) / .45)), ease: "sine.inOut" }, t0 + .8);
    TL.fromTo(f, { y: 80, opacity: 0 }, { y: 0, opacity: 1, duration: .4, ease: "power3.out" }, t0 + .5);
    TL.fromTo(cur, { x: 300, y: 300, opacity: 0 }, { x: -60, y: -150, opacity: 1, duration: .7, ease: "power2.inOut" }, t0 + .8);
    TL.to(f, { scale: .92, duration: .08, yoyo: true, repeat: 1 }, t0 + 1.5);
    TL.set(f, { background: getComputedStyle(document.documentElement).getPropertyValue("--a"), innerHTML: "✓ Following" }, t0 + 1.6);
  }

  const VIDEOS = [];  // B-roll clips: [{el, start, dur}] - seeked frame-exactly while filming
  function brollLayer(sc, el, t0, dur) {
    const v = $(`<video class="photo" muted playsinline preload="auto" src="${sc.media}" style="object-fit:cover;width:calc(100% + 120px);height:calc(100% + 120px)"></video>`);
    el.appendChild(v); el.appendChild($(`<div class="vign"></div>`));
    VIDEOS.push({ el: v, start: t0, dur });
    TL.fromTo(v, { scale: 1.12 }, { scale: 1.0, duration: dur + .5, ease: "none" }, t0 - .2);
    if (sc.credit) el.appendChild($(`<div class="credit">Video: ${esc(sc.credit)}</div>`));
  }
  function broll(sc, el, t0, dur) {
    brollLayer(sc, el, t0, dur);
    const g = $(`<div class="glass" style="top:820px"><div class="head" style="position:static">${words(sc.on_screen)}</div></div>`);
    el.appendChild(g); const h = g.querySelector(".head"); fitHead(h, 100, 290); markKey(h);
    TL.fromTo(g, { y: 140, opacity: 0 }, { y: 0, opacity: 1, duration: .55, ease: "expo.out" }, t0 + .1);
    TL.fromTo(h.querySelectorAll(".w"), { y: 50, opacity: 0 }, { y: 0, opacity: 1, duration: .4, stagger: .05, ease: "power3.out" }, t0 + .2);
  }
  const BUILD = { hook, photo, icon, stat, screenshot, text, cta, broll };
  function backdrop(el, i, D) {
    const T = D.theme;
    if (D.style === "clean") {
      const L = [
        `radial-gradient(60% 45% at 85% 10%, ${T.accent}66 0%, rgba(255,255,255,0) 70%), radial-gradient(55% 40% at 0% 95%, ${T.primary}40 0%, rgba(255,255,255,0) 70%), #f7f6f2`,
        `radial-gradient(70% 50% at 10% 5%, ${T.primary}38 0%, rgba(255,255,255,0) 70%), radial-gradient(50% 40% at 100% 100%, ${T.accent}55 0%, rgba(255,255,255,0) 70%), #fbfaf7`,
        `linear-gradient(180deg, #ffffff 0%, #eef0f6 100%)`,
        `radial-gradient(80% 55% at 50% 0%, ${T.accent}4d 0%, rgba(255,255,255,0) 65%), #f4f4f1`,
      ];
      const bd = $(`<div style="position:absolute;inset:-80px;background:${L[i % L.length]}"></div>`);
      el.appendChild(bd);
      TL.fromTo(bd, { scale: 1.06 }, { scale: 1, duration: 4, ease: "none" }, 0);
      return;
    }
    const looks = [
      `radial-gradient(120% 80% at 50% 0%, ${T.primary} 0%, ${T.dark} 75%)`,
      `radial-gradient(90% 70% at 85% 15%, ${T.accent}55 0%, rgba(0,0,0,0) 60%), linear-gradient(160deg, #0b0f1a 0%, ${T.dark} 100%)`,
      `linear-gradient(200deg, ${T.dark} 0%, #05070d 100%)`,
      `radial-gradient(100% 70% at 15% 85%, ${T.primary} 0%, #070a14 70%)`,
      `conic-gradient(from 210deg at 70% 30%, ${T.dark}, ${T.primary}, #090c18, ${T.dark})`,
    ];
    const bd = $(`<div style="position:absolute;inset:-80px;background:${looks[i % looks.length]}"></div>`);
    el.appendChild(bd);
    TL.fromTo(bd, { scale: 1.08, rotation: i % 2 ? 1.5 : -1.5 }, { scale: 1, rotation: 0, duration: 4, ease: "none" }, 0);
  }
  const ENTER = [
    (el, t) => TL.fromTo(el, { clipPath: "circle(0% at 50% 45%)" }, { clipPath: "circle(150% at 50% 45%)", duration: .45, ease: "power3.inOut" }, t),
    (el, t) => TL.fromTo(el, { xPercent: 100, filter: "blur(30px)" }, { xPercent: 0, filter: "blur(0px)", duration: .4, ease: "expo.out" }, t),
    (el, t) => TL.fromTo(el, { scale: 1.5, opacity: 0, filter: "blur(24px)" }, { scale: 1, opacity: 1, filter: "blur(0px)", duration: .4, ease: "power4.out" }, t),
    (el, t) => TL.fromTo(el, { clipPath: "inset(0 0 100% 0)" }, { clipPath: "inset(0 0 0% 0)", duration: .42, ease: "expo.inOut" }, t),
  ];

  const CLEAN_ENTER = [
    (el, t) => TL.fromTo(el, { yPercent: 6, opacity: 0 }, { yPercent: 0, opacity: 1, duration: .45, ease: "expo.out" }, t),
    (el, t) => TL.fromTo(el, { clipPath: "inset(0 0 0 100%)" }, { clipPath: "inset(0 0 0 0%)", duration: .5, ease: "expo.inOut" }, t),
    (el, t) => TL.fromTo(el, { scale: .94, opacity: 0 }, { scale: 1, opacity: 1, duration: .45, ease: "expo.out" }, t),
    (el, t) => TL.fromTo(el, { clipPath: "circle(0% at 50% 50%)" }, { clipPath: "circle(150% at 50% 50%)", duration: .55, ease: "power3.inOut" }, t),
  ];

  // ---------- captions: phrase groups, current word highlighted ----------
  function captions(D) {
    const cap = document.getElementById("cap");
    const all = [];
    D.scenes.forEach((sc) => {
      const ws = sc.words || []; let g = [];
      const groups = [];
      ws.forEach((w, k) => { g.push(w); if (g.length === 3 || /[,.?!:;]$/.test(w[0])) { groups.push(g); g = []; } });
      if (g.length) groups.push(g);
      groups.forEach((gr) => {
        const onPhoto = sc.kind === "photo" || sc.kind === "broll" || ((sc.mkind === "photo" || sc.mkind === "video") && sc === D.scenes[0]);
        const el = $(`<div class="grp ${onPhoto ? "onphoto" : ""}">${gr.map((w) => `<span class="cw">${esc(w[0])}</span>`).join("")}</div>`);
        cap.appendChild(el);
        let s = 76; el.querySelectorAll(".cw").forEach((c) => c.style.fontSize = s + "px");
        while (el.scrollHeight > 200 && s > 46) { s -= 6; el.querySelectorAll(".cw").forEach((c) => c.style.fontSize = s + "px"); }
        const a = Math.max(sc.start + gr[0][1], sc.start + .08), b = sc.start + gr[gr.length - 1][2] + .08;
        all.push({ el, a, b });
        TL.set(el, { visibility: "visible" }, a);
        TL.fromTo(el, { scale: .9, y: 14 }, { scale: 1, y: 0, duration: .14, ease: "back.out(2)" }, a);
        el.querySelectorAll(".cw").forEach((c, i) => {
          const on = sc.start + gr[i][1], off = i + 1 < gr.length ? sc.start + gr[i + 1][1] : b;
          TL.set(c, { className: "cw on" }, on);
          TL.fromTo(c, { scale: 1.05 }, { scale: 1, duration: .12, ease: "power2.out" }, on);
          TL.set(c, { className: "cw" }, Math.max(off, on + .05));
        });
      });
    });
    captionHides(all);
  }

  function captionHides(all) {
    all.sort((x, y) => x.a - y.a);
    all.forEach((g, i) => { const nxt = all[i + 1]; TL.set(g.el, { visibility: "hidden" }, Math.max(g.a + .05, Math.min(g.b, nxt ? nxt.a - .01 : g.b))); });
  }

  window.SAUTI = {
    load(D) {
      if (D.style === "clean") document.body.classList.add("clean");
      const r = document.documentElement.style;
      r.setProperty("--p", D.theme.primary); r.setProperty("--d", D.theme.dark); r.setProperty("--a", D.theme.accent);
      background(D);
      const host = document.getElementById("scenes");
      D.scenes.forEach((sc, i) => {
        if (!String(sc.on_screen || "").trim()) {
          const ws = (sc.words || []).map((w) => w[0].replace(/[,.?!:;]/g, ""));
          const num = ws.filter((w) => /\d/.test(w));
          sc.on_screen = (num.length ? num : ws.slice().sort((a, b) => b.length - a.length)).slice(0, 2).join(" ").toUpperCase();
        }
        const el = $(`<div class="scene"></div>`); host.appendChild(el);
        const kind = i === 0 ? "hook" : (i === D.scenes.length - 1 && D.cta ? "cta" : sc.kind);
        if (kind !== "photo" && kind !== "broll" && !(kind === "hook" && sc.media && (sc.mkind === "photo" || sc.mkind === "video"))) backdrop(el, i, D);
        (BUILD[kind] || BUILD.icon)(sc, el, sc.start, sc.dur, D);
        TL.set(el, { visibility: "visible" }, Math.max(0, sc.start - .02));
        if (i > 0 && sc.dur > 3.2) {
          for (let bt = sc.start + 1.9; bt < sc.start + sc.dur - .8; bt += 1.9) {
            TL.to(el, { scale: 1.035, duration: .12, ease: "power2.out" }, bt);
            TL.to(el, { scale: 1, duration: .5, ease: "power2.inOut" }, bt + .12);
          }
        }
        const next = D.scenes[i + 1];
        if (D.style === "clean") {
          if (i > 0) CLEAN_ENTER[i % CLEAN_ENTER.length](el, sc.start);
          if (next) { TL.to(el, { opacity: 0, duration: .16, ease: "power1.in" }, next.start - .06); TL.set(el, { visibility: "hidden" }, next.start + .12); }
        } else {
          if (i > 0) ENTER[i % ENTER.length](el, sc.start);
          if (next) {
            TL.to(el, { scale: 1.12, filter: "blur(10px)", duration: .4, ease: "power2.in" }, next.start - .05);
            TL.set(el, { visibility: "hidden" }, next.start + .45);
          }
        }
      });
      captions(D);
      // UI
      const br = document.getElementById("brand");
      br.innerHTML = D.theme.logo ? `<img src="${D.theme.logo}">` : `<span class="kicker">${esc(D.theme.name)}</span>`;
      document.getElementById("handle").textContent = D.theme.handle || "";
      TL.fromTo("#progf", { width: "0%" }, { width: "100%", duration: D.total, ease: "none" }, 0);
      if (D.style === "news") {
        const tk = $(`<div class="ticker"><span>${esc((D.ticker || "").repeat(3))}</span></div>`);
        document.getElementById("ui").appendChild(tk);
        TL.fromTo(tk.firstChild, { x: 0 }, { x: -1800, duration: D.total, ease: "none" }, 0);
        document.getElementById("handle").style.display = "none";
      }
      TL.seek(0.001);
      const ready = VIDEOS.map((v) => new Promise((res) => { if (v.el.readyState >= 2) return res(); v.el.addEventListener("loadeddata", res, { once: true }); setTimeout(res, 8000); }));
      return Promise.all([document.fonts.ready, ...ready]).then(() => true);
    },
    seek(t) {
      TL.seek(Math.max(t, 0.001), false);
      const waits = [];
      for (const v of VIDEOS) {
        if (t < v.start - .5 || t > v.start + v.dur + .5) continue;
        const d = v.el.duration || 6, target = Math.min(Math.max(t - v.start, 0), d - 0.04) % d;
        if (Math.abs(v.el.currentTime - target) < 0.001 && v.el.readyState >= 2) continue;
        waits.push(new Promise((res) => { const done = () => { v.el.removeEventListener("seeked", done); res(); };
          v.el.addEventListener("seeked", done); v.el.currentTime = target; setTimeout(res, 1500); }));
      }
      return waits.length ? Promise.all(waits).then(() => true) : true;
    },
    duration() { return TL.duration(); },
  };
})();

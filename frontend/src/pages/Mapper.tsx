import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { offsets, physicalPositions, virtualPositions, worldToLocal } from "../layout";
import { live, useApp } from "../store";
import type { Segment } from "../types";

type Mode =
  | { k: "move"; id: string; px: number; py: number; ox: number; oy: number }
  | { k: "rotate"; id: string; a0: number; r0: number }
  | { k: "pan"; sx: number; sy: number; vx: number; vy: number };

const snap = (v: number, on: boolean) => (on ? Math.round(v / 0.05) * 0.05 : v);

function Num({ label, value, onChange, step = 1, min }: { label: string; value: number; onChange: (v: number) => void; step?: number; min?: number }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      <input className="field" type="number" step={step} min={min} value={Number.isFinite(value) ? Math.round(value * 1000) / 1000 : 0} onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}

export default function Mapper() {
  const { state, refresh } = useApp();
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [view, setView] = useState({ x: 2, y: 1, s: 80 });
  const [sel, setSel] = useState<string | null>(null);
  const [draft, setDraft] = useState<Segment | null>(null);
  const [drawing, setDrawing] = useState(false);
  const [snapOn, setSnapOn] = useState(true);
  const mode = useRef<Mode | null>(null);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef(0);
  const timer = useRef<number>(0);

  const segs = useMemo(() => (state?.segments ?? []).map((s) => (draft && draft.id === s.id ? draft : s)), [state?.segments, draft]);
  const lay = useMemo(() => {
    const off = offsets(segs);
    return segs.map((s) => ({ s, off: off.get(s.id)!, virt: virtualPositions(s), phys: physicalPositions(s) }));
  }, [segs]);
  const selected = segs.find((s) => s.id === sel) ?? null;

  const toWorld = useCallback((cx: number, cy: number) => {
    const r = canvas.current!.getBoundingClientRect();
    return { x: view.x + (cx - r.left - r.width / 2) / view.s, y: view.y + (cy - r.top - r.height / 2) / view.s };
  }, [view]);

  // ---- drawing ----
  const draw = useCallback(() => {
    const c = canvas.current, w = wrap.current;
    if (!c || !w) return;
    const dpr = window.devicePixelRatio || 1;
    if (c.width !== w.clientWidth * dpr || c.height !== w.clientHeight * dpr) {
      c.width = w.clientWidth * dpr;
      c.height = w.clientHeight * dpr;
    }
    const g = c.getContext("2d")!;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const W = w.clientWidth, H = w.clientHeight;
    g.fillStyle = "#0b0d14";
    g.fillRect(0, 0, W, H);
    const sx = (x: number) => (x - view.x) * view.s + W / 2;
    const sy = (y: number) => (y - view.y) * view.s + H / 2;
    g.lineWidth = 1;
    g.strokeStyle = "#1a1f2e";
    g.beginPath();
    for (let x = Math.floor(view.x - W / 2 / view.s); x <= view.x + W / 2 / view.s; x++) { g.moveTo(sx(x), 0); g.lineTo(sx(x), H); }
    for (let y = Math.floor(view.y - H / 2 / view.s); y <= view.y + H / 2 / view.s; y++) { g.moveTo(0, sy(y)); g.lineTo(W, sy(y)); }
    g.stroke();
    g.strokeStyle = "#334155";
    g.beginPath(); g.moveTo(sx(0), 0); g.lineTo(sx(0), H); g.moveTo(0, sy(0)); g.lineTo(W, sy(0)); g.stroke();

    const frame = live.frame;
    for (const { s, off, virt, phys } of lay) {
      const isSel = s.id === sel;
      g.strokeStyle = isSel ? "#a78bfa" : "#475569";
      g.lineWidth = isSel ? 3 : 1.5;
      g.beginPath();
      phys.forEach((p, i) => (i ? g.lineTo(sx(p[0]), sy(p[1])) : g.moveTo(sx(p[0]), sy(p[1]))));
      if (s.shape === "rectangle") g.closePath();
      g.stroke();
      const step = virt.length > 1 ? Math.hypot(virt[1][0] - virt[0][0], virt[1][1] - virt[0][1]) * view.s : 20;
      const r = Math.max(1.5, Math.min(6, step * 0.4));
      virt.forEach((p, k) => {
        const i = (off + k) * 3;
        g.fillStyle = i + 2 < frame.length ? `rgb(${frame[i]},${frame[i + 1]},${frame[i + 2]})` : "#64748b";
        g.beginPath(); g.arc(sx(p[0]), sy(p[1]), r, 0, 7); g.fill();
      });
      g.fillStyle = "#cbd5e1";
      g.font = "12px sans-serif";
      g.fillText(s.name, sx(phys[0][0]) + 6, sy(phys[0][1]) - 8);
      if (isSel) {
        const h = phys[phys.length - 1];
        g.fillStyle = "#a78bfa";
        g.beginPath(); g.arc(sx(h[0]), sy(h[1]), 9, 0, 7); g.fill();
        g.strokeStyle = "#fff"; g.lineWidth = 2;
        g.beginPath(); g.arc(sx(s.position[0]), sy(s.position[1]), 5, 0, 7); g.stroke();
        if (s.shape === "custom") s.points.forEach((q) => {
          const a = (s.rotation * Math.PI) / 180;
          const x = q[0] * s.scale, y = q[1] * s.scale;
          g.fillStyle = "#f0abfc";
          g.fillRect(sx(x * Math.cos(a) - y * Math.sin(a) + s.position[0]) - 3, sy(x * Math.sin(a) + y * Math.cos(a) + s.position[1]) - 3, 6, 6);
        });
      }
    }
  }, [lay, view, sel]);

  useEffect(() => { draw(); return live.subscribe(draw); }, [draw]);
  useEffect(() => {
    const ro = new ResizeObserver(draw);
    ro.observe(wrap.current!);
    return () => ro.disconnect();
  }, [draw]);

  // ---- persistence ----
  const commit = useCallback(async (s: Segment) => {
    await api.put(`/api/segments/${s.id}`, s);
    await refresh();
    setDraft((d) => (d && d.id === s.id ? null : d));
  }, [refresh]);
  const edit = (patch: Partial<Segment>) => {
    if (!selected) return;
    const next = { ...selected, ...patch };
    setDraft(next);
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => commit(next), 350);
  };

  // ---- pointer interaction ----
  const hit = (cx: number, cy: number): string | null => {
    const r = canvas.current!.getBoundingClientRect();
    let best: string | null = null, bd = 16;
    for (const { s, virt } of lay) for (const p of virt) {
      const d = Math.hypot((p[0] - view.x) * view.s + r.width / 2 + r.left - cx, (p[1] - view.y) * view.s + r.height / 2 + r.top - cy);
      if (d < bd) { bd = d; best = s.id; }
    }
    return best;
  };

  const onDown = (e: React.PointerEvent) => {
    canvas.current!.setPointerCapture(e.pointerId);
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      pinch.current = Math.hypot(a.x - b.x, a.y - b.y);
      mode.current = null;
      return;
    }
    const w = toWorld(e.clientX, e.clientY);
    if (drawing && selected) {
      const [lx, ly] = worldToLocal(selected, w.x, w.y);
      edit({ shape: "custom", points: [...selected.points, [Math.round(lx * 1000) / 1000, Math.round(ly * 1000) / 1000]] });
      return;
    }
    if (selected) {
      const h = lay.find((l) => l.s.id === selected.id)!.phys.at(-1)!;
      if (Math.hypot((h[0] - w.x) * view.s, (h[1] - w.y) * view.s) < 18) {
        mode.current = { k: "rotate", id: selected.id, a0: Math.atan2(h[1] - selected.position[1], h[0] - selected.position[0]), r0: selected.rotation };
        return;
      }
    }
    const id = hit(e.clientX, e.clientY);
    if (id) {
      const s = segs.find((x) => x.id === id)!;
      setSel(id);
      mode.current = { k: "move", id, px: w.x, py: w.y, ox: s.position[0], oy: s.position[1] };
    } else {
      setSel(null);
      mode.current = { k: "pan", sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y };
    }
  };

  const onMove = (e: React.PointerEvent) => {
    if (pointers.current.has(e.pointerId)) pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      if (pinch.current) setView((v) => ({ ...v, s: Math.min(600, Math.max(10, v.s * (d / pinch.current))) }));
      pinch.current = d;
      return;
    }
    const m = mode.current;
    if (!m) return;
    const w = toWorld(e.clientX, e.clientY);
    if (m.k === "pan") setView((v) => ({ ...v, x: m.vx - (e.clientX - m.sx) / v.s, y: m.vy - (e.clientY - m.sy) / v.s }));
    else {
      const s = segs.find((x) => x.id === m.id);
      if (!s) return;
      if (m.k === "move") setDraft({ ...s, position: [snap(m.ox + w.x - m.px, snapOn), snap(m.oy + w.y - m.py, snapOn), s.position[2]] });
      else {
        const a = Math.atan2(w.y - s.position[1], w.x - s.position[0]);
        let rot = m.r0 + ((a - m.a0) * 180) / Math.PI;
        if (snapOn) rot = Math.round(rot / 5) * 5;
        setDraft({ ...s, rotation: ((rot % 360) + 540) % 360 - 180 });
      }
    }
  };

  const onUp = (e: React.PointerEvent) => {
    pointers.current.delete(e.pointerId);
    pinch.current = 0;
    const m = mode.current;
    mode.current = null;
    if (m && m.k !== "pan" && draft) commit(draft);
  };

  const onWheel = (e: React.WheelEvent) => {
    const k = Math.exp(-e.deltaY * 0.0015);
    setView((v) => ({ ...v, s: Math.min(600, Math.max(10, v.s * k)) }));
  };

  if (!state) return null;
  const addSegment = async () => {
    const n = state.segments.length + 1;
    const s = await api.post<Segment>("/api/segments", {
      name: `Segment ${n}`, controller: state.devices[0]?.id ?? "", pixel_count: 30, universe: 0,
      position: [Math.round(view.x * 20) / 20, Math.round(view.y * 20) / 20, 0],
    });
    await refresh();
    setSel(s.id);
  };

  return (
    <div className="flex h-full flex-col lg:flex-row">
      <div ref={wrap} className="relative min-h-72 flex-1 touch-none">
        <canvas ref={canvas} className="absolute inset-0 h-full w-full touch-none" onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp} onWheel={onWheel} />
        <div className="absolute left-2 top-2 flex gap-2">
          <button className="btn btn-primary" onClick={addSegment}>+ Segment</button>
          <button className={`btn ${snapOn ? "btn-primary" : ""}`} onClick={() => setSnapOn(!snapOn)}>Raster</button>
          <button className="btn" onClick={() => setView((v) => ({ ...v, s: Math.min(600, v.s * 1.3) }))}>＋</button>
          <button className="btn" onClick={() => setView((v) => ({ ...v, s: Math.max(10, v.s / 1.3) }))}>－</button>
        </div>
        <div className="pointer-events-none absolute bottom-2 left-2 text-xs text-slate-500">Ziehen: verschieben · violetter Punkt: drehen · 1 Raster = 1 m</div>
      </div>
      <aside className="max-h-[45%] w-full shrink-0 space-y-3 overflow-auto border-t border-slate-800 p-3 lg:max-h-none lg:w-80 lg:border-l lg:border-t-0">
        {!selected && <p className="text-sm text-slate-400">Segment wählen oder neu anlegen. {state.segments.length} Segmente.</p>}
        {selected && (
          <>
            <label className="block"><span className="label">Name</span><input className="field" value={selected.name} onChange={(e) => edit({ name: e.target.value })} /></label>
            <label className="block"><span className="label">Controller</span>
              <select className="field" value={selected.controller} onChange={(e) => edit({ controller: e.target.value })}>
                <option value="">– keiner –</option>
                {state.devices.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.ip})</option>)}
              </select>
            </label>
            <label className="block"><span className="label">Protokoll</span>
              <select className="field" value={selected.protocol ?? ""} onChange={(e) => edit({ protocol: (e.target.value || null) as Segment["protocol"] })}>
                <option value="">wie Controller</option>
                <option value="artnet">Art-Net</option><option value="ddp">DDP</option><option value="wled">WLED Sync</option><option value="sacn">sACN</option>
              </select>
            </label>
            <div className="grid grid-cols-3 gap-2">
              <Num label="Universe" value={selected.universe} min={0} onChange={(v) => edit({ universe: v })} />
              <Num label="Start-Kanal" value={selected.start_channel} min={1} onChange={(v) => edit({ start_channel: v })} />
              <Num label="Pixel" value={selected.pixel_count} min={1} onChange={(v) => edit({ pixel_count: Math.max(1, Math.round(v)) })} />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <label className="block"><span className="label">Richtung</span>
                <select className="field" value={selected.direction} onChange={(e) => edit({ direction: e.target.value as Segment["direction"] })}>
                  <option value="forward">vorwärts</option><option value="reverse">rückwärts</option>
                </select>
              </label>
              <label className="block"><span className="label">Farbreihenfolge</span>
                <select className="field" value={selected.color_order} onChange={(e) => edit({ color_order: e.target.value })}>
                  {["RGB", "RBG", "GRB", "GBR", "BRG", "BGR"].map((o) => <option key={o}>{o}</option>)}
                </select>
              </label>
            </div>
            <label className="block"><span className="label">Form</span>
              <select className="field" value={selected.shape} onChange={(e) => edit({ shape: e.target.value as Segment["shape"] })}>
                <option value="linear">Linear</option><option value="rectangle">Rechteck</option><option value="custom">Freier Pfad</option>
              </select>
            </label>
            {selected.shape === "linear" && <Num label="Länge (m)" step={0.1} value={selected.length} min={0.01} onChange={(v) => edit({ length: v })} />}
            {selected.shape === "rectangle" && (
              <div className="grid grid-cols-2 gap-2">
                <Num label="Breite (m)" step={0.1} value={selected.width} min={0.01} onChange={(v) => edit({ width: v })} />
                <Num label="Höhe (m)" step={0.1} value={selected.height} min={0.01} onChange={(v) => edit({ height: v })} />
              </div>
            )}
            {selected.shape === "custom" && (
              <div className="space-y-2">
                <button className={`btn w-full ${drawing ? "btn-primary" : ""}`} onClick={() => setDrawing(!drawing)}>{drawing ? "Fertig" : "Pfad zeichnen"} ({selected.points.length} Punkte)</button>
                {selected.points.length > 0 && <button className="btn w-full" onClick={() => edit({ points: [] })}>Punkte löschen</button>}
              </div>
            )}
            <label className="block"><span className="label">Rotation {selected.rotation.toFixed(0)}°</span>
              <input type="range" min={-180} max={180} value={selected.rotation} onChange={(e) => edit({ rotation: Number(e.target.value) })} /></label>
            <label className="block"><span className="label">Skalierung {selected.scale.toFixed(2)}×</span>
              <input type="range" min={0.1} max={4} step={0.05} value={selected.scale} onChange={(e) => edit({ scale: Number(e.target.value) })} /></label>
            <div className="grid grid-cols-3 gap-2">
              {["X", "Y", "Z (Höhe)"].map((l, i) => (
                <Num key={l} label={l} step={0.05} value={selected.position[i]} onChange={(v) => edit({ position: selected.position.map((p, j) => (j === i ? v : p)) })} />
              ))}
            </div>
            <div>
              <span className="label">Gruppen</span>
              <div className="flex flex-wrap gap-2 pt-1">
                {state.groups.map((g) => {
                  const on = g.segment_ids.includes(selected.id);
                  return (
                    <button key={g.id} className={`btn ${on ? "btn-primary" : ""}`} onClick={async () => {
                      await api.put(`/api/groups/${g.id}`, { ...g, segment_ids: on ? g.segment_ids.filter((i) => i !== selected.id) : [...g.segment_ids, selected.id] });
                      refresh();
                    }}>{g.name}</button>
                  );
                })}
                {!state.groups.length && <span className="text-xs text-slate-500">Gruppen unter „Pfade & Gruppen“ anlegen.</span>}
              </div>
            </div>
            <button className="btn btn-danger w-full" onClick={async () => { await api.del(`/api/segments/${selected.id}`); setSel(null); setDraft(null); refresh(); }}>Segment löschen</button>
          </>
        )}
      </aside>
    </div>
  );
}

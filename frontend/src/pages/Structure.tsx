import { useState } from "react";
import { api } from "../api";
import { useApp } from "../store";
import type { Group, VPath } from "../types";

function Groups() {
  const { state, refresh } = useApp();
  const [name, setName] = useState("");
  if (!state) return null;
  const save = async (g: Group) => { await api.put(`/api/groups/${g.id}`, g); refresh(); };
  return (
    <div className="card space-y-3">
      <h2 className="text-lg font-semibold">Gruppen</h2>
      <div className="flex gap-2">
        <input className="field" placeholder="z.B. Dancefloor" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn btn-primary" disabled={!name.trim()} onClick={async () => { await api.post("/api/groups", { name: name.trim(), segment_ids: [] }); setName(""); refresh(); }}>Neu</button>
      </div>
      {state.groups.map((g) => (
        <div key={g.id} className="space-y-2 rounded-xl bg-slate-800/50 p-3">
          <div className="flex items-center justify-between">
            <span className="font-medium">{g.name}</span>
            <button className="btn btn-danger" onClick={async () => { await api.del(`/api/groups/${g.id}`); refresh(); }}>✕</button>
          </div>
          <div className="flex flex-wrap gap-2">
            {state.segments.map((s) => {
              const on = g.segment_ids.includes(s.id);
              return (
                <button key={s.id} className={`btn ${on ? "btn-primary" : ""}`} onClick={() => save({ ...g, segment_ids: on ? g.segment_ids.filter((i) => i !== s.id) : [...g.segment_ids, s.id] })}>
                  {s.name}
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

function Paths() {
  const { state, refresh } = useApp();
  const [name, setName] = useState("");
  if (!state) return null;
  const segName = (id: string) => state.segments.find((s) => s.id === id)?.name ?? "?";
  const save = async (p: VPath) => { await api.put(`/api/paths/${p.id}`, p); refresh(); };
  const move = (p: VPath, i: number, d: number) => {
    const items = [...p.items];
    const j = i + d;
    if (j < 0 || j >= items.length) return;
    [items[i], items[j]] = [items[j], items[i]];
    save({ ...p, items });
  };
  return (
    <div className="card space-y-3">
      <h2 className="text-lg font-semibold">Virtuelle Pfade</h2>
      <p className="text-xs text-slate-400">Ein Pfad verbindet Segmente zu einer Animationsroute – unabhängig von Universe, Controller und Protokoll.</p>
      <div className="flex gap-2">
        <input className="field" placeholder="z.B. Path A" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn btn-primary" disabled={!name.trim()} onClick={async () => { await api.post("/api/paths", { name: name.trim(), items: [] }); setName(""); refresh(); }}>Neu</button>
      </div>
      {state.paths.map((p) => (
        <div key={p.id} className="space-y-2 rounded-xl bg-slate-800/50 p-3">
          <div className="flex items-center justify-between">
            <span className="font-medium">{p.name} <span className="text-xs text-slate-400">({p.items.reduce((n, i) => n + (state.segments.find((s) => s.id === i.segment_id)?.pixel_count ?? 0), 0)} px)</span></span>
            <button className="btn btn-danger" onClick={async () => { await api.del(`/api/paths/${p.id}`); refresh(); }}>✕</button>
          </div>
          <div className="space-y-1">
            {p.items.map((it, i) => (
              <div key={i} className="flex items-center gap-2 text-sm">
                <span className="w-5 text-slate-500">{i + 1}</span>
                <span className="flex-1">{segName(it.segment_id)} {it.reverse ? "◀" : "▶"}</span>
                <button className="btn px-3" onClick={() => move(p, i, -1)}>↑</button>
                <button className="btn px-3" onClick={() => move(p, i, 1)}>↓</button>
                <button className="btn px-3" onClick={() => save({ ...p, items: p.items.map((x, j) => (j === i ? { ...x, reverse: !x.reverse } : x)) })}>⇄</button>
                <button className="btn btn-danger px-3" onClick={() => save({ ...p, items: p.items.filter((_, j) => j !== i) })}>✕</button>
              </div>
            ))}
          </div>
          <select className="field" value="" onChange={(e) => e.target.value && save({ ...p, items: [...p.items, { segment_id: e.target.value, reverse: false }] })}>
            <option value="">+ Segment anhängen…</option>
            {state.segments.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
      ))}
    </div>
  );
}

export default function Structure() {
  return (
    <div className="mx-auto grid max-w-6xl gap-4 p-4 lg:grid-cols-2">
      <Paths />
      <Groups />
    </div>
  );
}

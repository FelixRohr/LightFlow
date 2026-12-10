import { useState } from "react";
import { api } from "../api";
import { useApp } from "../store";
import type { Playlist, PlaylistItem, Scene } from "../types";

export default function Playlists() {
  const { state, refresh } = useApp();
  const [sel, setSel] = useState<string | null>(null);
  const [name, setName] = useState("");
  if (!state) return null;
  const scenes: Scene[] = [...state.presets, ...state.scenes];
  const pl = state.playlists.find((p) => p.id === sel);
  const running = state.playlist?.id === sel;

  const save = async (p: Playlist, ch: Partial<Playlist>) => {
    await api.put(`/api/playlists/${p.id}`, { ...p, ...ch });
    refresh();
  };
  const setItem = (p: Playlist, i: number, ch: Partial<PlaylistItem>) => save(p, { items: p.items.map((it, j) => (j === i ? { ...it, ...ch } : it)) });
  const move = (p: Playlist, i: number, d: number) => {
    const items = [...p.items];
    const j = i + d;
    if (j < 0 || j >= items.length) return;
    [items[i], items[j]] = [items[j], items[i]];
    save(p, { items });
  };
  const sceneName = (id: string) => scenes.find((s) => s.id === id)?.name ?? "(gelöscht)";

  return (
    <div className="mx-auto grid max-w-5xl gap-4 p-4 md:grid-cols-3">
      <div className="card space-y-2">
        <div className="label">Playlists</div>
        <div className="flex gap-2">
          <input className="field" placeholder="Neue Playlist" value={name} onChange={(e) => setName(e.target.value)} />
          <button className="btn btn-primary" disabled={!name.trim()} onClick={async () => {
            const p = await api.post<Playlist>("/api/playlists", { name: name.trim(), items: [] });
            setName(""); setSel(p.id); refresh();
          }}>＋</button>
        </div>
        {state.playlists.map((p) => (
          <button key={p.id} className={`btn w-full justify-between text-left ${p.id === sel ? "btn-primary" : ""}`} onClick={() => setSel(p.id)}>
            <span>{p.name}</span>
            <span className="text-xs opacity-70">{state.playlist?.id === p.id ? "● läuft" : `${p.items.length} Szenen`}</span>
          </button>
        ))}
        {!state.playlists.length && <p className="text-xs text-slate-500">Noch keine Playlists.</p>}
      </div>

      <div className="card space-y-3 md:col-span-2">
        {!pl && <p className="text-slate-400">Playlist links wählen oder neu anlegen.</p>}
        {pl && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <input key={pl.id} className="field flex-1" defaultValue={pl.name} onBlur={(e) => e.target.value.trim() && e.target.value !== pl.name && save(pl, { name: e.target.value.trim() })} />
              {running
                ? <button className="btn btn-danger" onClick={async () => { await api.post("/api/playlists/stop"); refresh(); }}>■ Stop</button>
                : <button className="btn btn-primary" disabled={!pl.items.length} onClick={async () => { await api.post(`/api/playlists/${pl.id}/play`); refresh(); }}>▶ Start</button>}
              <button className="btn btn-danger" onClick={async () => { await api.del(`/api/playlists/${pl.id}`); setSel(null); refresh(); }}>Löschen</button>
            </div>
            <div className="flex gap-4 text-sm">
              <label className="flex items-center gap-2"><input type="checkbox" className="h-5 w-5" checked={pl.loop} onChange={(e) => save(pl, { loop: e.target.checked })} />Wiederholen</label>
              <label className="flex items-center gap-2"><input type="checkbox" className="h-5 w-5" checked={pl.shuffle} onChange={(e) => save(pl, { shuffle: e.target.checked })} />Zufällig</label>
            </div>
            <div className="space-y-2">
              {pl.items.map((it, i) => (
                <div key={i} className={`flex flex-wrap items-center gap-2 rounded-xl bg-slate-800/60 p-2 ${running && state.playlist?.index === i ? "ring-2 ring-emerald-500" : ""}`}>
                  <span className="w-6 text-center text-slate-400">{i + 1}</span>
                  <span className="min-w-24 flex-1 font-medium">{sceneName(it.scene_id)}</span>
                  <input type="number" min={1} className="field !w-20" value={it.duration} onChange={(e) => setItem(pl, i, { duration: Math.max(1, Number(e.target.value)) })} />
                  <select className="field !w-auto" value={it.unit} onChange={(e) => setItem(pl, i, { unit: e.target.value as PlaylistItem["unit"] })}>
                    <option value="seconds">Sekunden</option>
                    <option value="beats">Beats</option>
                  </select>
                  <button className="btn" onClick={() => move(pl, i, -1)}>↑</button>
                  <button className="btn" onClick={() => move(pl, i, 1)}>↓</button>
                  <button className="btn btn-danger" onClick={() => save(pl, { items: pl.items.filter((_, j) => j !== i) })}>✕</button>
                </div>
              ))}
            </div>
            <select className="field" value="" onChange={(e) => e.target.value && save(pl, { items: [...pl.items, { scene_id: e.target.value, duration: 30, unit: "seconds" }] })}>
              <option value="">＋ Szene hinzufügen…</option>
              {scenes.map((s) => <option key={s.id} value={s.id}>{s.category} · {s.name}</option>)}
            </select>
          </>
        )}
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "../api";
import Viewer3D from "../components/Viewer3D";
import { live, useApp, useLive } from "../store";
import type { Scene } from "../types";

export default function Console() {
  const { state, refresh } = useApp();
  useLive();
  const [sel, setSel] = useState<string | null>(null);
  const [instant, setInstant] = useState(false);
  const [plId, setPlId] = useState("");

  useEffect(() => () => { api.del("/api/preview").catch(() => {}); }, []);

  if (!state) return null;
  const all: Scene[] = [...state.presets.filter((p) => p.id !== "black"), ...state.scenes];
  const cats = [...new Set(all.map((s) => s.category || "Eigene"))];
  const black = state.presets.find((p) => p.id === "black")!;
  const liveId = state.active_scene?.id;
  const selScene = all.find((s) => s.id === sel);
  const pl = live.playlist;

  const go = async (id: string) => { await api.post(`/api/scenes/${id}/activate`); refresh(); };
  const tap = async (id: string) => {
    setSel(id);
    if (instant) await go(id);
    else await api.post(`/api/scenes/${id}/preview`);
  };
  const setLive = (body: object) => api.post("/api/live", body);

  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-3 p-3">
      <div className="grid gap-3 md:grid-cols-2">
        {([["preview", "Vorschau", selScene?.name ?? "– Pad antippen –"], ["output", "Live Ausgang", state.active_scene?.name ?? ""]] as const).map(([src, title, name]) => (
          <div key={src} className={`overflow-hidden rounded-2xl border ${src === "output" ? "border-emerald-700" : "border-violet-700"}`}>
            <div className="flex items-center justify-between bg-slate-900 px-3 py-1 text-sm">
              <span className="font-semibold">{title}</span>
              <span className="text-slate-400">{name}</span>
            </div>
            <div className="relative h-56 md:h-72"><Viewer3D source={src} showPaths={false} showLabels={false} pointSize={0.09} /></div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-2 md:grid-cols-6">
        <button
          disabled={!sel} onClick={() => sel && go(sel)}
          className="btn btn-primary col-span-2 h-16 text-xl font-bold disabled:opacity-40"
        >
          ▶ GO{selScene ? ` – ${selScene.name}` : ""}
        </button>
        <button className={`btn h-16 ${instant ? "btn-primary" : ""}`} onClick={() => setInstant(!instant)}>
          Sofort starten<br /><span className="text-xs">{instant ? "an" : "aus"}</span>
        </button>
        <button className={`btn h-16 ${state.blackout ? "btn-danger" : ""}`} onClick={async () => { await setLive({ blackout: !state.blackout }); refresh(); }}>
          {state.blackout ? "Blackout aus" : "Blackout"}
        </button>
        <button className="btn h-16" onClick={() => go(black.id)}>Black</button>
        <div className="card flex flex-col justify-center">
          <span className="label">Master</span>
          <input type="range" min={0} max={1} step={0.01} defaultValue={state.settings.master_brightness} onChange={(e) => setLive({ master: Number(e.target.value) })} />
        </div>
      </div>

      <div className="card flex flex-wrap items-center gap-2">
        <span className="label">Playlist</span>
        <select className="field !w-auto" value={pl?.id ?? plId} onChange={(e) => setPlId(e.target.value)}>
          <option value="">– wählen –</option>
          {state.playlists.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <button className="btn btn-primary" disabled={!(plId || pl)} onClick={async () => { await api.post(`/api/playlists/${pl?.id ?? plId}/play`); refresh(); }}>▶ Start</button>
        <button className="btn" disabled={!pl} onClick={() => api.post("/api/playlists/prev")}>⏮</button>
        <button className="btn" disabled={!pl} onClick={() => api.post("/api/playlists/next")}>⏭</button>
        <button className="btn btn-danger" disabled={!pl} onClick={async () => { await api.post("/api/playlists/stop"); refresh(); }}>■ Stop</button>
        {pl && <span className="text-sm text-slate-300">{pl.name}: {pl.index + 1}/{pl.count} · noch {pl.remaining}{pl.unit === "beats" ? " Beats" : " s"}</span>}
        <span className="ml-auto flex items-center gap-2 text-sm text-slate-400">
          {live.audio?.bpm ? `${live.audio.bpm} BPM` : "– BPM"}
          <span className={`inline-block h-4 w-4 rounded-full ${live.audio?.beat_env && live.audio.beat_env > 0.5 ? "bg-fuchsia-400" : "bg-slate-700"}`} />
        </span>
      </div>

      {cats.map((cat) => (
        <section key={cat}>
          <div className="label mb-1">{cat}</div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6">
            {all.filter((s) => (s.category || "Eigene") === cat).map((s) => (
              <button
                key={s.id} onClick={() => tap(s.id)} title={s.description}
                className={`btn h-16 flex-col text-sm ${s.id === sel ? "ring-2 ring-violet-400" : ""} ${s.id === liveId ? "btn-primary" : ""}`}
              >
                {s.name}
                {s.id === liveId && <span className="text-[10px] opacity-80">● live</span>}
              </button>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

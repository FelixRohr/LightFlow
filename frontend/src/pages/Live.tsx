import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { live, useApp, useLive } from "../store";
import type { EffectDef, LayerSpec, Params, Scene, Target } from "../types";

const BAND_LABELS: Record<string, string> = { sub_bass: "Sub Bass", low_mid: "Low Mid", mid: "Mid", high: "High", treble: "Treble" };

function Meters() {
  useLive();
  const a = live.audio;
  if (!a) return null;
  return (
    <div className="card">
      <div className="mb-2 flex items-center justify-between">
        <span className="label">Audio</span>
        <span className="flex items-center gap-2 text-sm">
          {a.bpm ? `${a.bpm} BPM` : "– BPM"}
          <Dot on={a.kick_env > 0.5} label="Kick" />
          <Dot on={a.snare_env > 0.5} label="Snare" />
          <Dot on={a.beat_env > 0.5} label="Beat" />
        </span>
      </div>
      <div className="flex h-24 items-end gap-1">
        {Object.entries(a.bands).map(([k, v]) => (
          <div key={k} className="flex flex-1 flex-col items-center gap-1">
            <div className="flex h-20 w-full items-end rounded bg-slate-800">
              <div className="w-full rounded bg-violet-500" style={{ height: `${v * 100}%` }} />
            </div>
            <span className="text-[10px] text-slate-400">{BAND_LABELS[k]}</span>
          </div>
        ))}
        <div className="flex flex-1 flex-col items-center gap-1">
          <div className="flex h-20 w-full items-end rounded bg-slate-800">
            <div className="w-full rounded bg-emerald-500" style={{ height: `${a.energy * 100}%` }} />
          </div>
          <span className="text-[10px] text-slate-400">Energy</span>
        </div>
      </div>
      <div className="mt-2 flex h-10 items-end gap-px">
        {a.spectrum.map((v, i) => (
          <div key={i} className="flex-1 bg-fuchsia-500/70" style={{ height: `${Math.max(2, v * 100)}%` }} />
        ))}
      </div>
    </div>
  );
}

const Dot = ({ on, label }: { on: boolean; label: string }) => (
  <span className={`rounded px-1.5 text-[10px] ${on ? "bg-fuchsia-500 text-white" : "bg-slate-800 text-slate-500"}`}>{label}</span>
);

function ParamEditor({ def, params, onChange }: { def?: EffectDef; params: Params; onChange: (p: Params) => void }) {
  if (!def) return null;
  return (
    <div className="space-y-1">
      {Object.entries(def.params).map(([k, spec]) => {
        const val = params[k] ?? spec.default;
        if (typeof spec.default === "boolean")
          return (
            <label key={k} className="flex items-center justify-between py-1 text-sm">
              {spec.label}
              <input type="checkbox" className="h-6 w-6" checked={!!val} onChange={(e) => onChange({ ...params, [k]: e.target.checked })} />
            </label>
          );
        return (
          <label key={k} className="block text-xs text-slate-400">
            {spec.label}: <span className="text-slate-200">{Number(val).toFixed(2)}</span>
            <input type="range" min={spec.min} max={spec.max} step={(spec.max - spec.min) / 100} value={Number(val)} onChange={(e) => onChange({ ...params, [k]: Number(e.target.value) })} />
          </label>
        );
      })}
    </div>
  );
}

function LayerPicker({ title, defs, layer, onChange }: { title: string; defs: EffectDef[]; layer: LayerSpec; onChange: (l: LayerSpec) => void }) {
  const def = defs.find((d) => d.id === layer.type);
  return (
    <div className="card space-y-2">
      <div className="label">{title}</div>
      <div className="flex flex-wrap gap-2">
        {defs.map((d) => (
          <button key={d.id} onClick={() => onChange({ type: d.id, params: {} })} className={`btn ${d.id === layer.type ? "btn-primary" : ""}`}>
            {d.label}
          </button>
        ))}
      </div>
      <ParamEditor def={def} params={layer.params} onChange={(params) => onChange({ ...layer, params })} />
    </div>
  );
}

function Targets({ scene, onChange }: { scene: Scene; onChange: (t: Target[]) => void }) {
  const { state } = useApp();
  if (!state) return null;
  const has = (k: Target["kind"], id: string | null) => scene.targets.some((t) => t.kind === k && t.id === id);
  const toggle = (k: Target["kind"], id: string | null) => {
    let t = scene.targets.filter((x) => !(x.kind === k && x.id === id));
    if (t.length === scene.targets.length) t = [...t.filter((x) => x.kind !== "all"), { kind: k, id }];
    if (k === "all" && has("all", null)) return;
    if (k === "all") t = [{ kind: "all", id: null }];
    onChange(t.length ? t : [{ kind: "all", id: null }]);
  };
  const chip = (k: Target["kind"], id: string | null, name: string) => (
    <button key={`${k}${id}`} onClick={() => toggle(k, id)} className={`btn ${has(k, id) ? "btn-primary" : ""}`}>
      {name}
    </button>
  );
  return (
    <div className="card space-y-2">
      <div className="label">Ziel</div>
      <div className="flex flex-wrap gap-2">
        {chip("all", null, "Gesamte Installation")}
        {state.groups.map((g) => chip("group", g.id, `▣ ${g.name}`))}
        {state.paths.map((p) => chip("path", p.id, `⇢ ${p.name}`))}
        {state.segments.map((s) => chip("segment", s.id, s.name))}
      </div>
    </div>
  );
}

export default function Live() {
  const { state, catalog, refresh } = useApp();
  const [scene, setScene] = useState<Scene | null>(state?.active_scene ?? null);
  const [name, setName] = useState("");
  const timer = useRef<number>(0);

  const activeId = state?.active_scene?.id;
  useEffect(() => {
    // follow scene changes triggered elsewhere (console, playlist)
    if (state?.active_scene && state.active_scene.id !== scene?.id) setScene(state.active_scene);
  }, [state, scene, activeId]);

  const push = useCallback((s: Scene) => {
    setScene(s);
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => api.put("/api/live/scene", s), 120);
  }, []);

  if (!state || !catalog || !scene) return null;

  const activate = async (id: string) => setScene(await api.post<Scene>(`/api/scenes/${id}/activate`));
  const setLive = (body: object) => api.post("/api/live", body);
  const e = scene.effect;

  return (
    <div className="mx-auto max-w-6xl space-y-4 p-4">
      <section>
        <div className="label mb-2">Quick Presets</div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
          {state.presets.filter((p) => p.category === "Quick").map((p) => (
            <button key={p.id} onClick={() => activate(p.id)} className={`btn h-16 text-base ${state.active_scene?.id === p.id && scene.id === p.id ? "btn-primary" : ""} ${p.id === "black" ? "border border-slate-600" : ""}`}>
              {p.name}
            </button>
          ))}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="card space-y-2">
          <label className="block"><span className="label">Master</span>
            <input type="range" min={0} max={1} step={0.01} defaultValue={state.settings.master_brightness} onChange={(ev) => setLive({ master: Number(ev.target.value) })} />
          </label>
          <label className="block"><span className="label">Helligkeit (Szene)</span>
            <input type="range" min={0} max={1} step={0.01} value={scene.brightness} onChange={(ev) => { const v = Number(ev.target.value); setScene({ ...scene, brightness: v }); setLive({ brightness: v }); }} />
          </label>
          <label className="block"><span className="label">Speed {scene.speed.toFixed(2)}×</span>
            <input type="range" min={0} max={4} step={0.05} value={scene.speed} onChange={(ev) => { const v = Number(ev.target.value); setScene({ ...scene, speed: v }); setLive({ speed: v }); }} />
          </label>
          <button className={`btn w-full ${state.blackout ? "btn-danger" : ""}`} onClick={async () => { await setLive({ blackout: !state.blackout }); refresh(); }}>
            {state.blackout ? "Blackout aufheben" : "Blackout"}
          </button>
        </div>
        <div className="md:col-span-2"><Meters /></div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <LayerPicker title="Motion" defs={catalog.motion} layer={e.motion} onChange={(motion) => push({ ...scene, effect: { ...e, motion } })} />
        <LayerPicker title="Color" defs={catalog.color} layer={e.color} onChange={(color) => push({ ...scene, effect: { ...e, color } })} />
        <LayerPicker title="Audio" defs={catalog.audio} layer={e.audio} onChange={(audio) => push({ ...scene, effect: { ...e, audio } })} />
        <div className="card space-y-2">
          <div className="label">Overlays</div>
          <div className="flex flex-wrap gap-2">
            {catalog.overlay.map((d) => {
              const on = e.overlays.some((o) => o.type === d.id);
              return (
                <button key={d.id} className={`btn ${on ? "btn-primary" : ""}`}
                  onClick={() => push({ ...scene, effect: { ...e, overlays: on ? e.overlays.filter((o) => o.type !== d.id) : [...e.overlays, { type: d.id, params: {} }] } })}>
                  {d.label}
                </button>
              );
            })}
          </div>
          {e.overlays.map((o, i) => (
            <div key={o.type} className="border-t border-slate-800 pt-2">
              <div className="text-sm">{catalog.overlay.find((d) => d.id === o.type)?.label}</div>
              <ParamEditor def={catalog.overlay.find((d) => d.id === o.type)} params={o.params}
                onChange={(params) => push({ ...scene, effect: { ...e, overlays: e.overlays.map((x, j) => (j === i ? { ...x, params } : x)) } })} />
            </div>
          ))}
          <div className="flex items-center gap-3 pt-2">
            <span className="label">Farben</span>
            {scene.colors.map((c, i) => (
              <input key={i} type="color" value={c} className="h-10 w-14 rounded bg-transparent"
                onChange={(ev) => push({ ...scene, colors: scene.colors.map((x, j) => (j === i ? ev.target.value : x)) })} />
            ))}
            <span className="text-xs text-slate-500">(für „Custom“)</span>
          </div>
        </div>
        <Targets scene={scene} onChange={(targets) => push({ ...scene, targets })} />
        <div className="card space-y-2">
          <div className="label">Szene speichern</div>
          <div className="flex gap-2">
            <input className="field" placeholder="Name" value={name} onChange={(ev) => setName(ev.target.value)} />
            <button className="btn btn-primary" disabled={!name.trim()} onClick={async () => {
              const { id: _id, builtin: _b, ...rest } = scene;
              await api.post("/api/scenes", { ...rest, name: name.trim(), category: "Eigene" });
              setName("");
              refresh();
            }}>Speichern</button>
          </div>
          <div className="space-y-2 pt-2">
            {state.scenes.map((s) => (
              <div key={s.id} className="flex gap-2">
                <button className="btn flex-1 text-left" onClick={() => activate(s.id)}>{s.name}</button>
                <button className="btn btn-danger" onClick={async () => { await api.del(`/api/scenes/${s.id}`); refresh(); }}>✕</button>
              </div>
            ))}
            {!state.scenes.length && <p className="text-xs text-slate-500">Noch keine eigenen Szenen.</p>}
          </div>
        </div>
      </section>
    </div>
  );
}

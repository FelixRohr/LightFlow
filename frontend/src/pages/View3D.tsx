import { useState } from "react";
import { api } from "../api";
import Viewer3D, { type Transform } from "../components/Viewer3D";
import { useApp } from "../store";
import type { Segment } from "../types";

function Num({ label, value, onCommit, step = 0.1 }: { label: string; value: number; onCommit: (v: number) => void; step?: number }) {
  const [draft, setDraft] = useState<string | null>(null);
  const commit = () => {
    if (draft !== null && draft.trim() !== "" && Number.isFinite(Number(draft)) && Number(draft) !== value) onCommit(Number(draft));
    setDraft(null);
  };
  return (
    <label className="block text-xs text-slate-400">
      {label}
      <input
        type="number" step={step} className="field"
        value={draft ?? String(Math.round(value * 1000) / 1000)}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
      />
    </label>
  );
}

export default function View3D() {
  const { state, refresh } = useApp();
  const [selected, setSelected] = useState<string | null>(null);
  const [mode, setMode] = useState<"translate" | "rotate">("translate");
  const [snap, setSnap] = useState(true);
  const [edit, setEdit] = useState(true);
  const [showPaths, setShowPaths] = useState(true);
  const [showGroups, setShowGroups] = useState(false);
  const [showLabels, setShowLabels] = useState(true);
  const seg = state?.segments.find((s) => s.id === selected) ?? null;

  const save = async (s: Segment, changes: Partial<Segment>) => {
    await api.put(`/api/segments/${s.id}`, { ...s, ...changes });
    await refresh();
  };
  const onTransform = (id: string, t: Transform) => {
    const s = state?.segments.find((x) => x.id === id);
    if (s) save(s, t);
  };
  const setPos = (s: Segment, i: number, v: number) => save(s, { position: s.position.map((p, j) => (j === i ? v : p)) });

  return (
    <div className="flex h-full min-h-[32rem] flex-col md:flex-row">
      <div className="relative min-h-80 flex-1">
        <Viewer3D
          source="output" editable={edit} selectedId={selected} onSelect={setSelected}
          mode={mode} snap={snap} onTransform={onTransform}
          showPaths={showPaths} showGroups={showGroups} showLabels={showLabels}
        />
        <div className="absolute left-2 top-2 flex flex-wrap gap-2">
          <button className={`btn ${edit ? "btn-primary" : ""}`} onClick={() => setEdit(!edit)}>Editor</button>
          {edit && (
            <>
              <button className={`btn ${mode === "translate" ? "btn-primary" : ""}`} onClick={() => setMode("translate")}>Verschieben</button>
              <button className={`btn ${mode === "rotate" ? "btn-primary" : ""}`} onClick={() => setMode("rotate")}>Drehen</button>
              <button className={`btn ${snap ? "btn-primary" : ""}`} onClick={() => setSnap(!snap)}>Raster</button>
            </>
          )}
          <button className={`btn ${showLabels ? "btn-primary" : ""}`} onClick={() => setShowLabels(!showLabels)}>Namen</button>
          <button className={`btn ${showPaths ? "btn-primary" : ""}`} onClick={() => setShowPaths(!showPaths)}>Pfade</button>
          <button className={`btn ${showGroups ? "btn-primary" : ""}`} onClick={() => setShowGroups(!showGroups)}>Gruppen</button>
        </div>
        <div className="pointer-events-none absolute bottom-2 left-2 text-xs text-slate-500">
          Segment anklicken · Orbit: ziehen · Pan: Rechtsklick / 2 Finger · Zoom: Rad / Pinch · Z = Höhe
        </div>
      </div>

      {edit && (
        <aside className="max-h-[50vh] shrink-0 space-y-3 overflow-auto border-t border-slate-800 bg-slate-950 p-3 md:max-h-none md:w-72 md:border-l md:border-t-0">
          <div className="label">Segmente</div>
          <div className="flex flex-wrap gap-2">
            {state?.segments.map((s) => (
              <button key={s.id} className={`btn ${s.id === selected ? "btn-primary" : ""}`} onClick={() => setSelected(s.id === selected ? null : s.id)}>
                {s.name}
              </button>
            ))}
            {!state?.segments.length && <p className="text-xs text-slate-500">Lege zuerst Segmente unter „Pfade &amp; Gruppen“ bzw. im Mapper an.</p>}
          </div>
          {seg && (
            <div className="space-y-3">
              <div className="font-semibold">{seg.name}</div>
              <div className="label">Ausrichtung</div>
              <div className="grid grid-cols-2 gap-2">
                <button className="btn" onClick={() => save(seg, { rotation_x: 0, rotation_y: 0 })}>Flach (Boden)</button>
                <button className="btn" onClick={() => save(seg, { rotation_x: 0, rotation_y: 0, position: [seg.position[0], seg.position[1], Math.max(seg.position[2], 2.5)] })}>An der Decke</button>
                <button className="btn" onClick={() => save(seg, { rotation_x: 0, rotation_y: -90 })}>Aufrecht</button>
                <button className="btn" onClick={() => save(seg, { rotation_x: 0, rotation_y: 90, position: [seg.position[0], seg.position[1], Math.max(seg.position[2], 2.5)] })}>Hängend (senkrecht)</button>
              </div>
              <div className="label">Position (m)</div>
              <div className="grid grid-cols-3 gap-2">
                <Num key={`x${seg.id}${seg.position[0]}`} label="X" value={seg.position[0]} onCommit={(v) => setPos(seg, 0, v)} />
                <Num key={`y${seg.id}${seg.position[1]}`} label="Y" value={seg.position[1]} onCommit={(v) => setPos(seg, 1, v)} />
                <Num key={`z${seg.id}${seg.position[2]}`} label="Z (Höhe)" value={seg.position[2]} onCommit={(v) => setPos(seg, 2, v)} />
              </div>
              <div className="label">Rotation (°)</div>
              <div className="grid grid-cols-3 gap-2">
                <Num key={`rx${seg.id}${seg.rotation_x}`} step={5} label="Roll" value={seg.rotation_x ?? 0} onCommit={(v) => save(seg, { rotation_x: v })} />
                <Num key={`ry${seg.id}${seg.rotation_y}`} step={5} label="Neigung" value={seg.rotation_y ?? 0} onCommit={(v) => save(seg, { rotation_y: v })} />
                <Num key={`rz${seg.id}${seg.rotation}`} step={5} label="Drehung" value={seg.rotation} onCommit={(v) => save(seg, { rotation: v })} />
              </div>
              <p className="text-xs text-slate-500">Neigung −90° = aufrecht, +90° = senkrecht nach unten hängend; „An der Decke“ = waagerecht auf Deckenhöhe (Z). Der Streifenanfang liegt am Positionspunkt.</p>
            </div>
          )}
        </aside>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../store";
import type { AudioDevice, Device, Found, Interface, Protocol } from "../types";

const PROTOCOLS: Protocol[] = ["artnet", "ddp", "wled", "sacn"];
const PROTO_LABEL: Record<Protocol, string> = { artnet: "Art-Net", ddp: "DDP", wled: "WLED Sync", sacn: "sACN" };

function Picker<T extends { id: string }>({ items, selected, onSelect, render }: { items: T[]; selected: string | null; onSelect: (id: string | null) => void; render: (i: T) => React.ReactNode }) {
  return (
    <div className="space-y-2">
      {items.map((i) => (
        <button key={i.id} onClick={() => onSelect(i.id === selected ? null : i.id)} className={`btn w-full text-left ${i.id === selected ? "btn-primary" : ""}`}>
          {render(i)}
        </button>
      ))}
    </div>
  );
}

function Devices() {
  const { state, refresh } = useApp();
  const [found, setFound] = useState<Found[]>([]);
  const [scanning, setScanning] = useState(false);
  const blank = { name: "", ip: "", protocol: "artnet" as Protocol, controller_type: "generic", pixel_count: 0 };
  const [form, setForm] = useState(blank);
  const [editing, setEditing] = useState<string | null>(null);

  useEffect(() => {
    const load = () => api.get<{ scanning: boolean; results: Found[] }>("/api/discovery").then((d) => { setFound(d.results); setScanning(d.scanning); });
    load();
    const t = setInterval(() => { load(); refresh(); }, 4000);
    return () => clearInterval(t);
  }, [refresh]);

  if (!state) return null;
  const known = new Set(state.devices.map((d) => `${d.protocol}:${d.ip}`));
  const save = async () => {
    const body = { ...form, pixel_count: Number(form.pixel_count) };
    if (editing) await api.put(`/api/devices/${editing}`, { ...body, id: editing });
    else await api.post("/api/devices", body);
    setForm(blank);
    setEditing(null);
    refresh();
  };

  return (
    <div className="card space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Geräte</h2>
        <button className="btn" onClick={() => api.post("/api/discovery/scan")}>↻ Scan</button>
      </div>
      <p className="text-xs text-slate-400">
        {scanning ? "Suche läuft im Hintergrund (WLED, Art-Net, DDP, sACN)." : "Discovery pausiert – zuerst ein Netzwerk-Interface wählen. Manuelle Eingabe ist immer möglich."}
      </p>
      {state.devices.map((d: Device) => (
        <div key={d.id} className="flex items-center gap-3 rounded-xl bg-slate-800/60 p-3">
          <span className={`h-3 w-3 rounded-full ${d.online ? "bg-emerald-400" : d.online === false ? "bg-red-500" : "bg-slate-500"}`} title={d.online ? "online" : "offline"} />
          <div className="min-w-0 flex-1 text-sm">
            <div className="font-medium">{d.name}</div>
            <div className="text-xs text-slate-400">{d.ip} · {PROTO_LABEL[d.protocol]} · {d.controller_type} · {d.pixel_count} px</div>
          </div>
          <button className="btn" onClick={() => { setEditing(d.id); setForm({ name: d.name, ip: d.ip, protocol: d.protocol, controller_type: d.controller_type, pixel_count: d.pixel_count }); }}>Edit</button>
          <button className="btn btn-danger" onClick={async () => { await api.del(`/api/devices/${d.id}`); refresh(); }}>✕</button>
        </div>
      ))}
      {found.filter((f) => !known.has(`${f.protocol}:${f.ip}`)).length > 0 && <div className="label">Gefunden</div>}
      {found.filter((f) => !known.has(`${f.protocol}:${f.ip}`)).map((f) => (
        <div key={`${f.protocol}${f.ip}`} className="flex items-center gap-3 rounded-xl border border-dashed border-slate-700 p-3 text-sm">
          <div className="flex-1">{f.name} <span className="text-xs text-slate-400">{f.ip} · {PROTO_LABEL[f.protocol]} {f.pixel_count ? `· ${f.pixel_count} px` : ""}</span></div>
          <button className="btn btn-primary" onClick={async () => { await api.post("/api/devices", { name: f.name, ip: f.ip, protocol: f.protocol, controller_type: f.controller_type, pixel_count: f.pixel_count ?? 0 }); refresh(); }}>Hinzufügen</button>
        </div>
      ))}
      <div className="label pt-2">{editing ? "Gerät bearbeiten" : "Manuell hinzufügen"}</div>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
        <input className="field" placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <input className="field" placeholder="IP-Adresse" value={form.ip} onChange={(e) => setForm({ ...form, ip: e.target.value })} />
        <select className="field" value={form.protocol} onChange={(e) => setForm({ ...form, protocol: e.target.value as Protocol })}>
          {PROTOCOLS.map((p) => <option key={p} value={p}>{PROTO_LABEL[p]}</option>)}
        </select>
        <input className="field" placeholder="Controller-Typ" value={form.controller_type} onChange={(e) => setForm({ ...form, controller_type: e.target.value })} />
        <input className="field" type="number" placeholder="Pixel" value={form.pixel_count} onChange={(e) => setForm({ ...form, pixel_count: Number(e.target.value) })} />
      </div>
      <div className="flex gap-2">
        <button className="btn btn-primary" disabled={!form.name || !form.ip} onClick={save}>{editing ? "Speichern" : "Hinzufügen"}</button>
        {editing && <button className="btn" onClick={() => { setEditing(null); setForm(blank); }}>Abbrechen</button>}
      </div>
    </div>
  );
}

export default function Setup() {
  const { state, refresh } = useApp();
  const [audio, setAudio] = useState<AudioDevice[]>([]);
  const [ifaces, setIfaces] = useState<Interface[]>([]);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api.get<AudioDevice[]>("/api/audio/devices").then(setAudio);
    api.get<Interface[]>("/api/network/interfaces").then(setIfaces);
  }, []);
  if (!state) return null;

  return (
    <div className="mx-auto grid max-w-6xl gap-4 p-4 lg:grid-cols-2">
      <div className="card space-y-3">
        <h2 className="text-lg font-semibold">Audio-Eingang</h2>
        <p className="text-xs text-slate-400">Der Eingang wird nur manuell gewählt und nie automatisch gewechselt (ALSA / PulseAudio / PipeWire).</p>
        <Picker items={audio} selected={state.settings.audio_device}
          onSelect={async (id) => { const r = await api.post<{ error: string | null }>("/api/audio/select", { id }); setErr(r.error); refresh(); }}
          render={(d) => <><div>{d.name}</div><div className="text-xs opacity-70">{d.api} · {d.channels} ch · {d.samplerate} Hz</div></>} />
        {err && <p className="text-sm text-red-400">{err}</p>}
      </div>
      <div className="card space-y-3">
        <h2 className="text-lg font-semibold">Netzwerk-Interface</h2>
        <p className="text-xs text-slate-400">Alle Ausgaben und die Geräte-Suche nutzen ausschließlich dieses Interface.</p>
        <Picker items={ifaces.map((i) => ({ ...i, id: i.name }))} selected={state.settings.network_interface}
          onSelect={async (id) => { await api.post("/api/network/select", { id }); refresh(); }}
          render={(i) => <><div className="font-mono">{i.name}</div><div className="text-xs opacity-70">{i.ip} · {i.mac ?? "–"}{i.up ? "" : " · down"}</div></>} />
        {state.output_error && <p className="text-sm text-amber-400">{state.output_error}</p>}
      </div>
      <div className="lg:col-span-2"><Devices /></div>
    </div>
  );
}

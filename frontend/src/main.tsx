import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import { AppProvider, live, useApp, useLive } from "./store";
import Live from "./pages/Live";
import Mapper from "./pages/Mapper";
import View3D from "./pages/View3D";
import Structure from "./pages/Structure";
import Setup from "./pages/Setup";
import Console from "./pages/Console";
import Playlists from "./pages/Playlists";

const TABS = [
  { id: "live", label: "Live", icon: "▶", el: <Live /> },
  { id: "console", label: "Konsole", icon: "◉", el: <Console /> },
  { id: "playlists", label: "Playlists", icon: "☰", el: <Playlists /> },
  { id: "mapper", label: "2D Mapper", icon: "▦", el: <Mapper /> },
  { id: "3d", label: "3D", icon: "◈", el: <View3D /> },
  { id: "paths", label: "Pfade & Gruppen", icon: "⇢", el: <Structure /> },
  { id: "setup", label: "Setup", icon: "⚙", el: <Setup /> },
];

function Status() {
  useLive();
  const { state } = useApp();
  return (
    <div className="flex items-center gap-3 text-xs text-slate-400">
      <span className={live.connected ? "text-emerald-400" : "text-red-400"}>● {live.connected ? "verbunden" : "getrennt"}</span>
      <span>{live.fps.toFixed(0)} FPS</span>
      <span>{state?.total_pixels ?? 0} px</span>
      {live.audio?.bpm && <span>{live.audio.bpm} BPM</span>}
      <span className={`inline-block h-3 w-3 rounded-full ${live.audio?.beat ? "bg-fuchsia-400" : "bg-slate-700"}`} />
    </div>
  );
}

function App() {
  const [tab, setTab] = useState("live");
  const { state } = useApp();
  return (
    <div className="flex h-full flex-col md:flex-row">
      <nav className="order-last flex shrink-0 justify-around border-t border-slate-800 bg-slate-950 md:order-first md:w-48 md:flex-col md:justify-start md:gap-1 md:border-r md:border-t-0 md:p-3">
        <div className="hidden pb-4 text-xl font-bold tracking-tight md:block">
          Light<span className="text-violet-400">Flow</span>
        </div>
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 text-xs md:flex-none md:flex-row md:justify-start md:gap-3 md:rounded-xl md:px-3 md:text-sm ${tab === t.id ? "bg-violet-600/30 text-violet-200" : "text-slate-400"}`}
          >
            <span className="text-lg">{t.icon}</span>
            {t.label}
          </button>
        ))}
      </nav>
      <main className="flex min-h-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-4 py-2">
          <span className="font-semibold md:hidden">LightFlow</span>
          <Status />
        </header>
        {state && (!state.settings.audio_device || !state.settings.network_interface) && tab !== "setup" && (
          <button onClick={() => setTab("setup")} className="bg-amber-900/60 px-4 py-2 text-left text-sm text-amber-200">
            {!state.settings.network_interface ? "Kein Netzwerk-Interface gewählt – Ausgabe pausiert. " : ""}
            {!state.settings.audio_device ? "Kein Audio-Eingang gewählt. " : ""}
            → Setup
          </button>
        )}
        <div className="min-h-0 flex-1 overflow-auto">{state ? TABS.find((t) => t.id === tab)!.el : <p className="p-6">Lade…</p>}</div>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AppProvider>
      <App />
    </AppProvider>
  </StrictMode>,
);

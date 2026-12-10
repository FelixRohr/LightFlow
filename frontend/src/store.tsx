import { createContext, useCallback, useContext, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { api } from "./api";
import type { AppState, Audio, Catalog, Geometry, PlaylistStatus } from "./types";

function decode(b64: string, into: Uint8Array | null): Uint8Array {
  const bin = atob(b64);
  const out = into && into.length === bin.length ? into : new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/** Live telemetry (30 Hz) is kept outside React state so canvases/3D can subscribe cheaply. */
class LiveStore {
  frame: Uint8Array = new Uint8Array(0);
  preview: Uint8Array | null = null;
  playlist: PlaylistStatus | null = null;
  sceneId: string | null = null;
  blackout = false;
  audio: Audio | null = null;
  fps = 0;
  version = 0;
  connected = false;
  private listeners = new Set<() => void>();
  subscribe = (cb: () => void) => {
    this.listeners.add(cb);
    return () => { this.listeners.delete(cb); };
  };
  emit() {
    this.version++;
    this.listeners.forEach((l) => l());
  }
}
export const live = new LiveStore();
export const useLive = () => useSyncExternalStore(live.subscribe, () => live.version);

interface Ctx {
  state: AppState | null;
  geometry: Geometry | null;
  catalog: Catalog | null;
  refresh: () => Promise<void>;
}
const AppCtx = createContext<Ctx>({ state: null, geometry: null, catalog: null, refresh: async () => {} });
export const useApp = () => useContext(AppCtx);

export function AppProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AppState | null>(null);
  const [geometry, setGeometry] = useState<Geometry | null>(null);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const rev = useRef(-1);

  const refresh = useCallback(async () => {
    const [s, g] = await Promise.all([api.get<AppState>("/api/state"), api.get<Geometry>("/api/geometry")]);
    rev.current = s.revision;
    setState(s);
    setGeometry(g);
  }, []);

  useEffect(() => {
    api.get<Catalog>("/api/effects").then(setCatalog);
    refresh();
    let ws: WebSocket | null = null;
    let timer: number;
    let closed = false;
    const connect = () => {
      ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
      ws.onopen = () => { live.connected = true; live.emit(); };
      ws.onclose = () => {
        live.connected = false;
        live.emit();
        if (!closed) timer = window.setTimeout(connect, 1500);
      };
      ws.onmessage = (ev) => {
        const m = JSON.parse(ev.data);
        if (m.type === "frame") {
          live.frame = decode(m.frame, live.frame);
          live.preview = m.preview ? decode(m.preview, live.preview) : null;
          live.playlist = m.playlist ?? null;
          live.sceneId = m.scene ?? null;
          live.blackout = !!m.blackout;
          live.audio = m.audio;
          live.fps = m.fps;
          live.emit();
        } else if (m.type === "state" && m.rev !== rev.current) {
          refresh();
        }
      };
    };
    connect();
    return () => { closed = true; clearTimeout(timer); ws?.close(); };
  }, [refresh]);

  return <AppCtx.Provider value={{ state, geometry, catalog, refresh }}>{children}</AppCtx.Provider>;
}

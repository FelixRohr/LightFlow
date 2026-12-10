export type Protocol = "artnet" | "ddp" | "wled" | "sacn";

export interface Device {
  id: string;
  name: string;
  ip: string;
  protocol: Protocol;
  controller_type: string;
  pixel_count: number;
  online: boolean | null;
}

export interface Segment {
  id: string;
  name: string;
  controller: string;
  protocol: Protocol | null;
  universe: number;
  start_channel: number;
  pixel_count: number;
  direction: "forward" | "reverse";
  rotation: number; // yaw (Z)
  rotation_x: number; // roll
  rotation_y: number; // pitch: -90 upright, +90 hanging
  position: number[];
  scale: number;
  shape: "linear" | "rectangle" | "custom";
  length: number;
  width: number;
  height: number;
  points: number[][];
  color_order: string;
}

export interface Group { id: string; name: string; segment_ids: string[] }
export interface PathItem { segment_id: string; reverse: boolean }
export interface VPath { id: string; name: string; items: PathItem[] }

export type Params = Record<string, number | boolean | string>;
export interface LayerSpec { type: string; params: Params }
export interface Target { kind: "all" | "segment" | "group" | "path"; id: string | null }
export interface Scene {
  id: string;
  name: string;
  effect: { motion: LayerSpec; color: LayerSpec; audio: LayerSpec; overlays: LayerSpec[] };
  colors: string[];
  brightness: number;
  speed: number;
  targets: Target[];
  builtin: boolean;
  category: string;
  description: string;
}

export interface PlaylistItem { scene_id: string; duration: number; unit: "seconds" | "beats" }
export interface Playlist { id: string; name: string; items: PlaylistItem[]; loop: boolean; shuffle: boolean }
export interface PlaylistStatus { id: string; name: string; index: number; count: number; unit: string; remaining: number }

export interface AppState {
  revision: number;
  settings: { audio_device: string | null; network_interface: string | null; fps: number; master_brightness: number };
  devices: Device[];
  segments: Segment[];
  groups: Group[];
  paths: VPath[];
  scenes: Scene[];
  presets: Scene[];
  playlists: Playlist[];
  playlist: PlaylistStatus | null;
  active_scene: Scene | null;
  blackout: boolean;
  output_error: string | null;
  total_pixels: number;
}

export interface Geometry {
  total: number;
  segments: { id: string; name: string; offset: number; count: number; positions: number[][] }[];
}

export interface ParamSpec { default: number | boolean; min: number; max: number; label: string }
export interface EffectDef { id: string; label: string; params: Record<string, ParamSpec> }
export type Catalog = Record<"motion" | "color" | "audio" | "overlay", EffectDef[]>;

export interface Audio {
  bands: Record<string, number>;
  energy: number;
  level: number;
  kick: boolean;
  snare: boolean;
  beat: boolean;
  kick_env: number;
  snare_env: number;
  beat_env: number;
  bpm: number | null;
  confidence: number;
  spectrum: number[];
}

export interface AudioDevice { id: string; name: string; api: string; channels: number; samplerate: number }
export interface Interface { name: string; ip: string; mac: string | null; up: boolean; loopback: boolean }
export interface Found { protocol: Protocol; ip: string; name: string; controller_type: string; pixel_count?: number }

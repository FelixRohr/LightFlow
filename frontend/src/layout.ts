import type { Segment } from "./types";

type P3 = [number, number, number];

function polyline(pts: number[][], n: number, closed: boolean): number[][] {
  const p = closed ? [...pts, pts[0]] : pts;
  const cum = [0];
  for (let i = 1; i < p.length; i++) cum.push(cum[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
  const total = cum[cum.length - 1];
  const out: number[][] = [];
  for (let k = 0; k < n; k++) {
    const s = n === 1 || total <= 0 ? 0 : closed ? (total * k) / n : (total * k) / (n - 1);
    let j = 1;
    while (j < cum.length - 1 && cum[j] < s) j++;
    const seg = cum[j] - cum[j - 1] || 1;
    const t = Math.min(1, Math.max(0, (s - cum[j - 1]) / seg));
    out.push([p[j - 1][0] + (p[j][0] - p[j - 1][0]) * t, p[j - 1][1] + (p[j][1] - p[j - 1][1]) * t]);
  }
  return out;
}

/** Mirror of backend vps.segment_positions (physical pixel order). */
export function physicalPositions(s: Segment): P3[] {
  const n = s.pixel_count;
  let local: number[][];
  if (s.shape === "rectangle") local = polyline([[0, 0], [s.width, 0], [s.width, s.height], [0, s.height]], n, true);
  else if (s.shape === "custom" && s.points.length >= 2) local = polyline(s.points, n, false);
  else local = polyline([[0, 0], [s.length, 0]], n, false);
  const a = (s.rotation * Math.PI) / 180;
  const c = Math.cos(a), si = Math.sin(a);
  return local.map(([x, y]) => {
    x *= s.scale;
    y *= s.scale;
    return [x * c - y * si + s.position[0], x * si + y * c + s.position[1], s.position[2]] as P3;
  });
}

/** Positions in virtual-pixel order (direction applied). */
export function virtualPositions(s: Segment): P3[] {
  const p = physicalPositions(s);
  return s.direction === "reverse" ? p.reverse() : p;
}

export function offsets(segs: Segment[]): Map<string, number> {
  const m = new Map<string, number>();
  let o = 0;
  for (const s of segs) {
    m.set(s.id, o);
    o += s.pixel_count;
  }
  return m;
}

export function worldToLocal(s: Segment, x: number, y: number): [number, number] {
  const a = (-s.rotation * Math.PI) / 180;
  const dx = x - s.position[0], dy = y - s.position[1];
  return [(dx * Math.cos(a) - dy * Math.sin(a)) / s.scale, (dx * Math.sin(a) + dy * Math.cos(a)) / s.scale];
}

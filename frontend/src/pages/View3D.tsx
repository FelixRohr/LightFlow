import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { offsets, physicalPositions, virtualPositions } from "../layout";
import { live, useApp } from "../store";

const GROUP_COLORS = ["#f59e0b", "#22d3ee", "#a3e635", "#f472b6", "#818cf8", "#fb7185"];

function label(text: string): THREE.Sprite {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 64;
  const g = c.getContext("2d")!;
  g.font = "bold 32px sans-serif";
  g.fillStyle = "#e2e8f0";
  g.textAlign = "center";
  g.fillText(text, 128, 42);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), depthTest: false, transparent: true }));
  sp.scale.set(1.2, 0.3, 1);
  return sp;
}

export default function View3D() {
  const { state } = useApp();
  const host = useRef<HTMLDivElement>(null);
  const [showPaths, setShowPaths] = useState(true);
  const [showGroups, setShowGroups] = useState(false);
  const [showLabels, setShowLabels] = useState(true);
  const [pathId, setPathId] = useState<string>("");
  const fitted = useRef(false);
  const api3 = useRef<{ renderer: THREE.WebGLRenderer; scene: THREE.Scene; camera: THREE.PerspectiveCamera; controls: OrbitControls; content: THREE.Group; colors?: THREE.BufferAttribute } | null>(null);

  // renderer lifecycle
  useEffect(() => {
    const el = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x07080d);
    const camera = new THREE.PerspectiveCamera(50, 1, 0.05, 500);
    camera.position.set(4, 3, 6);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.screenSpacePanning = true;
    scene.add(new THREE.GridHelper(20, 20, 0x334155, 0x1a1f2e));
    const content = new THREE.Group();
    scene.add(content);
    api3.current = { renderer, scene, camera, controls, content };
    const resize = () => {
      const { clientWidth: w, clientHeight: h } = el;
      renderer.setSize(w, h);
      camera.aspect = w / Math.max(h, 1);
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    let raf = 0;
    const loop = () => { controls.update(); renderer.render(scene, camera); raf = requestAnimationFrame(loop); };
    loop();
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      el.removeChild(renderer.domElement);
      api3.current = null;
    };
  }, []);

  // geometry
  useEffect(() => {
    const a = api3.current;
    if (!a || !state) return;
    a.content.clear();
    const segs = state.segments;
    const off = offsets(segs);
    const total = state.total_pixels;
    const pos = new Float32Array(total * 3);
    const box = new THREE.Box3();
    const to3 = (p: number[]) => new THREE.Vector3(p[0], p[2], p[1]);
    const lineMat = new THREE.LineBasicMaterial({ color: 0x475569 });
    for (const s of segs) {
      const v = virtualPositions(s);
      const o = off.get(s.id)!;
      v.forEach((p, k) => { const t = to3(p); box.expandByPoint(t); pos.set([t.x, t.y, t.z], (o + k) * 3); });
      const ph = physicalPositions(s).map(to3);
      a.content.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(s.shape === "rectangle" ? [...ph, ph[0]] : ph), lineMat));
      if (showLabels) { const l = label(s.name); l.position.copy(ph[0]).add(new THREE.Vector3(0, 0.25, 0)); a.content.add(l); }
    }
    if (showGroups) {
      state.groups.forEach((g, gi) => {
        const m = new THREE.LineBasicMaterial({ color: GROUP_COLORS[gi % GROUP_COLORS.length] });
        for (const id of g.segment_ids) {
          const s = segs.find((x) => x.id === id);
          if (s) a.content.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(physicalPositions(s).map((p) => to3([p[0], p[1], p[2] + 0.04 * (gi + 1)]))), m));
        }
      });
    }
    if (showPaths) {
      for (const p of state.paths.filter((x) => !pathId || x.id === pathId)) {
        const pts: THREE.Vector3[] = [];
        for (const it of p.items) {
          const s = segs.find((x) => x.id === it.segment_id);
          if (!s) continue;
          const v = virtualPositions(s).map((q) => to3([q[0], q[1], q[2] + 0.08]));
          pts.push(...(it.reverse ? v.reverse() : v));
        }
        if (pts.length > 1) {
          a.content.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xfacc15 })));
          const l = label(p.name);
          l.position.copy(pts[0]).add(new THREE.Vector3(0, 0.5, 0));
          a.content.add(l);
        }
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    const col = new THREE.BufferAttribute(new Float32Array(total * 3), 3);
    geo.setAttribute("color", col);
    a.content.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.07, vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false })));
    a.colors = col;
    if (!fitted.current && total) {
      const c = box.getCenter(new THREE.Vector3());
      const r = Math.max(box.getSize(new THREE.Vector3()).length(), 2);
      a.controls.target.copy(c);
      a.camera.position.set(c.x, c.y + r * 0.7, c.z + r * 0.9);
      fitted.current = true;
    }
  }, [state, showPaths, showGroups, showLabels, pathId]);

  // live colours synchronised with real output
  useEffect(() => {
    return live.subscribe(() => {
      const col = api3.current?.colors;
      const f = live.frame;
      if (!col || f.length !== col.array.length) return;
      const arr = col.array as Float32Array;
      for (let i = 0; i < f.length; i++) arr[i] = f[i] / 255;
      col.needsUpdate = true;
    });
  }, []);

  return (
    <div className="relative h-full min-h-96">
      <div ref={host} className="absolute inset-0 touch-none" />
      <div className="absolute left-2 top-2 flex flex-wrap gap-2">
        <button className={`btn ${showLabels ? "btn-primary" : ""}`} onClick={() => setShowLabels(!showLabels)}>Namen</button>
        <button className={`btn ${showPaths ? "btn-primary" : ""}`} onClick={() => setShowPaths(!showPaths)}>Pfade</button>
        <button className={`btn ${showGroups ? "btn-primary" : ""}`} onClick={() => setShowGroups(!showGroups)}>Gruppen</button>
        {showPaths && (
          <select className="field !w-auto" value={pathId} onChange={(e) => setPathId(e.target.value)}>
            <option value="">alle Pfade</option>
            {state?.paths.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        )}
      </div>
      <div className="pointer-events-none absolute bottom-2 left-2 text-xs text-slate-500">Orbit: ziehen · Pan: Rechtsklick / 2 Finger · Zoom: Mausrad / Pinch</div>
    </div>
  );
}

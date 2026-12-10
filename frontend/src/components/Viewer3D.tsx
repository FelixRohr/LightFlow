import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { localPositions, virtualPositions } from "../layout";
import { live, useApp } from "../store";

const GROUP_COLORS = ["#f59e0b", "#22d3ee", "#a3e635", "#f472b6", "#818cf8", "#fb7185"];
const DEG = Math.PI / 180;

export interface Transform { position: number[]; rotation_x: number; rotation_y: number; rotation: number }

export interface ViewerProps {
  source: "output" | "preview";
  editable?: boolean;
  selectedId?: string | null;
  onSelect?: (id: string | null) => void;
  mode?: "translate" | "rotate";
  snap?: boolean;
  onTransform?: (id: string, t: Transform) => void;
  showPaths?: boolean;
  showGroups?: boolean;
  showLabels?: boolean;
  pathId?: string;
  pointSize?: number;
}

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

interface Entry { id: string; group: THREE.Group; offset: number; count: number; colors: THREE.BufferAttribute; line: THREE.Line }

/** World coordinates: X/Y floor, Z up. Each segment is a Group (Euler order ZYX = backend Rz·Ry·Rx). */
export default function Viewer3D(props: ViewerProps) {
  const { state } = useApp();
  const host = useRef<HTMLDivElement>(null);
  const p = useRef(props);
  p.current = props;
  const three = useRef<{
    scene: THREE.Scene; camera: THREE.PerspectiveCamera; controls: OrbitControls; tc: TransformControls;
    content: THREE.Group; entries: Entry[]; renderer: THREE.WebGLRenderer;
  } | null>(null);
  const fitted = useRef(false);

  const paint = () => {
    const t = three.current;
    if (!t) return;
    const src = p.current.source === "preview" ? live.preview : live.frame;
    for (const e of t.entries) {
      const arr = e.colors.array as Float32Array;
      const ok = src && src.length >= (e.offset + e.count) * 3;
      for (let i = 0; i < e.count * 3; i++) arr[i] = ok ? src![e.offset * 3 + i] / 255 : 0.1;
      e.colors.needsUpdate = true;
    }
  };

  useEffect(() => {
    const el = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x07080d);
    const camera = new THREE.PerspectiveCamera(50, 1, 0.05, 500);
    camera.up.set(0, 0, 1);
    camera.position.set(4, -5, 3.5);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.screenSpacePanning = true;
    const grid = new THREE.GridHelper(20, 20, 0x334155, 0x1a1f2e);
    grid.rotation.x = Math.PI / 2;
    scene.add(grid);
    scene.add(new THREE.AxesHelper(0.6));
    const content = new THREE.Group();
    scene.add(content);
    const tc = new TransformControls(camera, renderer.domElement);
    tc.size = 0.8;
    tc.addEventListener("dragging-changed", (ev) => {
      controls.enabled = !ev.value;
      const obj = tc.object;
      if (!ev.value && obj && p.current.onTransform) {
        const r = (v: number) => Math.round(v * 1000) / 1000;
        const norm = (a: number) => r((((a / DEG) % 360) + 540) % 360 - 180);
        p.current.onTransform(obj.userData.segId, {
          position: [r(obj.position.x), r(obj.position.y), r(obj.position.z)],
          rotation_x: norm(obj.rotation.x),
          rotation_y: norm(obj.rotation.y),
          rotation: norm(obj.rotation.z),
        });
      }
    });
    scene.add(tc.getHelper());
    three.current = { scene, camera, controls, tc, content, entries: [], renderer };

    const resize = () => {
      const { clientWidth: w, clientHeight: h } = el;
      renderer.setSize(w, h);
      camera.aspect = w / Math.max(h, 1);
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);

    // click picking (ignored while hovering the gizmo or after a drag)
    const ray = new THREE.Raycaster();
    ray.params.Points = { threshold: 0.12 };
    ray.params.Line = { threshold: 0.12 };
    let down: [number, number] | null = null;
    const onDown = (e: PointerEvent) => { down = [e.clientX, e.clientY]; };
    const onUp = (e: PointerEvent) => {
      if (!down || !p.current.onSelect) return;
      const moved = Math.hypot(e.clientX - down[0], e.clientY - down[1]);
      down = null;
      if (moved > 5 || tc.axis) return;
      const rect = renderer.domElement.getBoundingClientRect();
      const ndc = new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
      ray.setFromCamera(ndc, camera);
      const targets = three.current!.entries.flatMap((x) => [x.line, ...x.group.children.filter((c) => c instanceof THREE.Points)]);
      const hit = ray.intersectObjects(targets, false)[0];
      p.current.onSelect(hit ? (hit.object.parent!.userData.segId as string) : null);
    };
    renderer.domElement.addEventListener("pointerdown", onDown);
    renderer.domElement.addEventListener("pointerup", onUp);

    let raf = 0;
    const loop = () => { controls.update(); renderer.render(scene, camera); raf = requestAnimationFrame(loop); };
    loop();
    const unsub = live.subscribe(paint);
    return () => {
      unsub();
      cancelAnimationFrame(raf);
      ro.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onDown);
      renderer.domElement.removeEventListener("pointerup", onUp);
      tc.dispose();
      controls.dispose();
      renderer.dispose();
      el.removeChild(renderer.domElement);
      three.current = null;
    };
  }, []);

  const { showPaths = true, showGroups = false, showLabels = true, pathId = "", pointSize = 0.07, source, selectedId } = props;

  // geometry
  useEffect(() => {
    const t = three.current;
    if (!t || !state) return;
    t.content.clear();
    t.entries = [];
    const box = new THREE.Box3();
    const v3 = (q: number[]) => new THREE.Vector3(q[0], q[1], q[2]);
    const lineMat = new THREE.LineBasicMaterial({ color: 0x475569 });
    const selMat = new THREE.LineBasicMaterial({ color: 0x8b5cf6 });
    const pointMat = new THREE.PointsMaterial({ size: pointSize, vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false });
    let offset = 0;
    for (const s of state.segments) {
      const g = new THREE.Group();
      g.userData.segId = s.id;
      g.rotation.order = "ZYX";
      g.rotation.set((s.rotation_x ?? 0) * DEG, (s.rotation_y ?? 0) * DEG, s.rotation * DEG);
      g.position.set(s.position[0], s.position[1], s.position[2]);
      const local = localPositions(s);
      const ordered = s.direction === "reverse" ? [...local].reverse() : local;
      const pos = new Float32Array(ordered.length * 3);
      ordered.forEach((q, i) => pos.set(q, i * 3));
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      const colors = new THREE.BufferAttribute(new Float32Array(ordered.length * 3), 3);
      geo.setAttribute("color", colors);
      g.add(new THREE.Points(geo, pointMat));
      const pts = local.map((q) => new THREE.Vector3(...q));
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(s.shape === "rectangle" ? [...pts, pts[0]] : pts), s.id === selectedId ? selMat : lineMat);
      g.add(line);
      if (showLabels && pts.length) {
        const l = label(s.name);
        l.position.copy(pts[0]);
        g.add(l);
      }
      t.content.add(g);
      t.entries.push({ id: s.id, group: g, offset, count: s.pixel_count, colors, line });
      virtualPositions(s).forEach((q) => box.expandByPoint(v3(q)));
      offset += s.pixel_count;
    }
    if (showGroups) {
      state.groups.forEach((gr, gi) => {
        const m = new THREE.LineBasicMaterial({ color: GROUP_COLORS[gi % GROUP_COLORS.length] });
        for (const id of gr.segment_ids) {
          const s = state.segments.find((x) => x.id === id);
          if (s) t.content.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(virtualPositions(s).map((q) => v3([q[0], q[1], q[2] + 0.04 * (gi + 1)]))), m));
        }
      });
    }
    if (showPaths) {
      for (const pa of state.paths.filter((x) => !pathId || x.id === pathId)) {
        const pts: THREE.Vector3[] = [];
        for (const it of pa.items) {
          const s = state.segments.find((x) => x.id === it.segment_id);
          if (!s) continue;
          const v = virtualPositions(s).map((q) => v3([q[0], q[1], q[2] + 0.06]));
          pts.push(...(it.reverse ? v.reverse() : v));
        }
        if (pts.length > 1) {
          t.content.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xfacc15 })));
          const l = label(pa.name);
          l.position.copy(pts[0]).add(new THREE.Vector3(0, 0, 0.4));
          t.content.add(l);
        }
      }
    }
    if (!fitted.current && !box.isEmpty()) {
      const c = box.getCenter(new THREE.Vector3());
      const r = Math.max(box.getSize(new THREE.Vector3()).length(), 3);
      t.controls.target.copy(c);
      t.camera.position.set(c.x + r * 0.6, c.y - r * 0.9, c.z + r * 0.6);
      fitted.current = true;
    }
    paint();
    // gizmo re-attach after the scene graph was rebuilt
    const entry = p.current.editable ? t.entries.find((e) => e.id === selectedId) : undefined;
    if (entry) t.tc.attach(entry.group);
    else t.tc.detach();
  }, [state, showPaths, showGroups, showLabels, pathId, pointSize, source, selectedId, props.editable]);

  useEffect(() => {
    const t = three.current;
    if (!t) return;
    t.tc.setMode(props.mode ?? "translate");
    t.tc.setTranslationSnap(props.snap ? 0.1 : null);
    t.tc.setRotationSnap(props.snap ? 15 * DEG : null);
  }, [props.mode, props.snap]);

  return <div ref={host} className="absolute inset-0 touch-none" />;
}

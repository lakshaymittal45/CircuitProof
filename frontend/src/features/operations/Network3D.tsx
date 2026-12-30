import { useEffect, useRef, useState } from "react";
import type { Hour } from "./DailyStudy";
import * as T from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { axis, H, colors, type Drawing, type Point } from "./networkDrawing";

export default function Network3D({
  drawing,
  selected,
  select,
  frame,
}: {
  frame?: Hour;
  drawing: Drawing;
  selected: string;
  select: (id: string) => void;
}) {
  const applyFrame = useRef((frame?: Hour) => {});
  const host = useRef<HTMLDivElement>(null);
  const reset = useRef(() => {});
  const highlight = useRef((id: string) => {});
  const [failed, setFailed] = useState(false);
  const [labels, setLabels] = useState(true);
  const showLabels = useRef(true);
  useEffect(() => {
    const div = host.current!;
    let renderer: T.WebGLRenderer;
    try {
      renderer = new T.WebGLRenderer({ antialias: true });
    } catch {
      setFailed(true);
      return;
    }
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    div.append(renderer.domElement);
    const scene = new T.Scene(),
      camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 10000);
    scene.background = new T.Color(0x102337);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.maxPolarAngle = Math.PI * 0.48;
    controls.minZoom = 0.15;
    controls.maxZoom = 20;
    const size = Math.max(drawing.width, drawing.height) / 50;
    camera.position.set(size * 0.18, size * 1.32, size * 0.76);
    camera.lookAt(0, 0, 0);
    controls.update();
    controls.saveState();
    reset.current = () => controls.reset();
    scene.add(new T.HemisphereLight(0xffffff, 0x8193ae, 2));
    const sun = new T.DirectionalLight(0xffffff, 2.6);
    sun.position.set(-4, 9, 5);
    scene.add(sun);
    scene.add(
      new T.GridHelper(size * 2, Math.ceil(size * 2), 0x305171, 0x213c54),
    );
    const point = (p: Point, y = 0.15) =>
      new T.Vector3(
        (p.x - drawing.width / 2) / 50,
        y,
        (p.y - drawing.height / 2) / 50,
      );
    const tags: { el: HTMLButtonElement; pos: T.Vector3; id: string }[] = [];
    function mesh(
      group: T.Object3D,
      geometry: T.BufferGeometry,
      color: string,
      x: number,
      y: number,
      z: number,
    ) {
      const m = new T.Mesh(
        geometry,
        new T.MeshStandardMaterial({ color, metalness: 0.22, roughness: 0.5 }),
      );
      m.position.set(x, y, z);
      group.add(m);
      return m;
    }
    function bar(
      group: T.Object3D,
      a: T.Vector3,
      b: T.Vector3,
      color: string,
      r = 0.036,
    ) {
      const distance = a.distanceTo(b);
      if (!distance) return;
      const mid = a.clone().lerp(b, 0.5);
      const m = mesh(
        group,
        new T.CylinderGeometry(r, r, distance, 10),
        color,
        mid.x,
        mid.y,
        mid.z,
      );
      m.quaternion.setFromUnitVectors(
        new T.Vector3(0, 1, 0),
        b.clone().sub(a).normalize(),
      );
    }
    for (const wire of drawing.wires) {
      for (let i = 1; i < wire.points.length; i++) {
        const a = point(wire.points[i - 1]),
          b = point(wire.points[i]);
        if (!wire.inactive) bar(scene, a, b, "#55d6ef");
        else {
          const count = Math.ceil(a.distanceTo(b) / 0.24);
          for (let j = 0; j < count; j++)
            bar(
              scene,
              a.clone().lerp(b, j / count),
              a.clone().lerp(b, (j + 0.6) / count),
              "#8290a2",
            );
        }
      }
    }
    const groups: T.Group[] = [];
    for (const d of drawing.nodes) {
      const group = new T.Group();
      group.userData.id = d.id;
      groups.push(group);
      scene.add(group);
      group.position.copy(point({ x: d.x + axis, y: d.y + H / 2 }, 0));
      const k = d.data.kind,
        c = d.data.inactive ? "#64748b" : colors[k],
        metal = "#afc9dd",
        copper = "#ee984d";
      const box = (
        w: number,
        h: number,
        l: number,
        x: number,
        y: number,
        z: number,
        color: string,
      ) => mesh(group, new T.BoxGeometry(w, h, l), color, x, y, z);
      const drum = (
        r: number,
        h: number,
        x: number,
        y: number,
        z: number,
        color: string,
      ) => mesh(group, new T.CylinderGeometry(r, r, h, 24), color, x, y, z);
      const open = d.raw.closed === false;
      for (const sign of [-1, 1]) {
        if (
          (sign === -1 &&
            ["source", "generator", "renewable", "storage"].includes(k)) ||
          (sign === 1 && ["load", "capacitor"].includes(k))
        )
          continue;
        bar(
          group,
          new T.Vector3(0, 0.15, (sign * H) / 100),
          new T.Vector3(0, 0.15, sign * (open ? 0.24 : 0)),
          metal,
        );
      }
      if (d.raw.source_kind === "wind") {
        drum(0.075, 1.7, 0, 0.85, 0, metal);
        box(0.26, 0.22, 0.46, 0, 1.7, 0, "#fafafa");
        for (let i = 0; i < 3; i++) {
          const angle = (i * 2 * Math.PI) / 3;
          const blade = box(
            0.095,
            0.85,
            0.05,
            -0.43 * Math.sin(angle),
            1.7 + 0.43 * Math.cos(angle),
            0.27,
            "#e3faff",
          );
          blade.rotation.z = angle;
          blade.userData.blade = angle;
        }
      } else if (d.raw.source_kind === "solar_pv") {
        for (const x of [-0.6, 0, 0.6]) {
          drum(0.045, 0.46, x, 0.23, 0, metal);
          box(0.59, 0.055, 1, x, 0.5, 0, metal).rotation.x = 0.37;
          for (const z of [-0.33, 0, 0.33]) {
            const cell = box(
              0.54,
              0.04,
              0.3,
              x,
              0.56 - z * 0.36,
              z * 0.93,
              "#0c49aa",
            );
            cell.rotation.x = 0.37;
            cell.userData.solar = true;
          }
        }
      } else if (d.raw.storage_kind === "pumped_hydro") {
        for (const side of [-1, 1]) {
          const height = side === 1 ? 0.3 : 0.8;
          drum(0.38, height, side * 0.49, height / 2, 0, metal);
          const water = drum(
            0.34,
            0.28,
            side * 0.49,
            height + 0.14,
            0,
            "#0ea5e9",
          );
          water.userData.reservoir = side;
          water.userData.base = height;
        }
        bar(
          group,
          new T.Vector3(-0.49, 0.77, 0),
          new T.Vector3(0.49, 0.24, 0),
          copper,
          0.07,
        );
      } else if (d.raw.storage_kind === "flywheel") {
        drum(0.4, 0.85, 0, 0.44, 0, metal);
        drum(0.46, 0.12, 0, 0.86, 0, c);
        drum(0.09, 0.25, 0, 1, 0, copper);
      } else if (k === "bus") {
        for (const x of [-1, 1]) drum(0.08, 0.27, x, 0.14, 0, metal);
        box(2.7, 0.15, 0.16, 0, 0.31, 0, copper);
        box(0.16, 0.26, 0.15, 0, 0.2, 0, c);
      } else if (k === "transformer") {
        box(1.72, 0.12, 0.92, 0, 0.08, 0, "#58748a");
        box(1.16, 0.76, 0.74, 0, 0.5, 0, c);
        for (const x of [-0.69, 0.69])
          for (let j = -3; j <= 3; j++)
            box(0.22, 0.66, 0.038, x, 0.48, j * 0.106, metal);
        for (const x of [-0.4, 0, 0.4])
          for (const z of [-0.2, 0.2]) {
            drum(0.08, 0.3, x, 1, z, metal);
            drum(0.048, 0.1, x, 1.2, z, copper);
          }
      } else if (k === "switch" || k === "breaker") {
        for (const z of [-0.24, 0.24]) drum(0.085, 0.38, 0, 0.2, z, copper);
        bar(
          group,
          new T.Vector3(0, 0.38, -0.24),
          new T.Vector3(0, open ? 0.79 : 0.38, open ? 0 : 0.24),
          open ? "#ff7439" : "#61f5ad",
          0.06,
        );
        box(0.65, 0.075, 0.8, 0, 0.04, 0, c);
      } else if (k === "branch") {
        for (const z of [-0.22, 0, 0.22])
          mesh(
            group,
            new T.TorusGeometry(0.15, 0.04, 8, 22),
            copper,
            0,
            0.17,
            z,
          );
      } else if (k === "generator" || k === "source") {
        drum(0.47, 0.68, 0, 0.37, 0, c);
        for (const y of [0.1, 0.64, 0.74]) drum(0.49, 0.04, 0, y, 0, metal);
        drum(0.19, 0.1, 0, 0.8, 0, copper);
      } else {
        box(0.88, 0.92, 0.64, 0, 0.47, 0, c);
        box(0.74, 0.76, 0.035, 0, 0.48, 0.33, metal);
        for (const y of [0.27, 0.36, 0.45])
          box(0.5, 0.035, 0.04, 0, y, 0.36, c);
        box(0.24, 0.14, 0.04, -0.14, 0.69, 0.36, "#102337");
        box(
          0.08,
          0.08,
          0.04,
          0.19,
          0.69,
          0.36,
          d.data.inactive ? "#ff8c50" : "#00a568",
        );
      }
      const el = document.createElement("button");
      el.textContent =
        (open ? "OPEN · " : d.data.inactive ? "OFF · " : "") + d.raw.id;
      el.dataset.label = el.textContent;
      el.className =
        "absolute whitespace-nowrap rounded bg-[#081a2ceb] px-1.5 py-1 font-mono text-[10px] text-white";
      el.style.transform = "translate(0,-50%)";
      el.onclick = () => select(d.id);
      div.append(el);
      tags.push({
        el,
        pos: group.position.clone().add(new T.Vector3(0, 1, 0)),
        id: d.id,
      });
    }
    // Fit the initial camera to the equipment's projected extent, excluding the ground grid.
    camera.updateMatrixWorld();
    const bounds = new T.Box3().setFromPoints(
      groups.map((g) =>
        g.position.clone().applyMatrix4(camera.matrixWorldInverse),
      ),
    );
    const center = bounds.getCenter(new T.Vector3());
    center.z = 0;
    center.applyQuaternion(camera.quaternion);
    controls.target.copy(center);
    camera.position.add(center);
    controls.update();
    controls.saveState();
    const span = bounds.getSize(new T.Vector3());
    const marker = new T.BoxHelper(groups[0], 0xffbf38);
    scene.add(marker);
    marker.visible = false;
    function render() {
      renderer.render(scene, camera);
      const taken: { x: number; y: number; w: number }[] = [];
      const width = div.clientWidth,
        height = div.clientHeight;
      const ordered = tags
        .slice()
        .sort(
          (a, b) =>
            Number(b.id === marker.userData.id) -
            Number(a.id === marker.userData.id),
        );
      for (const { el, pos, id } of ordered) {
        const p = pos.clone().project(camera);
        const anchor = ((p.x + 1) * width) / 2,
          y = ((1 - p.y) * height) / 2;
        const w = 14 + (el.textContent?.length ?? 0) * 6.1;
        const x = anchor + w + 18 < width ? anchor + 14 : anchor - w - 14;
        const blocked = taken.some(
          (t) => Math.abs(t.y - y) < 25 && x < t.x + t.w + 4 && x + w + 4 > t.x,
        );
        el.hidden =
          (!showLabels.current || blocked) && id !== marker.userData.id;
        if (el.hidden) continue;
        taken.push({ x, y, w });
        el.style.left = x + "px";
        el.style.top = y + "px";
        el.style.color = id === marker.userData.id ? "#ffc659" : "white";
      }
    }
    applyFrame.current = (frame) => {
      groups.forEach((group, index) => {
        const { raw } = drawing.nodes[index];
        const reading = frame?.values[raw.id];
        const warning = frame?.violations.includes(raw.id);
        const tag = tags[index].el;
        const first = reading && Object.keys(reading)[0];
        tag.textContent =
          tag.dataset.label +
          (reading && first
            ? " · " + Number(reading[first].toFixed(3)) + " " + first
            : "");
        tag.style.background = warning ? "#b91c1c" : "#081a2ceb";
        for (const child of group.children) {
          if (!(child instanceof T.Mesh)) continue;
          const data = child.userData;
          child.material.emissive.set(warning ? "#af190b" : "#000000");
          if (data.solar && !warning)
            child.material.emissive
              .setRGB(0, 0.14, 0.45)
              .multiplyScalar((frame?.irradiance ?? 0) / 1000);
          if (data.reservoir) {
            const soc = (reading?.["SOC %"] ?? raw.soc_percent) / 100;
            child.scale.y = data.reservoir === 1 ? 1 - soc : soc;
            child.position.y = data.base + 0.14 * child.scale.y;
          }
          if (data.blade != null) {
            const a =
              data.blade + (frame && reading?.kW ? frame.hour * 0.65 : 0);
            child.rotation.z = a;
            child.position.set(
              -0.43 * Math.sin(a),
              1.7 + 0.43 * Math.cos(a),
              0.27,
            );
          }
        }
      });
      render();
    };
    highlight.current = (id) => {
      const group = groups.find((g) => g.userData.id === id);
      marker.visible = !!group;
      marker.userData.id = id;
      if (group) marker.setFromObject(group);
      render();
    };
    controls.addEventListener("change", render);
    const resize = new ResizeObserver(() => {
      const w = div.clientWidth,
        h = div.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h);
      const half = Math.max(span.y / 2 + 2.2, ((span.x / 2 + 2.8) * h) / w);
      camera.top = half;
      camera.bottom = -half;
      camera.right = (half * w) / h;
      camera.left = -camera.right;
      camera.updateProjectionMatrix();
      render();
    });
    resize.observe(div);
    const canvas = renderer.domElement;
    let x = 0,
      y = 0;
    canvas.onpointerdown = (e) => {
      x = e.clientX;
      y = e.clientY;
    };
    canvas.onclick = (e) => {
      if (Math.hypot(e.clientX - x, e.clientY - y) > 5) return;
      const ray = new T.Raycaster();
      ray.setFromCamera(
        new T.Vector2(
          (2 * e.offsetX) / canvas.clientWidth - 1,
          1 - (2 * e.offsetY) / canvas.clientHeight,
        ),
        camera,
      );
      const hit = ray.intersectObjects(groups, true)[0];
      select(hit?.object.parent?.userData.id ?? "");
    };
    return () => {
      resize.disconnect();
      controls.dispose();
      scene.traverse((o) => {
        if (o instanceof T.Mesh || o instanceof T.Line) {
          o.geometry.dispose();
          for (const m of [o.material].flat()) m.dispose();
        }
      });
      renderer.dispose();
      div.replaceChildren();
    };
  }, [drawing, select]);
  useEffect(() => {
    showLabels.current = labels;
    highlight.current(selected);
  }, [drawing, labels, selected]);
  useEffect(() => applyFrame.current(frame), [drawing, frame]);
  return (
    <div className="rounded-xl bg-[#102337] text-white overflow-hidden">
      <div className="flex flex-wrap gap-4 px-4 py-3">
        <span className="mr-auto">
          Drag to orbit · Right-drag to pan · Scroll to zoom
        </span>
        <button onClick={() => setLabels(!labels)}>
          {labels ? "Hide" : "Show"} labels
        </button>
        <button onClick={() => reset.current()}>Reset camera</button>
      </div>
      {failed && (
        <p className="p-4">
          WebGL is unavailable. Use the single-line or block view on this
          device.
        </p>
      )}
      <div
        ref={host}
        className={failed ? "hidden" : "relative h-[62vh] overflow-hidden"}
      />
    </div>
  );
}

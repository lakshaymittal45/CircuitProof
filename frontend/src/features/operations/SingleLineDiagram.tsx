import React, { useMemo, useState, useEffect, useRef } from "react";
import { Box, Download, Minus, Plus, Scan } from "lucide-react";
import {PreviewForm} from "./ChangeReview";
import type { Project,ElectricalNetwork } from "../../types/circuitproof";
import {
  axis,
  H,
  W,
  colors,
  demand,
  fmt,
  layout,
  withProtection,
  type Device,
  type Drawing,
} from "./networkDrawing";
export { buildSingleLineGraph } from "./networkDrawing";
import { DailyStudy } from "./DailyStudy";

function symbol({ data, raw }: Device) {
  const contact = raw.closed === false ? "M0 -10L-13 7" : "M0 -10V10";
  switch (data.kind) {
    case "bus":
      return <path d="M0 -31V31 M-23 0H184" strokeWidth="5" />;
    case "source":
      return (
        <>
          <circle r="16" />
          <path d="M0 16V31 M-11 0 Q-6 -13 0 0 T11 0" />
        </>
      );
    case "generator":
      return (
        <>
          <circle r="16" />
          <path d="M0 16V31" />
          <text fill="currentColor" stroke="none" x="-6" y="6" fontSize="17">
            G
          </text>
        </>
      );
    case "transformer":
      return (
        <>
          <path d="M0 -31V-20M0 20V31" />
          <circle cy="-8" r="12" />
          <circle cy="8" r="12" />
        </>
      );
    case "breaker":
    case "switch":
      return (
        <>
          <path d="M0 -31V-10M0 10V31" />
          <path d={contact} />
          <circle cy="-10" r="2" />
          <circle cy="10" r="2" />
          {data.kind === "breaker" && (
            <rect x="-16" y="-16" width="32" height="32" />
          )}
        </>
      );
    case "load":
      return <path d="M0 -31V-8 M-13 -8H13L0 14Z" />;
    case "branch":
      return <path d="M0 -31V31M-8 1L8 -15M-8 8L8 -8M-8 15L8 -1" />;
    case "capacitor":
      return (
        <path d="M0 -31V-5M-14 -5H14M-14 5H14M0 5V17M-10 17H10M-6 22H6M-2 27H2" />
      );
    case "storage":
      if (
        raw.storage_kind === "pumped_hydro" ||
        raw.storage_kind === "flywheel"
      )
        return (
          <>
            <circle r="16" />
            <path d="M0 16V31" />
            <text x="-13" y="4" fill="currentColor" stroke="none" fontSize="12">
              M/G
            </text>
          </>
        );
      return (
        <path d="M-15 -10H15M-7 -3H7M-15 4H15M-7 11H7M0 11V31M-15 -20H-7M-11 -24V-16" />
      );
    default:
      return (
        <path d="M-16 -16H16V16H-16ZM-16 16L16 -16M0 16V31M-12 -10H-3M-12 -6H-3M2 9q3 -6 6 0t6 0" />
      );
  }
}

function download(name: string, content: string, type: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function schedule(n: ElectricalNetwork, nodes: Device[]) {
  const rows = [
    [
      "Network",
      "Version",
      "ID",
      "Equipment",
      "Type",
      "Rating",
      "Details",
      "Service",
      "Bus / From",
      "To",
      "Protected item",
    ],
    ...nodes.map(({ raw: r, data: d }) => [
      n.network_id,
      n.version,
      r.id,
      r.name,
      d.tag,
      d.rating,
      d.detail,
      r.in_service === false ? "Out" : "In",
      r.bus_id ?? r.hv_bus_id ?? r.from_bus_id,
      r.lv_bus_id ?? r.to_bus_id ?? r.element_id,
      r.protected_element_id,
    ]),
  ];
  const csv = rows
    .map((row) =>
      row
        .map(
          (v) =>
            '"' +
            String(v ?? "")
              .replace(/^[=+@-]/, "'$&")
              .replace(/"/g, '""') +
            '"',
        )
        .join(","),
    )
    .join("\r\n");
  download(
    n.network_id + "-equipment.csv",
    "\ufeff" + csv,
    "text/csv;charset=utf-8",
  );
}
type Props = {
  drawing: Drawing;
  selected: string;
  select: (id: string) => void;
};
const shorten = (s: string, max: number) =>
  s.length > max ? s.slice(0, max - 1) + "…" : s;
function Sheet({
  drawing: d,
  selected,
  select,
  block,
  zoom,
  title,
}: Props & { block: boolean; zoom: number; title: string }) {
  const ref = useRef<SVGSVGElement>(null);
  const label = block ? "Block diagram" : "Single-line diagram";
  const w = Math.max(d.width, 325),
    h = d.height + 62;
  function save() {
    const svg = ref.current!.cloneNode(true) as SVGSVGElement;
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));
    svg.removeAttribute("style");
    download(
      label + ".svg",
      new XMLSerializer().serializeToString(svg),
      "image/svg+xml",
    );
  }
  return (
    <section className="min-w-0 rounded-xl border border-slate-300 bg-white overflow-hidden">
      <header className="flex items-center justify-between bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-800">
        {label}
        <button
          onClick={save}
          className="flex items-center gap-1 text-xs text-sky-700"
          aria-label={"Download " + label}
        >
          <Download size={15} />
          SVG
        </button>
      </header>
      <div
        className="overflow-auto h-[62vh]"
        data-drawing
        onScroll={(event) => {
          const pane = event.currentTarget;
          pane.parentElement?.parentElement
            ?.querySelectorAll<HTMLElement>("[data-drawing]")
            .forEach((peer) => {
              if (peer !== pane) {
                peer.scrollLeft = pane.scrollLeft;
                peer.scrollTop = pane.scrollTop;
              }
            });
        }}
        style={{
          background:
            "radial-gradient(#d7e3ee 0.8px,transparent 1px) 0 0 / 16px 16px",
        }}
      >
        <svg
          ref={ref}
          className="mx-auto"
          role="group"
          aria-label={label}
          viewBox={`0 0 ${w} ${h}`}
          style={{ width: zoom ? w * zoom : "100%", maxWidth: "none" }}
          fontFamily="Arial, sans-serif"
        >
          <text x="15" y="19" fontSize="13" fontWeight="bold" fill="#173958">
            {label} · Review
          </text>
          <text x="15" y="37" fontSize="12" fill="#536881">
            {shorten(title, Math.floor(w / 8) - 3)}
          </text>
          <g transform="translate(0 45)">
            {d.wires.map((wire, i) => (
              <polyline
                key={i}
                points={wire.points.map((p) => p.x + "," + p.y).join(" ")}
                fill="none"
                stroke={wire.inactive ? "#8998a8" : "#334d64"}
                strokeWidth="2"
                strokeDasharray={wire.inactive ? "6 4" : undefined}
              />
            ))}
            {d.nodes.map((n) => {
              const { data: a, raw: r } = n,
                color = a.inactive ? "#64748b" : colors[a.kind];
              const state =
                r.in_service === false
                  ? "OUT · "
                  : r.closed === false
                    ? "OPEN · "
                    : "";
              const heading = state + r.id;
              const detail =
                block || a.kind === "bus" ? a.rating : a.detail || a.tag;
              return (
                <g
                  key={n.id}
                  transform={`translate(${n.x} ${n.y})`}
                  onClick={() => select(n.id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      select(n.id);
                    }
                  }}
                  aria-label={heading}
                  style={{ cursor: "pointer" }}
                >
                  <title>{[r.name, a.rating, a.detail].join(" · ")}</title>
                  <rect
                    width={W}
                    height={H}
                    rx="7"
                    strokeWidth="2"
                    stroke={
                      selected === n.id ? "#0ea5e9" : block ? color : "none"
                    }
                    fill={
                      selected === n.id
                        ? "#def3ff"
                        : block
                          ? "#f8fafc"
                          : "transparent"
                    }
                  />
                  {block ? (
                    <rect width="6" height={H} rx="3" fill={color} />
                  ) : (
                    <g
                      transform={`translate(${axis} 31)`}
                      color={color}
                      stroke="currentColor"
                      strokeWidth="2.3"
                      fill="none"
                    >
                      {symbol(n)}
                    </g>
                  )}
                  <g
                    transform={block ? "translate(15 0)" : "translate(55 0)"}
                    fontSize="13"
                  >
                    <text y="19" fill={color} fontWeight="bold">
                      {shorten(heading, block ? 25 : 20)}
                    </text>
                    {(block || a.kind !== "bus") && (
                      <text y="37" fill="#173958">
                        {shorten(
                          block ? a.tag + " · " + (r.name || r.id) : a.rating,
                          block ? 29 : 25,
                        )}
                      </text>
                    )}
                    <text
                      y="54"
                      fill="#435972"
                      fontSize="12"
                      textLength={
                        detail.length > (block ? 31 : 26)
                          ? block
                            ? 205
                            : 170
                          : undefined
                      }
                      lengthAdjust="spacingAndGlyphs"
                    >
                      {detail}
                    </text>
                  </g>
                </g>
              );
            })}
          </g>
        </svg>
      </div>
    </section>
  );
}

export function SingleLineDiagram({
  network: n,
  archId, project, refresh,
}: {
  project?:Project;refresh?:()=>void;
  archId: string;
  network: ElectricalNetwork;
}) {
  const graph = useMemo(() => withProtection(n), [n]);
  const [drawing, setDrawing] = useState<Drawing>();
  const [error, setError] = useState(false);
  const [mode, setMode] = useState("Compare");
  const [zoom, setZoom] = useState(1);
  const [selected, select] = useState("");
  useEffect(() => {
    let active = true;
    setDrawing(undefined);
    setError(false);
    select("");
    if (graph.nodes.length)
      layout(graph)
        .then((d) => {
          if (active) setDrawing(d);
        })
        .catch(() => {
          if (active) setError(true);
        });
    return () => {
      active = false;
    };
  }, [graph]);
  const { p, q, s, pf } = demand(n.loads);
  const item = graph.nodes.find((d) => d.id === selected);
  const title = n.name + " · v" + n.version + " · " + n.frequency_hz + " Hz";
  const buttons =
    "flex items-center gap-1 rounded-md border border-slate-300 bg-white text-slate-700 px-3 py-2 hover:border-sky-500";
  if (!graph.nodes.length)
    return <p>No modeled equipment in this candidate.</p>;
  return (
    <div className="space-y-3 text-xs">
      <div className="grid grid-cols-2 gap-3 rounded-xl bg-[#102d44] p-4 text-white md:grid-cols-4">
        {[
          ["Demand", fmt(p) + " kW"],
          ["Reactive demand", fmt(q) + " kvar"],
          ["Apparent demand", fmt(s) + " kVA"],
          ["Load PF", fmt(pf) + (q < 0 ? " leading" : q > 0 ? " lagging" : "")],
        ].map(([k, v]) => (
          <div key={k}>
            <div className="text-sky-200">{k}</div>
            <strong className="text-lg tabular-nums">{v}</strong>
          </div>
        ))}
      </div>
      <div className="flex flex-wrap gap-2 items-center">
        {["Compare", "Single-line", "Blocks", "3D"].map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            aria-pressed={mode === m}
            className={
              mode === m
                ? "flex items-center gap-1 rounded-md bg-sky-700 px-3 py-2 text-white"
                : buttons
            }
          >
            {m === "3D" && <Box size={15} />}
            {m}
          </button>
        ))}
        {mode !== "3D" && (
          <>
            {[false, true].map((plus) => (
              <button
                key={String(plus)}
                className={buttons}
                aria-label={plus ? "Zoom in" : "Zoom out"}
                onClick={() =>
                  setZoom(
                    Math.max(
                      0.25,
                      Math.min(3, (zoom || 1) + (plus ? 0.25 : -0.25)),
                    ),
                  )
                }
              >
                {plus ? <Plus size={15} /> : <Minus size={15} />}
              </button>
            ))}
            <button className={buttons} onClick={() => setZoom(0)}>
              <Scan size={15} />
              Fit width
            </button>
          </>
        )}
        <button
          className={buttons + " ml-auto"}
          onClick={() => schedule(n, graph.nodes)}
        >
          <Download size={15} />
          Equipment CSV
        </button>
      </div>
      {graph.warnings.map((w) => (
        <p key={w} role="alert" className="text-amber-700">
          {w}
        </p>
      ))}
      <div className="flex flex-wrap items-center gap-3">
        <select
          className="max-w-full rounded border border-slate-300 bg-white p-2 text-slate-800"
          aria-label="Inspect equipment"
          value={selected}
          onChange={(e) => select(e.target.value)}
        >
          <option value="">Inspect equipment ({graph.nodes.length})</option>
          {graph.nodes.map((d) => (
            <option key={d.id} value={d.id}>
              {d.raw.id} · {d.data.tag}
            </option>
          ))}
        </select>
        {item ? (
          <span className="flex-1">
            <b>{item.raw.name}</b> · {item.data.rating} {item.data.detail}{" "}
            {item.raw.in_service === false && " · Out of service"}
          </span>
        ) : (
          <span>
            Select a symbol or block to see its ratings. Dashed links mark open
            or inactive equipment.
          </span>
        )}
      </div>
      {item&&project&&refresh&&<PreviewForm key={item.id} project={project} refresh={refresh} device={item}/>}
      {error ? (
        <p role="alert">
          Diagram layout failed. Equipment data is still available above.
        </p>
      ) : !drawing ? (
        <p>Routing conductors…</p>
      ) : mode === "3D" ? (
        <DailyStudy {...{ archId, drawing, selected, select }} />
      ) : (
        <div
          className={mode === "Compare" ? "grid gap-3 lg:grid-cols-2" : "grid"}
        >
          {mode !== "Blocks" && (
            <Sheet
              {...{ drawing, selected, select, zoom, title }}
              block={false}
            />
          )}
          {mode !== "Single-line" && (
            <Sheet {...{ drawing, selected, select, zoom, title }} block />
          )}
        </div>
      )}
      <p>
        Demand includes in-service loads with demand factors, before generation,
        compensation and losses. Nominal currents assume balanced three-phase
        loads. These views show model connectivity only. Confirm energization
        with a solved study. Equipment positions are illustrative.
      </p>
    </div>
  );
}

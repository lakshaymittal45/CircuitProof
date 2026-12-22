import React, { memo, useMemo, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  useNodesState,
  useEdgesState,
  type NodeChange,
} from "@xyflow/react";
import type { ElectricalNetwork } from "../../types/circuitproof";

import "@xyflow/react/dist/style.css";

const NODE_WIDTH = 210;
const NODE_HEIGHT = 84;
const X_SCALE = 1.35;
const Y_SCALE = 1.1;

interface DiagramNodeData extends Record<string, unknown> {
  kind: string;
  tag: string;
  title: string;
  subtitle: string;
  detail?: string;
  inactive?: boolean;
  hasBreaker?: boolean;
  symbolOpen?: boolean;
}

type DiagramNode = Node<DiagramNodeData, "equipment">;

interface Point {
  x: number;
  y: number;
}

const ElectricalSymbol: React.FC<{ data: DiagramNodeData }> = ({ data }) => (
  <svg
    className="sld-symbol"
    viewBox="0 0 44 48"
    role="img"
    aria-label={`${data.tag} electrical symbol`}
    data-symbol-kind={data.kind}
    fill="none"
    stroke="currentColor"
    strokeWidth="2.2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    {data.kind === "source" && (
      <>
        <path d="M22 0v9M22 39v9" />
        <circle cx="22" cy="24" r="13" />
        <path d="M13 24c3-7 6 7 9 0s6 7 9 0" />
      </>
    )}
    {data.kind === "bus" && <path d="M3 24h38" strokeWidth="5" />}
    {data.kind === "transformer" && (
      <>
        <path d="M22 0v8M22 40v8" />
        <circle cx="18" cy="19" r="9" />
        <circle cx="26" cy="29" r="9" />
      </>
    )}
    {data.kind === "branch" && data.hasBreaker && (
      <>
        <path d="M22 0v15M22 33v15" />
        <rect x="14" y="15" width="16" height="18" rx="2" />
        <path d="m17 29 10-12" />
      </>
    )}
    {data.kind === "branch" && !data.hasBreaker && (
      <>
        <path d="M22 0v48" />
        <path d="m12 18 7-7m0 15 7-7m0 15 7-7" />
      </>
    )}
    {data.kind === "load" && (
      <>
        <path d="M22 0v12m0 24v12" />
        <path d="M12 12h20L22 36 12 12Z" />
      </>
    )}
    {data.kind === "generator" && (
      <>
        <path d="M22 0v7m0 34v7" />
        <circle cx="22" cy="24" r="17" />
        <text x="22" y="28" textAnchor="middle" className="sld-symbol__text">G</text>
      </>
    )}
    {data.kind === "renewable" && (
      <>
        <path d="M22 0v7m0 34v7" />
        <rect x="6" y="7" width="32" height="34" rx="2" />
        <path d="M11 17h9m-9 5h9m3 8c2-6 4 6 7 0s4 6 7 0" />
      </>
    )}
    {data.kind === "storage" && (
      <>
        <path d="M22 0v14m0 20v14" />
        <path d="M13 15h18M17 22h10M17 27h10M13 33h18" />
        <path d="M34 17v6m-3-3h6m-6 10h6" />
      </>
    )}
    {data.kind === "capacitor" && (
      <>
        <path d="M22 0v18m0 12v18M10 18h24M10 30h24" />
      </>
    )}
    {data.kind === "switch" && (
      <>
        <path d="M0 24h13m18 0h13" />
        <circle cx="13" cy="24" r="2" />
        <circle cx="31" cy="24" r="2" />
        <path d={data.symbolOpen ? "m13 24 13-9" : "M13 24h18"} />
      </>
    )}
    <title>{data.tag}</title>
  </svg>
);

const equipmentNode = memo(({ data }: NodeProps<DiagramNode>) => (
  <div className={`sld-node sld-node--${data.kind}${data.inactive ? " sld-node--inactive" : ""}`}>
    <Handle id="target-top" type="target" position={Position.Top} />
    <Handle id="source-top" type="source" position={Position.Top} />
    <Handle id="target-right" type="target" position={Position.Right} />
    <Handle id="source-right" type="source" position={Position.Right} />
    <Handle id="target-bottom" type="target" position={Position.Bottom} />
    <Handle id="source-bottom" type="source" position={Position.Bottom} />
    <Handle id="target-left" type="target" position={Position.Left} />
    <Handle id="source-left" type="source" position={Position.Left} />
    <div className="sld-node__symbol">
      <ElectricalSymbol data={data} />
    </div>
    <div className="sld-node__content">
      <div className="sld-node__heading">
        <span className="sld-node__tag">{data.tag}</span>
        {data.inactive && <span className="sld-node__state">STANDBY</span>}
      </div>
      <div className="sld-node__title" title={data.title}>{data.title}</div>
      <div className="sld-node__subtitle">{data.subtitle}</div>
      {data.detail && <div className="sld-node__detail">{data.detail}</div>}
    </div>
  </div>
));
equipmentNode.displayName = "EquipmentNode";

const nodeTypes = { equipment: equipmentNode };

function voltageLabel(voltageKv: number): string {
  return voltageKv < 1 ? `${Math.round(voltageKv * 1000)} V` : `${voltageKv} kV`;
}

function componentCenter(component: any, fallback: Point): Point {
  const display = component.display;
  if (!display || (display.x === 0 && display.y === 0)) return fallback;
  return { x: display.x * X_SCALE, y: display.y * Y_SCALE };
}

function nodePosition(center: Point): Point {
  return { x: center.x - NODE_WIDTH / 2, y: center.y - NODE_HEIGHT / 2 };
}

function addNode(
  nodes: DiagramNode[],
  id: string,
  center: Point,
  data: DiagramNodeData,
): void {
  nodes.push({ id, type: "equipment", position: nodePosition(center), data });
}

function connectionEdge(
  id: string,
  source: string,
  target: string,
  label?: string,
  options: {
    sourceHandle?: string;
    targetHandle?: string;
    inactive?: boolean;
    tie?: boolean;
  } = {},
): Edge {
  return {
    id,
    source,
    target,
    sourceHandle: options.sourceHandle || (options.tie ? "source-right" : "source-bottom"),
    targetHandle: options.targetHandle || (options.tie ? "target-left" : "target-top"),
    type: "smoothstep",
    label,
    labelStyle: { fill: "#475569", fontSize: 10, fontWeight: 600 },
    labelBgStyle: { fill: "#ffffff", fillOpacity: 0.96 },
    labelBgPadding: [6, 3],
    labelBgBorderRadius: 4,
    style: {
      stroke: options.inactive ? "#94a3b8" : options.tie ? "#0ea5e9" : "#64748b",
      strokeWidth: options.tie ? 2 : 1.8,
      strokeDasharray: options.inactive ? "5 4" : undefined,
    },
  };
}

function equipmentProtection(network: ElectricalNetwork, elementId: string): string {
  const breaker = network.circuit_breakers.find((item: any) => item.protected_element_id === elementId);
  const relay = network.protection_relays.find((item: any) => item.protected_element_id === elementId);
  const details = [];
  if (breaker) details.push(`${breaker.breaking_capacity_ka} kA breaker`);
  if (relay) details.push(`Relay TMS ${relay.tms}`);
  return details.join(" · ");
}

export function buildSingleLineGraph(network: ElectricalNetwork): {
  nodes: DiagramNode[];
  edges: Edge[];
} {
  const nodes: DiagramNode[] = [];
  const edges: Edge[] = [];
  const busCenters = new Map<string, Point>();

  network.buses.forEach((bus: any, index) => {
    const fallback = {
      x: (220 + (index % 3) * 280) * X_SCALE,
      y: (120 + Math.floor(index / 3) * 180) * Y_SCALE,
    };
    const center = componentCenter(bus, fallback);
    busCenters.set(bus.id, center);
    addNode(nodes, `bus:${bus.id}`, center, {
      kind: "bus",
      tag: bus.bus_type === "slack" ? "INCOMER BUS" : "BUSBAR",
      title: bus.name || bus.id,
      subtitle: `${bus.id} · ${voltageLabel(bus.voltage_level_kv)}`,
      detail: bus.is_critical_bus ? "Critical distribution bus" : undefined,
      inactive: !bus.in_service,
    });
  });

  const fallbackForBus = (busId: string): Point => {
    const center = busCenters.get(busId);
    return center || { x: 220 * X_SCALE, y: 120 * Y_SCALE };
  };

  network.grid_sources.forEach((source: any, index) => {
    const busCenter = fallbackForBus(source.bus_id);
    const fallback = { x: busCenter.x, y: busCenter.y - 180 * Y_SCALE - index * 90 };
    const center = componentCenter(source, fallback);
    addNode(nodes, `source:${source.id}`, center, {
      kind: "source",
      tag: "UTILITY",
      title: source.name || source.id,
      subtitle: `${voltageLabel(source.voltage_level_kv)} supply`,
      detail: source.s_sc_max_mva ? `${source.s_sc_max_mva} MVA fault level` : "Fault level not specified",
      inactive: !source.in_service,
    });
    edges.push(connectionEdge(
      `edge:source:${source.id}`,
      `source:${source.id}`,
      `bus:${source.bus_id}`,
      "Utility supply",
      { sourceHandle: "source-bottom", targetHandle: "target-top", inactive: !source.in_service },
    ));
  });

  network.transformers.forEach((transformer: any, index) => {
    const hv = fallbackForBus(transformer.hv_bus_id);
    const lv = fallbackForBus(transformer.lv_bus_id);
    const fallback = { x: (hv.x + lv.x) / 2, y: (hv.y + lv.y) / 2 };
    const center = componentCenter(transformer, fallback);
    addNode(nodes, `transformer:${transformer.id}`, center, {
      kind: "transformer",
      tag: `TRANSFORMER ${index + 1}`,
      title: transformer.name || transformer.id,
      subtitle: `${transformer.sn_mva} MVA · ${transformer.vn_hv_kv}/${transformer.vn_lv_kv} kV`,
      detail: [`${transformer.vk_percent}% impedance`, equipmentProtection(network, transformer.id)]
        .filter(Boolean)
        .join(" · "),
      hasBreaker: network.circuit_breakers.some((item: any) => item.protected_element_id === transformer.id),
      inactive: !transformer.in_service,
    });
    edges.push(connectionEdge(
      `edge:transformer-hv:${transformer.id}`,
      `bus:${transformer.hv_bus_id}`,
      `transformer:${transformer.id}`,
      undefined,
      { sourceHandle: "source-bottom", targetHandle: "target-top", inactive: !transformer.in_service },
    ));
    edges.push(connectionEdge(
      `edge:transformer-lv:${transformer.id}`,
      `transformer:${transformer.id}`,
      `bus:${transformer.lv_bus_id}`,
      undefined,
      { sourceHandle: "source-bottom", targetHandle: "target-top", inactive: !transformer.in_service },
    ));
  });

  [...network.cables, ...network.lines].forEach((branch: any) => {
    const from = fallbackForBus(branch.from_bus_id);
    const to = fallbackForBus(branch.to_bus_id);
    const center = { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 };
    const branchKind = network.cables.includes(branch) ? "cable" : "line";
    addNode(nodes, `branch:${branch.id}`, center, {
      kind: "branch",
      tag: branchKind === "cable" ? "CABLE FEEDER" : "LINE FEEDER",
      title: branch.name || branch.id,
      subtitle: `${branch.length_km} km · ${branch.parallel_runs || 1} run(s)`,
      detail: [`${branch.max_i_ka} kA ampacity`, equipmentProtection(network, branch.id)]
        .filter(Boolean)
        .join(" · "),
      hasBreaker: network.circuit_breakers.some((item: any) => item.protected_element_id === branch.id),
      inactive: !branch.in_service,
    });
    edges.push(connectionEdge(
      `edge:branch-from:${branch.id}`,
      `bus:${branch.from_bus_id}`,
      `branch:${branch.id}`,
      undefined,
      { sourceHandle: "source-bottom", targetHandle: "target-top", inactive: !branch.in_service },
    ));
    edges.push(connectionEdge(
      `edge:branch-to:${branch.id}`,
      `branch:${branch.id}`,
      `bus:${branch.to_bus_id}`,
      undefined,
      { sourceHandle: "source-bottom", targetHandle: "target-top", inactive: !branch.in_service },
    ));
  });

  network.loads.forEach((load: any, index) => {
    const bus = fallbackForBus(load.bus_id);
    const fallback = { x: bus.x + ((index % 2) * 220 - 110), y: bus.y + 170 * Y_SCALE };
    const center = componentCenter(load, fallback);
    addNode(nodes, `load:${load.id}`, center, {
      kind: "load",
      tag: load.is_critical ? "CRITICAL LOAD" : "FACILITY LOAD",
      title: load.name || load.id,
      subtitle: `${(load.p_mw * 1000).toLocaleString()} kW · PF ${load.power_factor}`,
      detail: load.q_mvar ? `${load.q_mvar} MVAr reactive demand` : undefined,
      inactive: !load.in_service,
    });
    edges.push(connectionEdge(
      `edge:load:${load.id}`,
      `bus:${load.bus_id}`,
      `load:${load.id}`,
      undefined,
      { sourceHandle: "source-bottom", targetHandle: "target-top", inactive: !load.in_service },
    ));
  });

  const addBusAttachment = (
    component: any,
    kind: string,
    tag: string,
    subtitle: string,
    detail: string,
    index: number,
    sourceToBus: boolean,
  ) => {
    const bus = fallbackForBus(component.bus_id);
    const side = index % 2 === 0 ? 1 : -1;
    const fallback = { x: bus.x + side * 250, y: bus.y + (index % 3) * 110 };
    const center = componentCenter(component, fallback);
    const componentNodeId = `${kind}:${component.id}`;
    addNode(nodes, componentNodeId, center, {
      kind,
      tag,
      title: component.name || component.id,
      subtitle,
      detail,
      hasBreaker: network.circuit_breakers.some((item: any) => item.protected_element_id === component.id),
      inactive: !component.in_service,
    });
    const componentOnLeft = center.x < bus.x;
    edges.push(connectionEdge(
      `edge:attachment:${component.id}`,
      sourceToBus ? componentNodeId : `bus:${component.bus_id}`,
      sourceToBus ? `bus:${component.bus_id}` : componentNodeId,
      undefined,
      {
        sourceHandle: componentOnLeft ? "source-right" : "source-left",
        targetHandle: componentOnLeft ? "target-left" : "target-right",
        inactive: !component.in_service,
      },
    ));
  };

  network.generators.forEach((generator: any, index) => {
    addBusAttachment(
      generator,
      "generator",
      generator.is_backup_only ? "BACKUP GENERATOR" : "GENERATOR",
      `${generator.sn_mva} MVA · ${generator.gen_type}`,
      generator.in_service ? "In service" : "Standby source",
      index,
      true,
    );
  });

  network.static_generators.forEach((generator: any, index) => {
    addBusAttachment(
      generator,
      "renewable",
      generator.source_kind === "solar_pv" ? "SOLAR PV" : "INVERTER SOURCE",
      `${(generator.p_mw * 1000).toLocaleString()} kW · ${generator.source_kind}`,
      "Distributed generation",
      index,
      true,
    );
  });

  network.battery_storages.forEach((battery: any, index) => {
    addBusAttachment(
      battery,
      "storage",
      "BATTERY STORAGE",
      `${(battery.max_p_mw * 1000).toLocaleString()} kW · ${battery.max_e_mwh} MWh`,
      `State of charge ${battery.soc_percent}%`,
      index,
      true,
    );
  });

  network.shunt_capacitors.forEach((capacitor: any, index) => {
    addBusAttachment(
      capacitor,
      "capacitor",
      "CAPACITOR BANK",
      `${(capacitor.q_mvar * 1000).toLocaleString()} kvar`,
      `${capacitor.steps} step(s)`,
      index,
      false,
    );
  });

  network.switches.forEach((switchgear: any) => {
    if (switchgear.element_type !== "bus" || !busCenters.has(switchgear.element_id)) return;
    const from = fallbackForBus(switchgear.bus_id);
    const to = fallbackForBus(switchgear.element_id);
    const center = componentCenter(switchgear, { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 - 70 });
    const switchNodeId = `switch:${switchgear.id}`;
    addNode(nodes, switchNodeId, center, {
      kind: "switch",
      tag: switchgear.switch_type === "TIE" ? "BUS TIE" : "SWITCH",
      title: switchgear.name || switchgear.id,
      subtitle: `${switchgear.closed ? "Closed" : "Open"} · ${voltageLabel(switchgear.voltage_level_kv)}`,
      detail: switchgear.closed ? "Connected bus sections" : "Bus sections isolated",
      symbolOpen: !switchgear.closed,
      inactive: !switchgear.closed,
    });
    edges.push(connectionEdge(
      `edge:switch-from:${switchgear.id}`,
      `bus:${switchgear.bus_id}`,
      switchNodeId,
      undefined,
      { sourceHandle: "source-right", targetHandle: "target-left", tie: true, inactive: !switchgear.closed },
    ));
    edges.push(connectionEdge(
      `edge:switch-to:${switchgear.id}`,
      switchNodeId,
      `bus:${switchgear.element_id}`,
      undefined,
      { sourceHandle: "source-right", targetHandle: "target-left", tie: true, inactive: !switchgear.closed },
    ));
  });

  return { nodes, edges };
}

export const SingleLineDiagram: React.FC<{ network: ElectricalNetwork; onSaveLayout?: (nodes: Node[]) => Promise<void> }> = ({ network, onSaveLayout }) => {
  const graph = useMemo(() => buildSingleLineGraph(network), [network]);
  const [nodes, setNodes, onNodesChange] = useNodesState(graph.nodes);
  const [edges, , onEdgesChange] = useEdgesState(graph.edges);
  const [saving, setSaving] = useState(false);
  const equipmentCount =
    network.transformers.length +
    network.cables.length +
    network.lines.length +
    network.loads.length +
    network.generators.length +
    network.static_generators.length +
    network.battery_storages.length;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap gap-2">
          <span className="sld-legend"><i className="sld-legend__line" /> Energized connection</span>
          <span className="sld-legend"><i className="sld-legend__line sld-legend__line--standby" /> Standby / open</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-slate-500">
          <span className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-1 font-medium text-sky-800">Electrical single-line symbols · labels show ratings and state</span>
          <span>{network.buses.length} buses · {equipmentCount} connected equipment · {network.circuit_breakers.length} breakers</span>
        </div>
      </div>
      <div className="sld-canvas">
        {graph.nodes.length === 0 ? (
          <div className="sld-empty">This network has no modeled electrical components yet.</div>
        ) : (
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ padding: 0.16, minZoom: 0.35, maxZoom: 1 }}
            minZoom={0.2}
            maxZoom={1.5}
            nodesDraggable={Boolean(onSaveLayout)}
            nodesConnectable={false}
            elementsSelectable={false}
            proOptions={{ hideAttribution: true }}
          >
            <Background color="#cbd5e1" gap={22} size={1} />
            <Controls showInteractive={false} />
          </ReactFlow>
        )}
      </div>
      {onSaveLayout && <div className="flex justify-end"><button disabled={saving} onClick={async () => { setSaving(true); try { await onSaveLayout(nodes); } finally { setSaving(false); } }} className="rounded bg-sky-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50">{saving ? "Saving layout…" : "Save diagram layout"}</button></div>}
      <p className="text-[11px] text-slate-500">
        This view shows electrical connectivity, not physical equipment placement. A 3D layout needs verified site coordinates and equipment dimensions, which are not part of this network model. Do not use this visual aid as an approved construction drawing.
      </p>
    </div>
  );
};

import type { ElectricalNetwork } from "../../types/circuitproof";

export type Device = {
  id: string;
  raw: Record<string, any>;
  data: {
    kind: string;
    tag: string;
    rating: string;
    detail: string;
    inactive: boolean;
    hasBreaker: boolean;
  };
};
type Link = { source: string; target: string };
export const colors: Record<string, string> = {
  bus: "#036997",
  transformer: "#7141bd",
  branch: "#b45511",
  source: "#007b62",
  generator: "#007b62",
  renewable: "#007b62",
  storage: "#007b62",
  load: "#2451aa",
  capacitor: "#9146aa",
  breaker: "#b23c23",
  switch: "#b45511",
};
export const fmt = (n: number) =>
  Number.isFinite(n) ? Number(n.toFixed(3)).toString() : "—";
const voltage = (v: number) => (v < 1 ? fmt(v * 1000) + " V" : fmt(v) + " kV");

export function demand(loads: ElectricalNetwork["loads"]) {
  let p = 0,
    q = 0;
  for (const l of loads)
    if (l.in_service !== false) {
      p += l.p_mw * (l.demand_factor ?? 1) * 1000;
      q += (l.q_mvar ?? 0) * (l.demand_factor ?? 1) * 1000;
    }
  const s = Math.hypot(p, q);
  return { p, q, s, pf: s ? p / s : NaN };
}

export function buildSingleLineGraph(n: ElectricalNetwork) {
  const nodes: Device[] = [],
    edges: Link[] = [];
  function add(
    raw: any,
    kind: string,
    tag: string,
    rating: string,
    detail = "",
  ) {
    const id = kind + ":" + raw.id;
    nodes.push({
      id,
      raw,
      data: {
        kind,
        tag,
        rating,
        detail,
        inactive:
          raw.in_service === false ||
          raw.closed === false ||
          raw.step_active === 0,
        hasBreaker: n.circuit_breakers.some(
          (b) => b.protected_element_id === raw.id,
        ),
      },
    });
    return id;
  }
  function link(source: string, target: string) {
    edges.push({ source, target });
  }
  const bus = (id: string) => "bus:" + id;
  for (const b of n.buses)
    add(
      b,
      "bus",
      b.is_critical_bus ? "Critical bus" : "Busbar",
      voltage(b.voltage_level_kv),
      b.bus_type,
    );
  for (const g of n.grid_sources)
    link(
      add(
        g,
        "source",
        "Utility",
        voltage(g.voltage_level_kv),
        g.s_sc_max_mva ? g.s_sc_max_mva + " MVA fault level" : "",
      ),
      bus(g.bus_id),
    );
  for (const t of n.transformers) {
    const id = add(
      t,
      "transformer",
      "Transformer",
      t.sn_mva + " MVA · " + t.vn_hv_kv + "/" + t.vn_lv_kv + " kV",
      "Z " +
        t.vk_percent +
        "% · " +
        (t.vector_group ?? "") +
        " · LV " +
        fmt((t.sn_mva * 1000) / (Math.sqrt(3) * t.vn_lv_kv)) +
        " A rated",
    );
    link(bus(t.hv_bus_id), id);
    link(id, bus(t.lv_bus_id));
  }
  for (const b of [...n.cables, ...n.lines]) {
    const runs = b.parallel_runs ?? 1;
    const id = add(
      b,
      "branch",
      n.cables.includes(b) ? "Cable" : "Line",
      runs +
        " × " +
        fmt(b.length_km * 1000) +
        " m · " +
        fmt(b.max_i_ka * runs * 1000) +
        " A total",
      "Series R + jX = " +
        fmt((b.r_ohm_per_km * b.length_km) / runs) +
        " + j" +
        fmt((b.x_ohm_per_km * b.length_km) / runs) +
        " Ω",
    );
    link(bus(b.from_bus_id), id);
    link(id, bus(b.to_bus_id));
  }
  for (const l of n.loads) {
    const { p, q, pf, s } = demand([{ ...l, in_service: true }]);
    const v = n.buses.find((b) => b.id === l.bus_id)?.voltage_level_kv;
    link(
      bus(l.bus_id),
      add(
        l,
        "load",
        l.is_critical ? "Critical load" : "Load",
        fmt(p) + " kW · PF " + fmt(pf),
        fmt(q) + " kvar · " + fmt(s / (Math.sqrt(3) * v)) + " A nominal",
      ),
    );
  }
  for (const g of n.generators)
    link(
      add(g, "generator", "Generator", g.sn_mva + " MVA", g.gen_type),
      bus(g.bus_id),
    );
  for (const g of n.static_generators)
    link(
      add(
        g,
        "renewable",
        g.source_kind === "wind" ? "Wind" : "Inverter",
        fmt(g.p_mw * 1000) + " kW",
        g.panel_count
          ? g.panel_count + " × " + g.panel_watts + " W panels"
          : g.source_kind,
      ),
      bus(g.bus_id),
    );
  for (const b of n.battery_storages)
    link(
      add(
        b,
        "storage",
        (b.storage_kind || "Battery").replace(/_/g, " "),
        b.max_e_mwh + " MWh",
        b.soc_percent + "% SOC · " + fmt(b.max_p_mw * 1000) + " kW",
      ),
      bus(b.bus_id),
    );
  for (const c of n.shunt_capacitors)
    link(
      bus(c.bus_id),
      add(
        c,
        "capacitor",
        "Capacitor",
        fmt(c.q_mvar * 1000) + " kvar",
        c.step_active + "/" + c.steps + " steps",
      ),
    );
  for (const sw of n.switches.filter((s) => s.element_type === "bus")) {
    const id = add(sw, "switch", sw.switch_type, sw.closed ? "Closed" : "Open");
    link(bus(sw.bus_id), id);
    link(id, bus(sw.element_id));
  }
  return { nodes, edges };
}

// Insert series devices at their specified terminal, including both sides of a transformer.
export function withProtection(n: ElectricalNetwork) {
  const graph = buildSingleLineGraph(n);
  const warnings: string[] = [];
  const ids = new Set(graph.nodes.map((d) => d.id));
  const edges = graph.edges.filter((e) => {
    if (ids.has(e.source) && ids.has(e.target)) return true;
    warnings.push("Missing terminal on " + e.source + " → " + e.target);
    return false;
  });
  const links: Link[] = [];
  const devices = [
    ...n.circuit_breakers,
    ...n.switches.filter((s) => s.element_type !== "bus"),
  ];
  const used = new Set();
  for (const e of edges) {
    const fromBus = e.source.startsWith("bus:");
    const terminal = fromBus ? e.source : e.target,
      equipment = fromBus ? e.target : e.source;
    let source = e.source;
    for (const raw of devices) {
      if (
        used.has(raw) ||
        "bus:" + raw.bus_id !== terminal ||
        (raw.protected_element_id ?? raw.element_id) !==
          equipment.slice(equipment.indexOf(":") + 1)
      )
        continue;
      used.add(raw);
      const breaker = !!raw.protected_element_id;
      const kind = breaker ? "breaker" : "switch",
        id = kind + ":" + raw.id;
      const relay = n.protection_relays
        .filter((r) => r.breaker_id === raw.id)
        .map(
          (r) =>
            r.id +
            " · " +
            r.curve_type +
            " · " +
            r.pickup_current_a +
            " A · TMS " +
            r.tms,
        )
        .join(" / ");
      graph.nodes.push({
        id,
        raw,
        data: {
          kind,
          tag: breaker ? "CB" : raw.switch_type,
          hasBreaker: false,
          inactive: raw.closed === false || raw.in_service === false,
          rating:
            (raw.closed === false ? "Open" : "Closed") +
            (breaker
              ? " · " +
                raw.rated_current_a +
                " A · " +
                raw.breaking_capacity_ka +
                " kA"
              : ""),
          detail: relay,
        },
      });
      links.push({ source, target: id });
      source = id;
    }
    links.push({ source, target: e.target });
  }
  for (const d of devices)
    if (!used.has(d)) warnings.push("Unmatched device " + d.id);
  return { nodes: graph.nodes, edges: links, warnings };
}

export type Point = { x: number; y: number };
export type Drawing = {
  width: number;
  height: number;
  nodes: (Device & Point)[];
  wires: { points: Point[]; inactive: boolean }[];
};
export const W = 230,
  H = 62,
  axis = 28;

export async function layout(
  graph: ReturnType<typeof withProtection>,
): Promise<Drawing> {
  const { default: ELK } = await import("elkjs/lib/elk.bundled.js");
  const result: import("elkjs").ElkNode = await new ELK().layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "DOWN",
      "elk.edgeRouting": "ORTHOGONAL",
      "elk.layered.spacing.nodeNodeBetweenLayers": "32",
      "elk.padding": "[top=20,left=20,bottom=20,right=20]",
    },
    children: graph.nodes.map(({ id }) => ({
      id,
      width: W,
      height: H,
      layoutOptions: { "elk.portConstraints": "FIXED_POS" },
      ports: ["NORTH", "SOUTH"].map((side, i) => ({
        id: id + side,
        width: 0,
        height: 0,
        x: axis,
        y: i * H,
        layoutOptions: { "elk.port.side": side },
      })),
    })),
    edges: graph.edges.map(({ source, target }, i) => ({
      id: "e" + i,
      sources: [source + "SOUTH"],
      targets: [target + "NORTH"],
    })),
  });
  const inactive = new Set(
    graph.nodes.filter((n) => n.data.inactive).map((n) => n.id),
  );
  const positions = new Map(result.children!.map((n) => [n.id, n]));
  return {
    width: result.width!,
    height: result.height!,
    nodes: graph.nodes.map((d) => ({
      ...d,
      x: positions.get(d.id)!.x!,
      y: positions.get(d.id)!.y!,
    })),
    wires: result.edges!.flatMap((e) => {
      const link = graph.edges[Number(e.id.slice(1))];
      return (e.sections ?? []).map((s) => ({
        points: [s.startPoint, ...(s.bendPoints ?? []), s.endPoint],
        inactive: inactive.has(link.source) || inactive.has(link.target),
      }));
    }),
  };
}

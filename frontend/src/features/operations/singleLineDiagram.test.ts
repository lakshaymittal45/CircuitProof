import { describe, expect, it } from "vitest";
import type { ElectricalNetwork } from "../../types/circuitproof";
import { buildSingleLineGraph } from "./SingleLineDiagram";
import { demand, layout, withProtection, axis, H } from "./networkDrawing";

describe("buildSingleLineGraph", () => {
  it("applies demand factors and combines signed reactive loads before computing PF", () => {
    expect(
      demand([
        { p_mw: 2, q_mvar: 1, demand_factor: 0.5 },
        { p_mw: 0, q_mvar: -0.5 },
        { p_mw: 5, in_service: false },
      ]),
    ).toEqual({ p: 1000, q: 0, s: 1000, pf: 1 });
  });

  it("draws source, transformer, feeder, bus and load connections from the network", async () => {
    const network: ElectricalNetwork = {
      schema_version: "1.0",
      network_id: "NETWORK_1",
      name: "Test Network",
      frequency_hz: 50,
      architecture_type: "radial",
      version: 1,
      buses: [
        {
          id: "BUS_MV",
          name: "11 kV Bus",
          voltage_level_kv: 11,
          display: { x: 400, y: 40 },
        },
        {
          id: "BUS_LV",
          name: "415 V Bus",
          voltage_level_kv: 0.415,
          display: { x: 400, y: 310 },
        },
        {
          id: "BUS_LOAD",
          name: "Process Panel",
          voltage_level_kv: 0.415,
          display: { x: 400, y: 460 },
        },
      ],
      grid_sources: [
        {
          id: "GRID_1",
          name: "Utility",
          bus_id: "BUS_MV",
          voltage_level_kv: 11,
        },
      ],
      transformers: [
        {
          id: "TX_1",
          name: "Main Transformer",
          hv_bus_id: "BUS_MV",
          lv_bus_id: "BUS_LV",
          voltage_level_kv: 11,
          vn_hv_kv: 11,
          vn_lv_kv: 0.415,
          sn_mva: 2,
          vk_percent: 6,
        },
      ],
      cables: [
        {
          id: "CBL_1",
          name: "Process Feeder",
          from_bus_id: "BUS_LV",
          to_bus_id: "BUS_LOAD",
          voltage_level_kv: 0.415,
          length_km: 0.1,
          parallel_runs: 2,
          max_i_ka: 0.5,
        },
      ],
      loads: [
        {
          id: "LOAD_1",
          name: "Process Load",
          bus_id: "BUS_LOAD",
          p_mw: 0.8,
          q_mvar: 0.2,
          is_critical: true,
        },
      ],
      lines: [],
      generators: [],
      static_generators: [],
      battery_storages: [],
      shunt_capacitors: [],
      switches: [],
      circuit_breakers: [
        { id: "CB_1", protected_element_id: "CBL_1", breaking_capacity_ka: 25 },
      ],
      protection_relays: [],
      assumptions: [],
    };

    const { nodes, edges } = buildSingleLineGraph(network);
    const nodeIds = new Set(nodes.map((node) => node.id));

    expect(nodeIds).toEqual(
      new Set([
        "bus:BUS_MV",
        "bus:BUS_LV",
        "bus:BUS_LOAD",
        "source:GRID_1",
        "transformer:TX_1",
        "load:LOAD_1",
        "branch:CBL_1",
      ]),
    );
    expect(edges).toHaveLength(6);
    expect(
      edges.every(
        (edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target),
      ),
    ).toBe(true);
    expect(
      nodes.find((node) => node.id === "branch:CBL_1")?.data.hasBreaker,
    ).toBe(true);
    expect(edges).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          source: "source:GRID_1",
          target: "bus:BUS_MV",
        }),
        expect.objectContaining({
          source: "bus:BUS_MV",
          target: "transformer:TX_1",
        }),
        expect.objectContaining({
          source: "transformer:TX_1",
          target: "bus:BUS_LV",
        }),
        expect.objectContaining({
          source: "branch:CBL_1",
          target: "bus:BUS_LOAD",
        }),
      ]),
    );
    Object.assign(network.circuit_breakers[0], {
      bus_id: "BUS_LV",
      closed: false,
      rated_current_a: 800,
    });
    network.switches.push({
      id: "SW",
      element_type: "transformer",
      bus_id: "BUS_LV",
      element_id: "TX_1",
      closed: true,
    });
    const graph = withProtection(network);
    expect(graph.warnings).toEqual([]);
    expect(graph.edges).toContainEqual({
      source: "switch:SW",
      target: "bus:BUS_LV",
    });
    expect(graph.edges).toContainEqual({
      source: "bus:BUS_LV",
      target: "breaker:CB_1",
    });
    const drawing = await layout(graph);
    expect(drawing.wires.filter((w) => w.inactive)).toHaveLength(2);
    expect(drawing.wires).toHaveLength(graph.edges.length);
    for (const { source, target } of graph.edges) {
      const a = drawing.nodes.find((d) => d.id === source)!;
      const b = drawing.nodes.find((d) => d.id === target)!;
      expect(
        drawing.wires.some(
          ({ points: p }) =>
            p[0].x === a.x + axis &&
            p[0].y === a.y + H &&
            p[p.length - 1].x === b.x + axis &&
            p[p.length - 1].y === b.y,
        ),
      ).toBe(true);
    }
  });
});

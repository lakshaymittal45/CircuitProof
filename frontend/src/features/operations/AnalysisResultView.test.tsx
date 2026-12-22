import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AnalysisResultView } from "./AnalysisResultView";

describe("AnalysisResultView", () => {
  it("shows load-flow measurements as readable tables instead of serialized JSON", () => {
    const { container } = render(
      <AnalysisResultView
        mode="electrical-analysis"
        result={{
          load_flow: {
            converged: true,
            power_balance: { facility_power_factor: 0.96, total_losses_mw: 0.012 },
            bus_voltages: [
              { bus_id: "BUS_MV", name: "Main Bus", vn_kv: 11, vm_pu: 0.99, va_degree: 0, within_limits: true },
            ],
            transformer_loadings: [],
            branch_loadings: [],
          },
          transformer_analysis: { transformers: [] },
          cable_analysis: { branches: [] },
        }}
      />,
    );

    expect(screen.getAllByText("Main Bus").length).toBeGreaterThan(0);
    expect(screen.getByText("0.96")).toBeInTheDocument();
    expect(screen.getByText("12 kW")).toBeInTheDocument();
    expect(container.querySelector("pre")).toBeNull();
  });

  it("summarizes ProofCheck and exposes its engineering evidence", () => {
    render(
      <AnalysisResultView
        mode="proofcheck"
        result={{
          counts: { PASS: 1, FAIL: 0 },
          overall_verified: true,
          records: [
            {
              rule_code: "VOLTAGE-001",
              title: "Bus voltage within limits",
              calculated_value: "0.99 pu",
              acceptance_threshold: "0.95–1.05 pu",
              status: "PASS",
              explanation: "Voltage is within the specified range.",
            },
          ],
        }}
      />,
    );

    expect(screen.getByText("All applicable checks passed.")).toBeInTheDocument();
    expect(screen.getByText("Bus voltage within limits")).toBeInTheDocument();
    expect(screen.getByText("VOLTAGE-001")).toBeInTheDocument();
  });
});

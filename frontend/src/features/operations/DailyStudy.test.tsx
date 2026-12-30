import { render, screen, fireEvent } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { DailyStudy } from "./DailyStudy";
import { api } from "../../services/api";

vi.mock("../../services/api", () => ({ api: { dailyStudy: vi.fn() } }));

it("uses the study inputs, updates traces by hour and discards outdated readings", async () => {
  vi.mocked(api.dailyStudy).mockResolvedValue(
    Array.from({ length: 24 }, (_, hour) => ({
      hour,
      grid: hour * 10,
      load: 240,
      pv: 0,
      wind: 0,
      storage: 0,
      reactive: 5,
      losses: 1,
      balanced: true,
      speed: 3,
      irradiance: 0,
      violations: [],
      values: { TX_1: { "load %": hour }, BUS_1: { pu: 1 } },
    })),
  );
  render(<DailyStudy archId="test" />);
  fireEvent.change(screen.getByLabelText("Mean wind (m/s)"), {
    target: { value: 5 },
  });
  fireEvent.click(screen.getByText("Run day"));
  await screen.findByText("TX_1 · load %");
  expect(api.dailyStudy).toHaveBeenCalledWith("test", 1, 5, 1);
  fireEvent.change(screen.getByRole("slider"), { target: { value: 17 } });
  expect(screen.getAllByText("Grid 170 kW").length).toBeGreaterThan(0);
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "BUS_1" },
  });
  expect(screen.getByText("BUS_1 · pu")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Peak demand (%)"), {
    target: { value: 80 },
  });
  expect(screen.queryByRole("slider")).toBeNull();
});

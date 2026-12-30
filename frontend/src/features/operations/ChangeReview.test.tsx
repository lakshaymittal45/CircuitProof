import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import { api } from "../../services/api";
import type { Project } from "../../types/circuitproof";
import type { Message, Sample } from "../../types/study";
import { ChangeReview, PreviewForm } from "./ChangeReview";

vi.mock("../../services/api", () => ({
  api: { sendMessage: vi.fn(), decide: vi.fn() },
}));

const project = {
  id: "project",
  active_version_id: "v1",
  spec_hash: "current",
} as Project;
const sample: Sample = {
  outcome: "VIOLATION",
  load_pct: 120,
  voltage_delta_pu: 0,
  scenario_hash: "s",
  solver_status: "completed",
  unknowns: [],
  violations: [],
  measurements: { bus_voltages: [], engine_version: "3", limitations: [] },
  trials: [
    {
      instruction: "set F1 to 4 runs",
      cost_delta: 240,
      before_pct: 95,
      after_pct: 72,
      limit_pct: 80,
      unknowns: [],
      violations: [],
      outcome: "NO_VIOLATION_OBSERVED",
    },
  ],
};
const review: Message = {
  id: "review",
  role: "assistant",
  content: "Review",
  review: {
    state: "proposed",
    instruction: "set F1 to 4 runs",
    version: 1,
    base_version_id: "v1",
    base_hash: "model",
    spec_hash: "current",
    before: sample,
    reference: "job/2",
  },
};

it("previews a trial at the original sample and links the repeat only after approval", async () => {
  const refresh = vi.fn();
  vi.mocked(api.sendMessage).mockResolvedValue([
    { role: "user", id: "user", content: "request" },
    review,
  ]);
  vi.mocked(api.decide).mockResolvedValue({
    ...review,
    review: {
      ...review.review!,
      state: "approved",
      new_version: 2,
      proofcheck: { FAIL: 1 },
      repeat_id: "again",
    },
  });
  render(
    <MemoryRouter>
      <PreviewForm
        project={project}
        refresh={refresh}
        sample={sample}
        runId="job"
        index={2}
      />
    </MemoryRouter>,
  );
  fireEvent.click(screen.getByText("Use this change"));
  expect(api.sendMessage).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Preview change"));
  fireEvent.click(await screen.findByText("Approve & reverify"));
  expect(api.sendMessage).toHaveBeenCalledWith("project", "set F1 to 4 runs", {
    run_id: "job",
    case_index: 2,
  });
  expect(await screen.findByText("View repeated challenge")).toHaveAttribute(
    "href",
    "/challenge?study=again",
  );
  expect(screen.getByText(/Saved v2/)).toHaveTextContent("Review required");
  expect(refresh).toHaveBeenCalledTimes(1);
});

it("disables approval for superseded requirements", () => {
  render(
    <MemoryRouter>
      <ChangeReview
        project={{ ...project, spec_hash: "revised" }}
        message={review}
        refresh={vi.fn()}
      />
    </MemoryRouter>,
  );
  expect(screen.getByText("Approve & reverify")).toBeDisabled();
});

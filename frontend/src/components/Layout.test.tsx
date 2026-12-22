import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import type { Project } from "../types/circuitproof";
import { Layout } from "./Layout";

const project: Project = {
  id: "project-1",
  name: "Plant Upgrade",
  description: "Distribution design",
  installation_type: "industrial_manufacturing",
  standards_jurisdiction: "IEC",
  frequency_hz: 50,
  nominal_voltage_kv: 11,
  lv_voltage_kv: 0.415,
  active_architecture_id: null,
  active_version_id: null,
  status: "draft",
  architecture_count: 0,
  verification_summary: { PASS: 0, FAIL: 0, UNKNOWN: 0, NOT_APPLICABLE: 0, PENDING: 0 },
  latest_simulation_status: null,
  latest_optimization: null,
  created_at: "2025-01-01T00:00:00Z",
  updated_at: "2025-01-01T00:00:00Z",
};

const renderLayout = (onDeleteProject = vi.fn(async () => true), onExportProject = vi.fn()) =>
  render(
    <MemoryRouter>
      <Layout
        projects={[project]}
        activeProject={project}
        onSelectProject={vi.fn()}
        onCreateDemo={vi.fn()}
        onExportProject={onExportProject}
        onDeleteProject={onDeleteProject}
        exportingProject={false}
        deletingProject={false}
        actionError={null}
        darkMode={false}
        onToggleTheme={vi.fn()}
      >
        <div>Page</div>
      </Layout>
    </MemoryRouter>,
  );

describe("Layout project actions", () => {
  it("exports the active project from the workspace header", () => {
    const exportProject = vi.fn();
    renderLayout(vi.fn(async () => true), exportProject);

    fireEvent.click(screen.getByRole("button", { name: "Export project" }));

    expect(exportProject).toHaveBeenCalledOnce();
  });

  it("requires the exact project name before deleting it", async () => {
    const deleteProject = vi.fn(async () => true);
    renderLayout(deleteProject);

    fireEvent.click(screen.getByRole("button", { name: "Delete project" }));
    const dialog = screen.getByRole("dialog");
    const confirmButton = within(dialog).getByRole("button", { name: "Delete project" });
    const nameInput = screen.getByRole("textbox", { name: /type/i });

    expect(confirmButton).toBeDisabled();
    fireEvent.change(nameInput, { target: { value: "Plant Upgrade" } });
    expect(confirmButton).toBeEnabled();
    fireEvent.click(confirmButton);

    await waitFor(() => expect(deleteProject).toHaveBeenCalledOnce());
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });
});

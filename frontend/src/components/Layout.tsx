import React, { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Download,
  Cpu,
  FileText,
  FolderPlus,
  GitBranch,
  History,
  LayoutDashboard,
  Layers,
  Menu,
  Network,
  Play,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sun,
  Moon,
  Trash2,
  Wrench,
  X,
  Zap,
  LogOut,
} from "lucide-react";
import type { Project } from "../types/circuitproof";

interface LayoutProps {
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (id: string) => void;
  onCreateDemo: () => void;
  onExportProject: () => void;
  onDeleteProject: () => Promise<boolean>;
  exportingProject: boolean;
  deletingProject: boolean;
  actionError: string | null;
  darkMode: boolean;
  onToggleTheme: () => void;
  onLogout?: () => void;
  children: React.ReactNode;
}

const NAV_SECTIONS = [
  {
    label: "Workspace",
    items: [
      { to: "/", label: "Project overview", icon: LayoutDashboard },
      { to: "/new-project", label: "New project", icon: FolderPlus },
      { to: "/requirements", label: "Requirements", icon: Sliders },
    ],
  },
  {
    label: "Design",
    items: [
      { to: "/architectures", label: "Architectures", icon: Layers },
      { to: "/diagram", label: "Single-line & 3D", icon: Network },
    ],
  },
  {
    label: "Engineering studies",
    items: [
      { to: "/electrical-analysis", label: "Load flow", icon: Activity },
      { to: "/short-circuit", label: "Short-circuit", icon: Zap },
      { to: "/protection", label: "Protection", icon: ShieldAlert },
      { to: "/optimization", label: "Optimization", icon: Cpu },
      { to: "/challenge", label: "Engineering Adversary", icon: ShieldAlert },
      { to: "/scenarios", label: "Scenarios", icon: Play },
    ],
  },
  {
    label: "Verification & records",
    items: [
      { to: "/proofcheck", label: "ProofCheck", icon: ShieldCheck },
      { to: "/repair", label: "Design repair", icon: Wrench },
      { to: "/reports", label: "Reports & exports", icon: FileText },
      { to: "/history", label: "Project history", icon: History },
      { to: "/settings", label: "System settings", icon: Settings },
    ],
  },
];

export const Layout: React.FC<LayoutProps> = ({
  projects,
  activeProject,
  onSelectProject,
  onCreateDemo,
  onExportProject,
  onDeleteProject,
  exportingProject,
  deletingProject,
  actionError,
  darkMode,
  onToggleTheme,
  onLogout,
  children,
}) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [confirmationName, setConfirmationName] = useState("");

  const deleteProject = async () => {
    const deleted = await onDeleteProject();
    if (!deleted) return;
    setDeleteDialogOpen(false);
    setConfirmationName("");
  };

  return (
    <div className={`min-h-screen flex ${darkMode ? "bg-slate-950 text-slate-100" : "bg-slate-100 text-slate-900"}`}>
      {sidebarOpen && <button aria-label="Close navigation" onClick={() => setSidebarOpen(false)} className="fixed inset-0 z-20 bg-slate-950/40 lg:hidden" />}
      <aside className={`fixed inset-y-0 left-0 z-30 flex w-64 shrink-0 flex-col border-r transition-transform lg:static lg:translate-x-0 ${sidebarOpen ? "translate-x-0" : "-translate-x-full"} ${darkMode ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200"}`}>
        <div className={`flex items-center justify-between border-b px-4 py-4 ${darkMode ? "border-slate-800" : "border-slate-200"}`}>
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded bg-sky-500/15 border border-sky-500/40 flex items-center justify-center text-sky-400">
              <GitBranch className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wider uppercase">CircuitProof</div>
              <div className="text-[10px] text-slate-500">Electrical design workspace</div>
            </div>
          </div>
          <button aria-label="Close navigation" onClick={() => setSidebarOpen(false)} className="rounded p-1 text-slate-500 hover:bg-slate-100 lg:hidden">
            <X className="h-4 w-4" />
          </button>
        </div>

        {projects.length > 0 && (
          <div className={`border-b px-3 py-3 ${darkMode ? "border-slate-800" : "border-slate-200"}`}>
            <div className="mb-2 px-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Projects</div>
            <div className="max-h-32 space-y-1 overflow-y-auto">
              {projects.slice(0, 6).map((project) => (
                <button
                  key={project.id}
                  onClick={() => onSelectProject(project.id)}
                  className={`w-full truncate rounded-md border px-2 py-1.5 text-left text-[11px] ${activeProject?.id === project.id ? "border-sky-700 bg-sky-950/40 text-sky-300" : darkMode ? "border-transparent text-slate-400 hover:bg-slate-800" : "border-transparent text-slate-600 hover:bg-slate-100"}`}
                  title={project.name}
                >
                  {project.name}
                </button>
              ))}
            </div>
          </div>
        )}

        <nav className="flex-1 space-y-4 overflow-y-auto px-3 py-4">
          {NAV_SECTIONS.map((section) => (
            <section key={section.label}>
              <h2 className="mb-1.5 px-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">{section.label}</h2>
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      onClick={() => setSidebarOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-2.5 rounded-md border px-2.5 py-2 text-xs font-medium transition-colors ${
                          isActive
                            ? "border-sky-200 bg-sky-50 text-sky-800"
                            : darkMode
                              ? "border-transparent text-slate-300 hover:bg-slate-800 hover:text-white"
                              : "border-transparent text-slate-700 hover:bg-slate-100"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </section>
          ))}
        </nav>

        <div className={`space-y-2 border-t p-3 ${darkMode ? "border-slate-800" : "border-slate-200"}`}>
          <button
            onClick={onCreateDemo}
            className="w-full rounded-md bg-sky-700 px-2.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-sky-600"
          >
            Launch demo project
          </button>
          <div className="text-[10px] text-slate-500 leading-tight">
            Model · Analyze · Verify
          </div>
          <button
            onClick={() => {
              if (onLogout) void onLogout();
              else {
                localStorage.removeItem("circuitproof.access_token");
                window.location.reload();
              }
            }}
            className="flex w-full items-center gap-2 rounded px-2 py-2 text-xs text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className={`min-h-14 border-b px-4 py-2.5 sm:px-5 ${darkMode ? "bg-slate-900/60 border-slate-800" : "bg-white border-slate-200"}`}>
          <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button aria-label="Open navigation" aria-expanded={sidebarOpen} onClick={() => setSidebarOpen(true)} className="rounded border border-slate-300 p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden">
              <Menu className="h-4 w-4" />
            </button>
            <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Active Project:</span>
            <select
              aria-label="Active Project"
              value={activeProject?.id || ""}
              onChange={(e) => onSelectProject(e.target.value)}
              className={`min-w-0 max-w-[min(48vw,28rem)] rounded-md border px-2.5 py-2 text-xs font-medium ${darkMode ? "bg-slate-950 border-slate-700 text-slate-100" : "bg-slate-50 border-slate-300 text-slate-900"}`}
            >
              {projects.length === 0 && <option value="">No projects — create or launch demo</option>}
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.nominal_voltage_kv} kV / {Math.round(p.lv_voltage_kv * 1000)} V)
                </option>
              ))}
            </select>
            {activeProject && (
              <div className="hidden lg:flex items-center gap-2 text-[11px] font-mono">
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-slate-600">
                  {activeProject.status.replace(/_/g, " ")}
                </span>
                {activeProject.verification_summary?.FAIL > 0 && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-1 text-red-700">
                    <AlertTriangle className="w-3 h-3" /> {activeProject.verification_summary.FAIL} FAIL
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            {activeProject && (
              <>
                <button onClick={onExportProject} disabled={exportingProject || deletingProject} aria-label="Export project" title="Export complete project" className="rounded-md border border-slate-300 p-2 text-slate-600 hover:bg-slate-100 disabled:opacity-50">
                  {exportingProject ? <span className="text-[10px]">...</span> : <Download className="h-4 w-4" />}
                </button>
                <button onClick={() => { setConfirmationName(""); setDeleteDialogOpen(true); }} disabled={exportingProject || deletingProject} aria-label="Delete project" title="Delete project" className="rounded-md border border-red-200 p-2 text-red-600 hover:bg-red-50 disabled:opacity-50">
                  <Trash2 className="h-4 w-4" />
                </button>
              </>
            )}
            <button
              onClick={onToggleTheme}
              title={darkMode ? "Switch to light theme" : "Switch to dark theme"}
              aria-label={darkMode ? "Switch to light theme" : "Switch to dark theme"}
              className={`rounded-md border p-2 ${darkMode ? "border-slate-700 text-slate-300 hover:bg-slate-800" : "border-slate-300 text-slate-700 hover:bg-slate-100"}`}
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 sm:p-5 lg:p-7">
          {actionError && (
            <div role="alert" className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{actionError}</span>
            </div>
          )}
          {children}
        </main>
      </div>
      {deleteDialogOpen && activeProject && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/50 p-4" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget && !deletingProject) setDeleteDialogOpen(false);
        }}>
          <section role="dialog" aria-modal="true" aria-labelledby="delete-project-title" className={`w-full max-w-md rounded-xl border p-5 shadow-xl ${darkMode ? "border-slate-700 bg-slate-900 text-slate-100" : "border-slate-200 bg-white text-slate-900"}`}>
            <div className="flex items-start gap-3">
              <div className="rounded-full bg-red-50 p-2 text-red-700"><Trash2 className="h-5 w-5" /></div>
              <div>
                <h2 id="delete-project-title" className="text-base font-semibold">Delete this project?</h2>
                <p className="mt-1 text-sm text-slate-500">This permanently removes the project, its network models, analyses, and verification records. This cannot be undone.</p>
              </div>
            </div>
            <label htmlFor="delete-project-name" className="mt-4 block text-xs font-medium text-slate-600">
              Type <span className="font-semibold text-slate-900">{activeProject.name}</span> to confirm
            </label>
            <input id="delete-project-name" autoFocus value={confirmationName} onChange={(event) => setConfirmationName(event.target.value)} className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2 text-sm" />
            <div className="mt-5 flex justify-end gap-2">
              <button onClick={() => setDeleteDialogOpen(false)} disabled={deletingProject} className="rounded-md border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">Cancel</button>
              <button onClick={deleteProject} disabled={confirmationName !== activeProject.name || deletingProject} className="inline-flex items-center gap-1.5 rounded-md bg-red-700 px-3 py-2 text-xs font-semibold text-white hover:bg-red-600 disabled:cursor-not-allowed disabled:opacity-50">
                {deletingProject ? "Deleting..." : <><Trash2 className="h-3.5 w-3.5" /> Delete project</>}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
};

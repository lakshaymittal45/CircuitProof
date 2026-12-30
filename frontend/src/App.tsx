import React, { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ChallengePage } from "./features/operations/ChallengePage";
import { Layout } from "./components/Layout";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { NewProjectPage } from "./features/projects/NewProjectPage";
import { RequirementsPage } from "./features/requirements/RequirementsPage";
import { ArchitecturesPage } from "./features/architecture/ArchitecturesPage";
import { EngineeringOperationsPage } from "./features/operations/EngineeringOperationsPage";
import { api } from "./services/api";
import type { Project } from "./types/circuitproof";
import { LandingPage } from "./features/landing/LandingPage";
import { AuthPage } from "./features/auth/AuthPage";
import { useAuth } from "./auth/AuthContext";

export const App: React.FC = () => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [darkMode, setDarkMode] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [exportingProject, setExportingProject] = useState(false);
  const [deletingProject, setDeletingProject] = useState(false);
  const { firebaseUser, profile, sessionError, loading: authLoading, logout } = useAuth();
  const authenticated = Boolean(firebaseUser && profile);
  const [showAuthentication, setShowAuthentication] = useState(false);

  const refreshProjects = async () => {
    try {
      const items = await api.listProjects();
      setProjects(items);
      setActiveProject((current) => items.find((p) => p.id === current?.id) || items[0] || null);
      setActionError(null);
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not load projects. Check that the CircuitProof API is running.");
    }
  };

  useEffect(() => {
    if (authenticated) refreshProjects();
  }, [authenticated]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
    document.documentElement.classList.toggle("light", !darkMode);
  }, [darkMode]);

  if (authLoading) {
    return (
      <main className="grid min-h-screen place-items-center bg-slate-950 text-slate-300">
        <div className="text-sm">Restoring your CircuitProof session...</div>
      </main>
    );
  }

  const selectProject = async (id: string) => {
    if (!id) {
      setActiveProject(null);
      return;
    }
    try {
      setActiveProject(await api.getProject(id));
      setActionError(null);
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not open the selected project.");
    }
  };

  const createDemo = async () => {
    try {
      const project = await api.createDemoProject();
      await refreshProjects();
      setActiveProject(project);
      setActionError(null);
    } catch (error) {
      await refreshProjects();
      setActionError(error instanceof Error ? error.message : "Could not create the demo project.");
    }
  };

  const exportProject = async () => {
    if (!activeProject) return;
    setExportingProject(true);
    setActionError(null);
    try {
      const bundle = await api.exportProject(activeProject.id);
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      const safeName = activeProject.name.replace(/[^a-z0-9._-]+/gi, "-").replace(/^-+|-+$/g, "") || "circuitproof-project";
      link.href = url;
      link.download = `${safeName}.circuitproof.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not export the project.");
    } finally {
      setExportingProject(false);
    }
  };

  const deleteProject = async (): Promise<boolean> => {
    if (!activeProject) return false;
    setDeletingProject(true);
    setActionError(null);
    try {
      await api.deleteProject(activeProject.id);
      setActiveProject(null);
      await refreshProjects();
      return true;
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Could not delete the project.");
      return false;
    } finally {
      setDeletingProject(false);
    }
  };

  const operation = (mode: React.ComponentProps<typeof EngineeringOperationsPage>["mode"]) => (
    <EngineeringOperationsPage key={(activeProject?.id||"")+mode} project={activeProject} mode={mode} onUpdated={refreshProjects} />
  );

  return (
    <BrowserRouter>
      {!authenticated ? (
        showAuthentication || sessionError ? (
          <AuthPage
            onAuthenticated={() => undefined}
            onBack={() => setShowAuthentication(false)}
          />
        ) : (
          <LandingPage onStart={() => setShowAuthentication(true)} />
        )
      ) : (
      <Layout
        onLogout={() => void logout()}
        projects={projects}
        activeProject={activeProject}
        onSelectProject={selectProject}
        onCreateDemo={createDemo}
        onExportProject={exportProject}
        onDeleteProject={deleteProject}
        exportingProject={exportingProject}
        deletingProject={deletingProject}
        actionError={actionError}
        darkMode={darkMode}
        onToggleTheme={() => setDarkMode((value) => !value)}
      >
        <Routes>
          <Route path="/" element={<DashboardPage key={activeProject?.id} project={activeProject} onRefreshProject={refreshProjects} onCreateDemo={createDemo} />} />
          <Route path="/new-project" element={<NewProjectPage onProjectCreated={selectProject} onCreateDemo={createDemo} />} />
          <Route path="/requirements" element={<RequirementsPage project={activeProject} onSaved={refreshProjects} />} />
          <Route path="/architectures" element={<ArchitecturesPage project={activeProject} onUpdated={refreshProjects} />} />
          <Route path="/diagram" element={operation("diagram")} />
          <Route path="/electrical-analysis" element={operation("electrical-analysis")} />
          <Route path="/short-circuit" element={operation("short-circuit")} />
          <Route path="/protection" element={operation("protection")} />
          <Route path="/optimization" element={operation("optimization")} />
          <Route path="/proofcheck" element={operation("proofcheck")} />
          <Route path="/repair" element={operation("repair")} />
          <Route path="/challenge" element={<ChallengePage key={activeProject?.id} project={activeProject} refresh={refreshProjects} />} />
          <Route path="/scenarios" element={operation("scenarios")} />
          <Route path="/reports" element={operation("reports")} />
          <Route path="/history" element={operation("history")} />
          <Route path="/settings" element={operation("settings")} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
      )}
    </BrowserRouter>
  );
};

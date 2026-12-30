import type { ArchitectureCandidate, EngineeringSpecification, Project } from "../types/circuitproof";
import type { Bounds, Study, StudyHeader, Message, Sample } from "../types/study";
import { auth } from "../lib/firebase";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function fetchWithFirebaseAuth(path: string, options: RequestInit = {}): Promise<Response> {
  const user = auth?.currentUser ?? null;
  const headers = new Headers(options.headers);
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  headers.delete("Authorization");

  if (user) {
    const token = await user.getIdToken();
    if (!token.trim()) throw new Error("Firebase did not return an ID token.");
    headers.set("Authorization", `Bearer ${token}`);
  }

  const url = /^https?:\/\//i.test(path) ? path : `${API_BASE}${path}`;
  let res = await fetch(url, { ...options, headers });
  if (res.status === 401 && user) {
    const refreshedToken = await user.getIdToken(true);
    if (!refreshedToken.trim()) throw new Error("Firebase did not return a refreshed ID token.");
    headers.set("Authorization", `Bearer ${refreshedToken}`);
    res = await fetch(url, { ...options, headers });
  }
  return res;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetchWithFirebaseAuth(path, options);
  if (!res.ok) {
    throw new Error(await getResponseError(res));
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

async function getResponseError(res: Response): Promise<string> {
  const fallbackMessage = `HTTP ${res.status}`;
  const body = await res.text();
  try {
    const error: unknown = JSON.parse(body);
    const detail = typeof error === "object" && error !== null && "detail" in error
      ? error.detail
      : undefined;
    return typeof detail === "string"
      ? detail
      : JSON.stringify(detail ?? error) || fallbackMessage;
  } catch {
    return body || fallbackMessage;
  }
}

export const api = {
  authConfig: () => request<any>("/auth/config"),
  syncFirebaseSession: () => request<{ user: Record<string, unknown> }>("/auth/session", { method: "POST" }),
  register: (body: { email: string; password: string; full_name: string }) => request<any>("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body: { email: string; password: string }) => request<any>("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  googleLogin: (credential: string) => request<any>("/auth/google", { method: "POST", body: JSON.stringify({ credential }) }),
  sendPhoneOtp: (phone: string) => request<any>("/auth/phone/send", { method: "POST", body: JSON.stringify({ phone }) }),
  verifyPhoneOtp: (phone: string, code: string) => request<any>("/auth/phone/verify", { method: "POST", body: JSON.stringify({ phone, code }) }),
  profile: () => request<any>("/auth/profile"),
  updateProfile: (fullName: string) => request<any>("/auth/profile", { method: "PATCH", body: JSON.stringify({ full_name: fullName }) }),
  getSystemStatus: () => request<any>("/system/status"),
  getCatalog: (category?: string) => request<any[]>(category ? `/catalog?category=${category}` : "/catalog"),
  addCatalogItem: (body: any) => request<any>("/catalog", { method: "POST", body: JSON.stringify(body) }),
  getStandards: () => request<any[]>("/standards"),

  // Projects
  listProjects: () => request<Project[]>("/projects"),
  getProject: (id: string) => request<Project>(`/projects/${id}`),
  listMessages: (projectId: string) => request<Message[]>(`/projects/${projectId}/messages`),
  sendMessage: (projectId:string, content:string, context?:{run_id?:string;case_index?:number;restore_id?:string}) =>
    request<Message[]>(`/projects/${projectId}/messages`, {method:"POST",body:JSON.stringify({content,...context})}),
  decide: (projectId:string,id:string,decision:"approve"|"reject") =>
    request<Message>(`/projects/${projectId}/messages/${id}/${decision}`,{method:"POST"}),
  challenges: (projectId:string)=>request<StudyHeader[]>(`/projects/${projectId}/challenges`),
  challenge: (projectId:string,id:string)=>request<Study>(`/projects/${projectId}/challenges/${id}`),
  startChallenge: (projectId:string,bounds:Bounds)=>request<{id:string}>(`/projects/${projectId}/challenges`,{method:"POST",body:JSON.stringify(bounds)}),
  replay: (projectId:string,id:string,index:number)=>request<{matches:boolean;case:Sample}>(`/projects/${projectId}/challenges/${id}/replay/${index}`,{method:"POST"}),
  listUploads: (projectId: string) => request<any[]>(`/projects/${projectId}/uploads`),
  uploadFile: async (projectId: string, file: File) => {
    const data = new FormData(); data.append("file", file);
    const response = await fetchWithFirebaseAuth(`/projects/${projectId}/uploads`, { method: "POST", body: data });
    if (!response.ok) { const result = await response.json().catch(() => ({})); throw new Error(result.detail || `Upload failed (${response.status})`); }
    return response.json();
  },
  createProject: (body: any) => request<Project>("/projects", { method: "POST", body: JSON.stringify(body) }),
  createDemoProject: () => request<Project>("/projects/demo", { method: "POST" }),
  exportProject: (id: string) => request<Record<string, any>>(`/projects/${id}/export`),
  deleteProject: (id: string) => request<void>(`/projects/${id}`, { method: "DELETE" }),

  // Requirements
  getRequirements: (projectId: string) => request<any>(`/projects/${projectId}/requirements`),
  saveRequirements: (projectId: string, body: { raw_input?: any; specification?: EngineeringSpecification }) =>
    request<any>(`/projects/${projectId}/requirements`, { method: "POST", body: JSON.stringify(body) }),
  interpretRequirements: (projectId: string, prompt: string, applyExplicitAssumptions = true) =>
    request<any>(`/projects/${projectId}/requirements/interpret`, {
      method: "POST",
      body: JSON.stringify({ prompt, apply_explicit_assumptions: applyExplicitAssumptions, save_to_project: true }),
    }),

  // Network & DAG
  getActiveNetwork: (projectId: string) => request<any>(`/projects/${projectId}/network`),
  updateActiveNetwork: (projectId: string, network: any, changeSummary: string) =>
    request<any>(`/projects/${projectId}/network`, {
      method: "PUT",
      body: JSON.stringify({ network, change_summary: changeSummary }),
    }),
  getNetworkVersions: (projectId: string) => request<any[]>(`/projects/${projectId}/network/versions`),
  getDependencyDag: (projectId: string) => request<any>(`/projects/${projectId}/dependency-dag`),

  // Architectures
  generateArchitectures: (projectId: string, requestedTopologies?: string[]) =>
    request<ArchitectureCandidate[]>(`/projects/${projectId}/architectures/generate`, {
      method: "POST",
      body: JSON.stringify({ requested_topologies: requestedTopologies || null }),
    }),
  listArchitectures: (projectId: string) => request<ArchitectureCandidate[]>(`/projects/${projectId}/architectures`),
  selectArchitecture: (archId: string) => request<ArchitectureCandidate>(`/architectures/${archId}/select`, { method: "POST" }),

  // Simulations
  runSimulationBundle: (archId: string) => request<any>(`/architectures/${archId}/simulate`, { method: "POST" }),
  dailyStudy: (id:string,sun:number,wind:number,demand:number) =>
    request<import("../features/operations/DailyStudy").Hour[]>(`/architectures/${id}/daily-study?sun=${sun}&wind=${wind}&demand=${demand}`, {method:"POST"}),
  runLoadFlow: (archId: string, algorithm = "nr") => request<any>(`/architectures/${archId}/load-flow?algorithm=${algorithm}`, { method: "POST" }),
  runShortCircuit: (archId: string) => request<any>(`/architectures/${archId}/short-circuit`, { method: "POST" }),
  runProtection: (archId: string) => request<any>(`/architectures/${archId}/protection-analysis`, { method: "POST" }),
  runContingency: (archId: string) => request<any>(`/architectures/${archId}/contingency-analysis`, { method: "POST" }),
  runOpenDssCrossVal: (archId: string) => request<any>(`/architectures/${archId}/opendss-cross-validation`, { method: "POST" }),
  runScenarios: (archId: string, scenarioKeys?: string[]) =>
    request<any[]>(`/architectures/${archId}/scenarios`, {
      method: "POST",
      body: JSON.stringify({ scenario_keys: scenarioKeys || null }),
    }),

  // Optimization
  optimizeProject: (projectId: string, weights?: any) =>
    request<any>(`/projects/${projectId}/optimize`, {
      method: "POST",
      body: JSON.stringify({ weights: weights || null }),
    }),
  listOptimizationRuns: (projectId: string) => request<any[]>(`/projects/${projectId}/optimization-runs`),

  // ProofCheck
  verifyArchitecture: (archId: string) => request<any>(`/architectures/${archId}/verify`, { method: "POST" }),
  getVerification: (archId: string) => request<any>(`/architectures/${archId}/verification`),

  // Repair
  generateRepairs: (archId: string) => request<any>(`/architectures/${archId}/repair`, { method: "POST" }),
  listRepairProposals: (projectId: string) => request<any[]>(`/projects/${projectId}/repair-proposals`),
  acceptRepair: (proposalId: string) => request<any>(`/repair-proposals/${proposalId}/accept`, { method: "POST" }),
  rejectRepair: (proposalId: string) => request<any>(`/repair-proposals/${proposalId}/reject`, { method: "POST" }),

  // Reports
  exportReport: (
    projectId: string,
    reportFormat: "pdf" | "json" | "csv" | "docx" | "xlsx" | "matlab" | "opendss" | "hypersim" | "simulink",
    architectureId?: string,
  ) =>
    request<any>(`/projects/${projectId}/reports`, {
      method: "POST",
      body: JSON.stringify({ report_format: reportFormat, architecture_id: architectureId || null }),
    }),
  listReports: (projectId: string) => request<any[]>(`/projects/${projectId}/reports`),
  downloadReport: async (downloadUrl: string): Promise<Blob> => {
    const apiBase = new URL(API_BASE, window.location.origin);
    const url = new URL(downloadUrl, apiBase);
    if (url.origin !== apiBase.origin) {
      throw new Error("The report download URL is not on the configured API host.");
    }
    const response = await fetchWithFirebaseAuth(url.toString(), { method: "GET" });
    if (!response.ok) throw new Error(await getResponseError(response));
    return response.blob();
  },

  // Benchmarks & Audit
  listIeeeBenchmarks: () => request<any[]>("/benchmarks/ieee"),
  runIeeeCrossVal: (caseId: string) => request<any>(`/benchmarks/ieee/${caseId}/cross-validate`, { method: "POST" }),
  getAuditLogs: (projectId: string) => request<any[]>(`/projects/${projectId}/audit-logs`),
  getAiSummary: (projectId: string) => request<any>(`/projects/${projectId}/ai-summary`, { method: "POST" }),
};

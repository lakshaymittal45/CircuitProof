import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, AlertCircle, CheckCircle2, Cpu, Layers, ShieldCheck, Sparkles, Wrench } from "lucide-react";
import { api } from "../../services/api";
import type { Project } from "../../types/circuitproof";
import { ChangeReview } from "../operations/ChangeReview";
import { StatusBadge } from "../../components/StatusBadge";

interface Props {
  project: Project | null;
  onRefreshProject: () => void;
  onCreateDemo: () => void;
}

export const DashboardPage: React.FC<Props> = ({ project, onRefreshProject, onCreateDemo }) => {
  const navigate = useNavigate();
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [aiSummary, setAiSummary] = useState<string | null>(null);
  const [loadingAi, setLoadingAi] = useState(false);
  const [pageError, setPageError] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [workspaceMode, setWorkspaceMode] = useState<"simple" | "advanced">("simple");
  const [contextOpen, setContextOpen] = useState(true);

  useEffect(() => {
    let cancelled = false;
    if (!project) {
      setAuditLogs([]);
      setAiSummary(null);
      setPageError(null);
      return () => { cancelled = true; };
    }

    api.getAuditLogs(project.id)
      .then((logs) => { if (!cancelled) setAuditLogs(logs); })
      .catch((error) => {
        if (cancelled) return;
        setAuditLogs([]);
        setPageError(error instanceof Error ? error.message : "Could not load project history.");
      });
    api.listMessages(project.id).then(items=>{if(!cancelled)setMessages(items)}).catch(() => {if(!cancelled)setMessages([])});
    return () => { cancelled = true; };
  }, [project?.id, project?.updated_at]);

  const end=React.useRef<HTMLDivElement>(null);
  useEffect(()=>{if(end.current)end.current.scrollTop=end.current.scrollHeight},[messages.length]);

  const sendMessage = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!project || !message.trim() || sending) return;
    setSending(true);
    try {
      const result = await api.sendMessage(project.id, message.trim());
      setMessages((current) => [...current, ...result]);
      setMessage("");
    } catch (error) {
      setPageError(error instanceof Error ? error.message : "Could not save the engineering message.");
    } finally { setSending(false); }
  };

  if (!project) {
    return (
      <div className="max-w-3xl mx-auto mt-12 p-8 rounded-lg border border-slate-800 bg-slate-900/60 text-center space-y-4">
        <h1 className="text-2xl font-bold tracking-tight">CircuitProof Workstation</h1>
        <p className="text-sm text-slate-400">
          Autonomous Electrical Engineering Design Synthesis, Pyomo/HiGHS Optimization, and Proof-Carrying Verification.
          Create a new project or launch the pre-configured Industrial Manufacturing Facility demonstration.
        </p>
        <div className="flex items-center justify-center gap-3 pt-2">
          <button onClick={onCreateDemo} className="px-4 py-2 rounded bg-sky-600 hover:bg-sky-500 text-white text-sm font-medium">
            Launch 2 MW Industrial Demo Plant
          </button>
          <button onClick={() => navigate("/new-project")} className="px-4 py-2 rounded border border-slate-700 hover:bg-slate-800 text-sm">
            Create Custom Project
          </button>
        </div>
      </div>
    );
  }

  const vs = project.verification_summary || { PASS: 0, FAIL: 0, UNKNOWN: 0, NOT_APPLICABLE: 0, PENDING: 0 };
  const totalChecks = (Object.values(vs) as number[]).reduce((a, b) => a + b, 0);

  const handleGenerateAiSummary = async () => {
    setLoadingAi(true);
    setPageError(null);
    try {
      const res = await api.getAiSummary(project.id);
      setAiSummary(res.summary);
    } catch (error) {
      setPageError(error instanceof Error ? error.message : "Could not generate the project summary.");
    } finally {
      setLoadingAi(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <nav className="flex flex-wrap gap-2 text-xs text-sky-700" aria-label="Engineering stages">
            {[["Define","/requirements"],["Design","/architectures"],["Simulate","/electrical-analysis"],["Optimize","/optimization"],["Challenge","/challenge"],["Verify","/proofcheck"],["Export","/reports"]].map(([label,path])=><button key={path} onClick={()=>navigate(path)} className="rounded border border-sky-200 bg-sky-50 px-2 py-1">{label}</button>)}
          </nav>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">{project.name}</h1>
          <p className="text-xs text-slate-400 mt-1 max-w-3xl">{project.description || "Industrial three-phase electrical distribution project."}</p>
        </div>
        <button onClick={onRefreshProject} className="px-3 py-1.5 text-xs rounded border border-slate-700 hover:bg-slate-800">
          Refresh State
        </button>
      </div>

      <div className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-2">
        <div className="text-[11px] text-slate-400">Workspace mode</div>
        <div className="flex items-center gap-2">
          <button onClick={() => setContextOpen((open) => !open)} className="rounded border border-slate-700 px-2.5 py-1.5 text-[11px] text-slate-300">
            {contextOpen ? "Hide context" : "Show context"}
          </button>
          <div className="flex rounded border border-slate-700 p-0.5">
            <button onClick={() => setWorkspaceMode("simple")} className={`rounded px-2.5 py-1 text-[11px] ${workspaceMode === "simple" ? "bg-sky-600 text-white" : "text-slate-400"}`}>Simple</button>
            <button onClick={() => setWorkspaceMode("advanced")} className={`rounded px-2.5 py-1 text-[11px] ${workspaceMode === "advanced" ? "bg-sky-600 text-white" : "text-slate-400"}`}>Advanced</button>
          </div>
        </div>
      </div>

      {pageError && <div role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">{pageError}</div>}

      <div className={`grid gap-3 ${contextOpen ? "xl:grid-cols-[minmax(0,1fr)_280px]" : "grid-cols-1"}`}>
        <section className="rounded border border-slate-800 bg-slate-900/60 p-4">
          <div className="mb-3 flex items-center justify-between"><h2 className="text-sm font-semibold">Engineering conversation</h2><span className="text-[11px] text-slate-500">Persistent project context</span></div>
          <div ref={end} className="max-h-[55vh] space-y-2 overflow-y-auto">
            {messages.length === 0 && <p className="text-xs text-slate-500">Describe a design change or engineering question to record it against this project.</p>}
            {messages.map((item) => item.review?<ChangeReview key={item.id} project={project} message={item} refresh={onRefreshProject}/>:<div key={item.id} className={`rounded px-3 py-2 text-xs ${item.role === "user" ? "ml-8 bg-sky-950/60 text-sky-100" : "mr-8 bg-slate-950/70 text-slate-300"}`}><span className="mr-2 text-[10px] uppercase text-slate-500">{item.role}</span>{item.content}</div>)}
          </div>
          <form onSubmit={sendMessage} className="mt-3 flex gap-2">
            <input value={message} onChange={(event) => setMessage(event.target.value)} placeholder={workspaceMode === "simple" ? "What should we improve in this design?" : "Record a parameter change or request a simulation study..."} className="min-w-0 flex-1 rounded border border-slate-700 bg-slate-950 px-3 py-2 text-xs" />
            <button disabled={sending || !message.trim()} className="rounded bg-sky-600 px-3 py-2 text-xs font-medium text-white disabled:opacity-50">{sending ? "Saving..." : "Send"}</button>
          </form>
          {workspaceMode === "simple" && (
            <div className="mt-3 flex flex-wrap gap-2">
              {["Check voltage and loading", "Increase industrial load by 20%", "Change transformer T1 to 3.15 MVA"].map((prompt) => (
                <button key={prompt} type="button" onClick={() => setMessage(prompt)} className="rounded-full border border-slate-700 px-3 py-1.5 text-[10px] text-slate-400 hover:border-sky-700 hover:text-sky-300">{prompt}</button>
              ))}
            </div>
          )}
        </section>
        {contextOpen && (
          <aside className="rounded border border-slate-800 bg-slate-900/60 p-4">
            <div className="mb-3 flex items-center justify-between"><h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Engineering context</h2><ShieldCheck className="h-4 w-4 text-emerald-400" /></div>
            <dl className="space-y-3 text-xs">
              <div><dt className="text-slate-500">Supply</dt><dd className="mt-1 font-mono">{project.nominal_voltage_kv} kV / {project.lv_voltage_kv * 1000} V</dd></div>
              <div><dt className="text-slate-500">Candidates</dt><dd className="mt-1 font-mono">{project.architecture_count}</dd></div>
              <div><dt className="text-slate-500">Verification</dt><dd className="mt-1 font-mono text-emerald-400">{project.verification_summary?.PASS || 0} PASS · {project.verification_summary?.FAIL || 0} FAIL</dd></div>
              <div><dt className="text-slate-500">Active study</dt><dd className="mt-1 font-mono uppercase">{project.status.replace(/_/g, " ")}</dd></div>
            </dl>
            {workspaceMode === "advanced" && (
              <div className="mt-4 border-t border-slate-800 pt-3">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Available evidence</div>
                <div className="mt-2 space-y-1 text-[10px] text-slate-400"><div>Canonical model: {project.active_version_id ? "v" + project.active_version_id.slice(0, 6) : "none"}</div><div>Solver status: {project.latest_simulation_status || "not run"}</div></div>
              </div>
            )}
          </aside>
        )}
      </div>

      {/* Stored Telemetry Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="p-4 rounded border border-slate-800 bg-slate-900/70">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Voltage / Frequency</span>
            <Activity className="w-4 h-4 text-sky-400" />
          </div>
          <div className="mt-2 text-lg font-mono font-bold">
            {project.nominal_voltage_kv} kV / {Math.round(project.lv_voltage_kv * 1000)} V
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">{project.frequency_hz} Hz · {project.standards_jurisdiction}</div>
        </div>

        <div className="p-4 rounded border border-slate-800 bg-slate-900/70">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Generated Architectures</span>
            <Layers className="w-4 h-4 text-sky-400" />
          </div>
          <div className="mt-2 text-lg font-mono font-bold">{project.architecture_count}</div>
          <div className="text-[11px] text-slate-400 mt-0.5">
            {project.active_architecture_id ? "Active candidate selected" : "No candidate selected yet"}
          </div>
        </div>

        <div className="p-4 rounded border border-slate-800 bg-slate-900/70">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Latest Optimization</span>
            <Cpu className="w-4 h-4 text-sky-400" />
          </div>
          <div className="mt-2 text-lg font-mono font-bold uppercase">
            {project.latest_optimization?.status || "NOT RUN"}
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5 font-mono">
            {project.latest_optimization?.objective_value != null
              ? `Obj: ${project.latest_optimization.objective_value.toLocaleString()}`
              : "Run Pyomo + HiGHS"}
          </div>
        </div>

        <div className="p-4 rounded border border-slate-800 bg-slate-900/70">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>ProofCheck Evidence</span>
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="mt-2 flex items-center gap-2 font-mono text-sm">
            <span className="text-emerald-400 font-bold">{vs.PASS} PASS</span>
            <span className="text-slate-600">/</span>
            <span className="text-red-400 font-bold">{vs.FAIL} FAIL</span>
            <span className="text-slate-600">/</span>
            <span className="text-amber-400 font-bold">{vs.UNKNOWN} UNK</span>
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">
            {totalChecks > 0 ? `${totalChecks} stored evidence records` : "Run ProofCheck to verify"}
          </div>
        </div>
      </div>

      {/* Quick Workflow Actions */}
      <div className="p-4 rounded border border-slate-800 bg-slate-900/50">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">Autonomous Design & Verification Pipeline</div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => navigate("/requirements")} className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700">
            1. Requirements Studio
          </button>
          <button onClick={() => navigate("/architectures")} className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700">
            2. Generate Architectures
          </button>
          <button onClick={() => navigate("/optimization")} className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700">
            3. Optimize (HiGHS)
          </button>
          <button onClick={() => navigate("/diagram")} className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700">
            4. Single-Line Diagram
          </button>
          <button onClick={() => navigate("/proofcheck")} className="px-3 py-1.5 rounded text-xs bg-sky-600 hover:bg-sky-500 text-white">
            5. Run ProofCheck
          </button>
          <button onClick={() => navigate("/repair")} className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700 inline-flex items-center gap-1">
            <Wrench className="w-3.5 h-3.5" /> 6. Design Repair
          </button>
          <button onClick={() => navigate("/reports")} className="px-3 py-1.5 rounded text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700">
            7. Export Evidence PDF
          </button>
        </div>
      </div>

      {/* Verification Breakdown & Audit Trail */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Verification Status Breakdown</h2>
            <button onClick={handleGenerateAiSummary} disabled={loadingAi} className="inline-flex items-center gap-1 text-xs text-sky-400 hover:text-sky-300">
              <Sparkles className="w-3.5 h-3.5" /> {loadingAi ? "Summarizing..." : "Explain Summary"}
            </button>
          </div>
          <div className="grid grid-cols-5 gap-2 text-center">
            {(["PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE", "PENDING"] as const).map((k) => (
              <div key={k} className="p-2.5 rounded border border-slate-800 bg-slate-950/60">
                <div className="text-lg font-mono font-bold">{vs[k] ?? 0}</div>
                <div className="mt-1"><StatusBadge status={k} /></div>
              </div>
            ))}
          </div>
          {vs.FAIL > 0 && (
            <div className="p-2.5 rounded border border-red-900/70 bg-red-950/40 text-xs text-red-200 flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5"><AlertCircle className="w-4 h-4 text-red-400" /> {vs.FAIL} failed verification rule(s) detected.</span>
              <button onClick={() => navigate("/repair")} className="underline font-medium">Open Design Repair</button>
            </div>
          )}
          {vs.FAIL === 0 && vs.PASS > 0 && vs.UNKNOWN === 0 && !vs.PENDING && (
            <div className="p-2.5 rounded border border-emerald-900/70 bg-emerald-950/30 text-xs text-emerald-200 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Applicable ProofCheck rules satisfied. Review challenge samples separately.
            </div>
          )}
          {aiSummary && (
            <div className="p-3 rounded border border-slate-800 bg-slate-950/70 text-xs text-slate-300 whitespace-pre-wrap">
              {aiSummary}
            </div>
          )}
        </div>

        <div className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-2">
          <h2 className="text-sm font-semibold">Recent Design Modifications & Audit Trail</h2>
          <div className="max-h-56 overflow-y-auto divide-y divide-slate-800/70">
            {auditLogs.length === 0 && <div className="text-xs text-slate-500 py-4">No audit events recorded yet.</div>}
            {auditLogs.slice(0, 12).map((l) => (
              <div key={l.id} className="py-2 flex items-center justify-between text-xs gap-2">
                <div>
                  <span className="font-mono text-sky-400">{l.action}</span>
                  <span className="text-slate-400 ml-2">{l.entity_type}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-500">{new Date(l.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

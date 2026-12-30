import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Play } from "lucide-react";
import { api } from "../../services/api";
import type { ArchitectureCandidate, Project } from "../../types/circuitproof";
import { AnalysisResultView } from "./AnalysisResultView";
import {ChangeReview} from "./ChangeReview";
import type { Message } from "../../types/study";
import { DailyStudy } from "./DailyStudy";
import { SingleLineDiagram } from "./SingleLineDiagram";

interface Props {
  project: Project | null;
  mode:
    | "diagram"
    | "electrical-analysis"
    | "short-circuit"
    | "protection"
    | "optimization"
    | "proofcheck"
    | "repair"
    | "scenarios"
    | "reports"
    | "history"
    | "settings";
  onUpdated: () => void;
}

const TITLES: Record<Props["mode"], string> = {
  diagram: "Single-line, block & 3D diagrams",
  "electrical-analysis": "Electrical Analysis",
  "short-circuit": "Short-Circuit Analysis",
  protection: "Protection Coordination",
  optimization: "Optimization Studio",
  proofcheck: "ProofCheck Verification",
  repair: "Design Repair",
  scenarios: "Scenario Simulator",
  reports: "Engineering Reports",
  history: "Project History",
  settings: "System & Equipment Settings",
};

const DESCRIPTIONS: Record<Props["mode"], string> = {
  diagram: "A topology-based electrical schematic of the selected candidate.",
  "electrical-analysis": "Review bus voltage, power balance, and equipment loading from the AC load-flow study.",
  "short-circuit": "Compare IEC 60909 fault levels with modeled circuit-breaker interrupting capacity.",
  protection: "Review relay operating times and coordination margins for modeled fault pairs.",
  optimization: "Compare candidate architectures against cost, losses, and engineering constraints.",
  proofcheck: "Inspect rule-by-rule verification results and the evidence behind each decision.",
  repair: "Review suggested design changes before applying any proposal to the active model.",
  scenarios: "Compare modeled operating conditions using voltage, loading, and verification checks.",
  reports: "Generate shareable engineering reports and download previously generated files.",
  history: "Review project changes and engineering actions in chronological order.",
  settings: "Check application health and browse engineering standards.",
};

const RUN_LABELS: Partial<Record<Props["mode"], string>> = {
  "electrical-analysis": "Run load flow",
  "short-circuit": "Run fault study",
  protection: "Check coordination",
  optimization: "Rank architectures",
  proofcheck: "Run ProofCheck",
  repair: "Generate proposals",
  scenarios: "Run scenarios",
  settings: "Check system status",
};

function saveFile(blob: Blob, fileName: string) {
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
}

export const EngineeringOperationsPage: React.FC<Props> = ({ project, mode, onUpdated }) => {
  const navigate = useNavigate();
  const [architectures, setArchitectures] = useState<ArchitectureCandidate[]>([]);
  const [notice,setNotice]=useState("");
  const [versions,setVersions]=useState<any[]>([]);
  const [restore,setRestore]=useState<Message>();
  const [result, setResult] = useState<any>(null);
  const [rows, setRows] = useState<any[]>([]);
  const [exportFormat, setExportFormat] = useState<
    "pdf" | "json" | "csv" | "docx" | "xlsx" | "matlab" | "opendss" | "hypersim" | "simulink"
  >("pdf");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setResult(null);
    setError(null);
    setRows([]);setRestore(undefined);setVersions([]);
    if (!project) {
      setArchitectures([]);
      return;
    }

    let cancelled = false;
    const loadPageData = async () => {
      try {
        const [candidates, pageRows,history] = await Promise.all([
          api.listArchitectures(project.id),
          mode === "history"
            ? api.getAuditLogs(project.id)
            : mode === "reports"
              ? api.listReports(project.id)
              : mode === "settings"
                ? api.getStandards()
                : Promise.resolve([]),
          mode==="history" ? api.getNetworkVersions(project.id) : Promise.resolve([]),
        ]);
        if (cancelled) return;
        setArchitectures(candidates);
        setRows(pageRows);setVersions(history);
      } catch (err) {
        if (cancelled) return;
        setArchitectures([]);
        setError(err instanceof Error ? err.message : "Could not load this project's engineering data.");
      }
    };

    loadPageData();
    return () => { cancelled = true; };
  }, [project?.id, project?.active_version_id,mode]);

  if (!project) return <div className="text-sm text-slate-400">Select or create a project first.</div>;

  const selected = architectures.find((a) => a.is_selected) || architectures[0];

  const downloadReportFile = async (downloadUrl: string, fileName: string) => {
    const blob = await api.downloadReport(downloadUrl);
    saveFile(blob, fileName);
  };

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      let response: any;
      if (mode === "optimization") response = await api.optimizeProject(project.id);
      if (mode === "proofcheck" && selected) response = await api.verifyArchitecture(selected.id);
      if(mode==="repair"&&!project.active_architecture_id)throw new Error("Select an architecture before generating repairs.");
      if (mode === "repair" && selected) response = await api.generateRepairs(selected.id);
      if (mode === "electrical-analysis" && selected) response = await api.runLoadFlow(selected.id);
      if (mode === "short-circuit" && selected) response = await api.runShortCircuit(selected.id);
      if (mode === "protection" && selected) response = await api.runProtection(selected.id);
      if (mode === "scenarios" && selected) response = await api.runScenarios(selected.id);
      if (mode === "settings") response = await api.getSystemStatus();
      if (response === undefined) throw new Error("This study could not start because its required inputs are unavailable.");
      setResult(response);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The study could not be completed.");
    } finally {
      setLoading(false);
    }
  };

  const exportReport = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.exportReport(project.id, exportFormat, selected?.id);
      setResult(response);
      await downloadReportFile(response.download_url, response.file_name);
      setRows(await api.listReports(project.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate the engineering report.");
    } finally {
      setLoading(false);
    }
  };

  if (mode === "diagram") {
    if (!selected) {
      return (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center shadow-sm">
          <h1 className="text-lg font-semibold">No architecture to display yet</h1>
          <p className="mt-2 text-sm text-slate-500">Generate an architecture candidate to view its electrical connections.</p>
          <button onClick={() => navigate("/architectures")} className="mt-4 rounded bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500">
            Open Architecture Generator
          </button>
        </div>
      );
    }

    return (
      <div className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold">{TITLES[mode]}</h1>
            <p className="mt-1 text-xs text-slate-500">
              {selected.name} · {selected.topology_type.replace(/_/g, " ")} · version {selected.version_number}
            </p>
          </div>
          <span className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-medium text-sky-800">
            {selected.feasibility_status.replace(/_/g, " ")}
          </span>
        </div>
        <SingleLineDiagram key={selected.id+selected.model_hash} archId={selected.id} network={selected.network} project={selected.id===project.active_architecture_id?project:undefined} refresh={onUpdated} />
      </div>
    );
  }

  const runnable = ["electrical-analysis", "short-circuit", "protection", "optimization", "proofcheck", "repair", "scenarios", "settings"].includes(mode);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight">{TITLES[mode]}</h1>
          <p className="mt-1 max-w-3xl text-sm text-slate-500">{DESCRIPTIONS[mode]}</p>
          <p className="mt-1.5 text-xs text-slate-500">
            {selected ? `Active design: ${selected.name}` : mode === "optimization" || mode === "settings" ? "Project-wide study" : "Generate an architecture candidate to run this study."}
          </p>
        </div>
        {runnable && (
          <button
            onClick={run}
            disabled={loading || (mode !== "optimization" && mode !== "settings" && !selected)}
            className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white text-xs font-medium inline-flex items-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" /> {loading ? "Working..." : RUN_LABELS[mode] || "Run study"}
          </button>
        )}
        {mode === "reports" && (
          <div className="flex items-center gap-2">
            <select
              aria-label="Export format"
              value={exportFormat}
              onChange={(event) => setExportFormat(event.target.value as typeof exportFormat)}
              className="rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs"
            >
              <option value="pdf">PDF</option>
              <option value="json">JSON evidence</option>
              <option value="csv">CSV matrix</option>
              <option value="docx">DOCX report</option>
              <option value="xlsx">XLSX workbook</option>
              <option value="matlab">MATLAB .m adapter</option>
              <option value="opendss">OpenDSS script</option>
              <option value="hypersim">HYPERSIM (licensed adapter)</option>
              <option value="simulink">Simulink (licensed adapter)</option>
            </select>
            <button onClick={exportReport} disabled={loading} className="rounded bg-sky-600 px-3 py-1.5 text-xs text-white hover:bg-sky-500 disabled:opacity-50">
              Export
            </button>
          </div>
        )}
      </div>

      {notice&&mode==="repair"&&<p role="status" className="rounded border p-3 text-xs">{notice}</p>}
      {error && <div className="p-3 rounded border border-red-800 bg-red-950/60 text-xs text-red-200">{error}</div>}

      {mode === "scenarios" && selected && <DailyStudy key={selected.id+selected.model_hash} archId={selected.id}/>}
      {mode==="history"&&project.active_version_id&&<section className="rounded-xl border p-4 text-xs">
        <h2 className="mb-2 text-sm font-semibold">Design versions · restore as a new version</h2>
        {versions.filter(v=>v.network_model_id===versions.find(t=>t.id===project.active_version_id)?.network_model_id).map(v=>
          <div key={v.id} className="flex flex-wrap items-center gap-3 border-t py-2">
           <b>v{v.version_number}</b><span>{v.change_summary}</span><code>{v.model_hash.slice(0,10)}</code>
           {v.id===project.active_version_id?<b>Current</b>:<button disabled={loading} className="ml-auto rounded border px-2 py-1" onClick={async()=>{
             setLoading(true);setError(null);
             try{setRestore((await api.sendMessage(project.id,"Review version "+v.version_number,{restore_id:v.id}))[1])}
             catch(e){setError(e instanceof Error?e.message:"Preview failed")}
             finally{setLoading(false)}
           }}>Preview restore</button>}
          </div>)}
        {restore&&<ChangeReview key={restore.id} project={project} message={restore} refresh={onUpdated}/>}
      </section>}
      {mode === "history" && (
        <div className="rounded border border-slate-800 divide-y divide-slate-800">
          {rows.length === 0 && <div className="p-4 text-xs text-slate-500">No audit events.</div>}
          {rows.map((row) => (
            <div key={row.id} className="p-3 text-xs flex justify-between">
              <span><span className="font-mono text-sky-400">{row.action}</span> · {row.entity_type}</span>
              <span className="text-slate-500">{new Date(row.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      )}

      {mode === "reports" && (
        <div className="rounded border border-slate-800 divide-y divide-slate-800">
          {rows.length === 0 && <div className="p-4 text-xs text-slate-500">No reports generated.</div>}
          {rows.map((row) => (
            <div key={row.id} className="p-3 text-xs flex justify-between">
              <span>{row.format.toUpperCase()} report · {row.file_name}</span>
              <button
                type="button"
                className="text-sky-400 disabled:opacity-50"
                disabled={loading}
                onClick={async () => {
                  setLoading(true);
                  setError(null);
                  try {
                    await downloadReportFile(row.download_url, row.file_name);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Could not download the engineering report.");
                  } finally {
                    setLoading(false);
                  }
                }}
              >
                Download
              </button>
            </div>
          ))}
        </div>
      )}

      {mode === "settings" && rows.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {rows.map((row) => (
            <div key={row.code || row.name} className="p-3 rounded border border-slate-800 bg-slate-900/60 text-xs">
              <div className="font-mono text-sky-400">{row.code || row.category}</div>
              <div className="mt-1 text-slate-300">{row.name || row.description}</div>
            </div>
          ))}
        </div>
      )}

      {result && mode !== "history" && mode !== "reports" && (
        <AnalysisResultView
          busy={loading}
          onDecision={async(id,accept)=>{
            setLoading(true);setError(null);setNotice("");
            try{
              if(accept){
                const answer=await api.acceptRepair(id);
                setNotice("Saved v"+answer.version_number+" · ProofCheck "+Object.entries(answer.proofcheck.counts).map(([name,count])=>name+" "+count).join(" · "));
                setResult(null);onUpdated();
              }else{
                await api.rejectRepair(id);
                setResult({...result,proposals:result.proposals.map((p:any)=>p.id===id?{...p,status:"rejected"}:p)});
              }
            }catch(e){setError(e instanceof Error?e.message:"Decision could not be recorded.")}
            finally{setLoading(false)}
          }}
          mode={
            mode === "electrical-analysis" ||
            mode === "short-circuit" ||
            mode === "protection" ||
            mode === "optimization" ||
            mode === "proofcheck" ||
            mode === "repair" ||
            mode === "scenarios" ||
            mode === "settings"
              ? mode
              : "settings"
          }
          result={result}
        />
      )}
    </div>
  );
};

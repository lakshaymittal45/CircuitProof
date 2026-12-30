import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle, Layers, Play } from "lucide-react";
import { api } from "../../services/api";
import type { ArchitectureCandidate, Project } from "../../types/circuitproof";
import { StatusBadge } from "../../components/StatusBadge";
import { AnalysisResultView } from "../operations/AnalysisResultView";

export const ArchitecturesPage: React.FC<{ project: Project | null; onUpdated: () => void }> = ({ project, onUpdated }) => {
  const navigate = useNavigate();
  const [choices,setChoices]=useState<string[]>([]);
  const [candidates, setCandidates] = useState<ArchitectureCandidate[]>([]);
  const [loading, setLoading] = useState(false);
  const [simResults, setSimResults] = useState<Record<string, any>>({});
  const [simulatedArchitectureId, setSimulatedArchitectureId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setCandidates([]);
    setSimResults({});
    setSimulatedArchitectureId(null);
    setError(null);
    if (!project) return () => { cancelled = true; };

    api.listArchitectures(project.id)
      .then((items) => { if (!cancelled) setCandidates(items); })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Could not load architecture candidates.");
      });

    return () => { cancelled = true; };
  }, [project?.id]);

  if (!project) return <div className="text-sm text-slate-400">Select a project first.</div>;

  const handleGenerate = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.generateArchitectures(project.id,choices.length?choices:undefined);
      setCandidates(res);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate architecture candidates.");
    } finally {
      setLoading(false);
    }
  };

  const handleSelect = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      await api.selectArchitecture(id);
      setCandidates(await api.listArchitectures(project.id));
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not select this architecture.");
    } finally {
      setLoading(false);
    }
  };

  const handleSimulate = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.runSimulationBundle(id);
      setSimResults((prev) => ({ ...prev, [id]: res }));
      setSimulatedArchitectureId(id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The simulation bundle could not be completed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Architecture candidates</h1>
          <p className="mt-1 max-w-3xl text-sm text-slate-500">Generate alternatives, compare their equipment and cost, then run a study bundle before selecting a design.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={handleGenerate} disabled={loading} className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium inline-flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5" /> {loading ? "Working..." : "Generate candidates"}
          </button>
          {candidates.length > 0 && (
            <button onClick={() => navigate("/optimization")} className="px-3 py-1.5 rounded border border-slate-700 hover:bg-slate-800 text-xs">
              Optimize candidates →
            </button>
          )}
        </div>
      </div>

      {error && <div className="p-3 rounded border border-red-800 bg-red-950/60 text-xs text-red-200">{error}</div>}

      <fieldset className="rounded-xl border border-slate-300 p-4 text-xs">
        <legend className="font-semibold">Designs to generate · {choices.length || "Automatic"}</legend>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
          {["radial","single_bus","dual_transformer","triple_parallel","main_tie_main","split_bus","double_bus","generator_backed","grid_plus_pv","wind_farm","battery_supported","hybrid_microgrid"].map(k=>
            <label key={k} className="flex items-center gap-2 capitalize">
              <input type="checkbox" checked={choices.includes(k)} onChange={e=>setChoices(e.target.checked?[...choices,k]:choices.filter(x=>x!==k))}/>
              {k.replace(/_/g," ")}</label>)}
        </div>
        <p className="mt-3 text-slate-500">Split bus uses a normally open tie. Hybrid microgrid combines grid, PV, wind and storage. Edit ratings in Requirements before generating.</p>
      </fieldset>
      {candidates.length === 0 && !error && (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center">
          <h2 className="text-base font-semibold">No candidates yet</h2>
          <p className="mt-1 text-sm text-slate-500">Generate architectures from the current requirements to compare possible electrical topologies.</p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {candidates.map((c) => {
          const sim = simResults[c.id];
          const lf = sim?.load_flow;
          return (
            <div key={c.id} className={`p-4 rounded-lg border flex flex-col justify-between space-y-3 shadow-sm ${c.is_selected ? "border-sky-300 bg-sky-50" : "border-slate-200 bg-white"}`}>
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-bold">{c.name}</div>
                    <div className="text-[11px] text-slate-500">{c.topology_type.replace(/_/g, " ")} · version {c.version_number}</div>
                  </div>
                  <StatusBadge status={c.feasibility_status === "feasible" || c.feasibility_status === "topologically_valid" ? "PASS" : c.feasibility_status === "infeasible" ? "FAIL" : "PENDING"} />
                </div>

                <div className="grid grid-cols-2 gap-2 rounded-md border border-slate-200 bg-slate-50 p-2.5 text-xs">
                  <div>Estimated cost: <span className="font-semibold text-slate-900">${c.estimated_capex_usd.toLocaleString()}</span></div>
                  <div>Transformers: {c.network.transformers.length}</div>
                  <div>Buses: {c.network.buses.length}</div>
                  <div>Feeders: {c.network.cables.length + c.network.lines.length}</div>
                  <div>Generators: {c.network.generators.length + c.network.static_generators.length}</div>
                  <div>Storage units: {c.network.battery_storages.length}</div>
                </div>

                <div className="space-y-1 text-xs text-slate-600">
                  {c.network.transformers.slice(0,1).map(t=><p key={t.id}>{c.network.transformers.length} × {t.sn_mva} MVA · {t.vector_group} · Z {t.vk_percent}%</p>)}
                  {c.network.static_generators.map(g=><p key={g.id}>{g.name} {g.panel_count && `· ${g.panel_count} × ${g.panel_watts} W`}</p>)}
                  {c.network.battery_storages.map(b=><p key={b.id}>{b.name} · {b.soc_percent}% charged</p>)}
                  {c.limitations?.filter(l=>l.includes("sizing target")).map(l=><p className="text-amber-700" key={l}>{l}</p>)}
                </div>
                {c.rejection_reason && (
                  <div className="text-[11px] text-red-300 bg-red-950/40 border border-red-900/60 p-2 rounded">
                    {c.rejection_reason}
                  </div>
                )}

                {lf && (
                  <div className="rounded border border-slate-200 bg-slate-50 p-2 text-[11px] text-slate-700">
                    <div>Load flow: <span className="font-semibold">{lf.converged ? "Converged" : "Did not converge"}</span></div>
                    {lf.power_balance && (
                      <>
                        <div className="mt-1">Losses: {(lf.power_balance.total_losses_mw * 1000).toFixed(2)} kW · Power factor: {lf.power_balance.facility_power_factor ?? "not available"}</div>
                        <div>Voltage issues: {lf.voltage_violations.length} · Transformer overloads: {lf.overloaded_transformers.length}</div>
                      </>
                    )}
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2 pt-2 border-t border-slate-800/80">
                <button
                  onClick={() => handleSimulate(c.id)}
                  disabled={loading}
                  className="px-2.5 py-1.5 rounded border border-slate-300 text-slate-700 hover:bg-slate-50 disabled:opacity-50 text-xs inline-flex items-center gap-1"
                >
                  <Play className="w-3 h-3" /> {simulatedArchitectureId === c.id ? "View studies" : "Run studies"}
                </button>
                <button
                  onClick={() => handleSelect(c.id)}
                  disabled={loading}
                  className={`flex-1 px-2.5 py-1 rounded text-xs font-medium inline-flex items-center justify-center gap-1 ${
                    c.is_selected ? "bg-emerald-700 text-white" : "bg-sky-700 hover:bg-sky-600 text-white"
                  }`}
                >
                  <CheckCircle className="w-3 h-3" /> {c.is_selected ? "Active Design" : "Select Candidate"}
                </button>
              </div>
            </div>
          );
        })}
      </div>
      {simulatedArchitectureId && simResults[simulatedArchitectureId] && (
        <SimulationBundleResults
          architecture={candidates.find((candidate) => candidate.id === simulatedArchitectureId)}
          result={simResults[simulatedArchitectureId]}
          onClose={() => setSimulatedArchitectureId(null)}
        />
      )}
    </div>
  );
};

const SimulationBundleResults: React.FC<{ architecture?: ArchitectureCandidate; result: any; onClose: () => void }> = ({
  architecture,
  result,
  onClose,
}) => {
  const [study, setStudy] = useState<"load-flow" | "short-circuit" | "protection" | "contingency">("load-flow");
  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Simulation results</h2>
          <p className="mt-1 text-xs text-slate-500">
            {architecture?.name || "Selected architecture"} · Independent study results are shown separately below.
          </p>
        </div>
        <button onClick={onClose} className="rounded border border-slate-300 px-2.5 py-1.5 text-xs text-slate-600 hover:bg-slate-50">Close results</button>
      </div>
      <div role="tablist" aria-label="Simulation study results" className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {([
          ["load-flow", "Load flow"],
          ["short-circuit", "Short-circuit"],
          ["protection", "Protection"],
          ["contingency", "N-1 contingency"],
        ] as const).map(([key, label]) => (
          <button key={key} role="tab" aria-selected={study === key} onClick={() => setStudy(key)} className={`rounded-md px-3 py-1.5 text-xs font-medium ${study === key ? "bg-sky-100 text-sky-800" : "text-slate-600 hover:bg-slate-100"}`}>
            {label}
          </button>
        ))}
      </div>
      {study === "load-flow" && <AnalysisResultView mode="electrical-analysis" result={result} />}
      {study === "short-circuit" && <AnalysisResultView mode="short-circuit" result={result.short_circuit} />}
      {study === "protection" && <AnalysisResultView mode="protection" result={result.protection} />}
      {study === "contingency" && <AnalysisResultView mode="contingency" result={result.contingency} />}
    </section>
  );
};

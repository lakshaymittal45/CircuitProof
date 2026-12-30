import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Check, Sparkles } from "lucide-react";
import { api } from "../../services/api";
import type { EngineeringSpecification, Project } from "../../types/circuitproof";

const resourceDefaults = {
  transformer_kva: "", transformer_group: "Dyn11", transformer_impedance_percent: "6",
  solar_pv_kw: "", panel_watts: "550", wind_kw: "", storage_kind: "lithium_ion",
  bess_power_kw: "", bess_energy_kwh: "", initial_soc: "80", head_m: "100",
};
const numberFields = [
  ["transformer_impedance_percent", "Impedance (%)", 2, 19.99],
  ["solar_pv_kw", "PV array (kWp)", 0.1, 100000],
  ["panel_watts", "Panel (W)", 100, 1000],
  ["wind_kw", "Wind turbine (kW)", 0.1, 100000],
  ["bess_power_kw", "Storage power (kW)", 0.1, 100000],
  ["bess_energy_kwh", "Storage energy (kWh)", 0.1, 1000000],
  ["initial_soc", "Initial charge (%)", 0, 100],
  ["head_m", "Hydraulic head (m)", 1, 2000],
] as const;

export const RequirementsPage: React.FC<{ project: Project | null; onSaved: () => void }> = ({ project, onSaved }) => {
  const navigate = useNavigate();
  const [nlPrompt, setNlPrompt] = useState(
    "Design an industrial three-phase distribution system for a manufacturing facility with 2 MW maximum demand, 11 kV supply, 415 V distribution, two transformers, backup generation, 40% critical loads, N-1 redundancy and $800000 budget."
  );
  const [demandVal, setDemandVal] = useState(2.0);
  const [demandUnit, setDemandUnit] = useState("MW");
  const [mvKv, setMvKv] = useState(11.0);
  const [lvVal, setLvVal] = useState(415);
  const [lvUnit, setLvUnit] = useState("V");
  const [pf, setPf] = useState(0.85);
  const [critPct, setCritPct] = useState(40);
  const [resources, setResources] = useState(resourceDefaults);
  const [txCount, setTxCount] = useState(2);
  const [scMva, setScMva] = useState(250);
  const [backupGen, setBackupGen] = useState(true);
  const [nMinus1, setNMinus1] = useState(true);
  const [budgetUsd, setBudgetUsd] = useState(800000);
  const [vMin, setVMin] = useState(0.95);
  const [vMax, setVMax] = useState(1.05);
  const [maxTxLoad, setMaxTxLoad] = useState(80);
  const [minPf, setMinPf] = useState(0.92);

  const [compiled, setCompiled] = useState<EngineeringSpecification | null>(null);
  const [interpretMeta, setInterpretMeta] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    if (!project) return () => { cancelled = true; };
    setResources(resourceDefaults);
    api.getRequirements(project.id).then((res) => {
      if (cancelled) return;
      if (res?.specification) {
        const s: EngineeringSpecification = res.specification;
        setCompiled(s);
        setTxCount(s.transformers.transformer_count ?? 1);
        setScMva(s.sources.utility_sc_mva ?? 250);
        setResources({
          transformer_kva: String(s.transformers.selected_kva ?? ""),
          transformer_impedance_percent: String(s.transformers.impedance_percent ?? 6),
          transformer_group: s.transformers.vector_group ?? "Dyn11",
          solar_pv_kw: String(s.sources.solar_pv_kw || ""), wind_kw: String(s.sources.wind_kw || ""),
          panel_watts: String(s.sources.panel_watts ?? 550),
          bess_power_kw: String(s.sources.bess_power_kw || ""), bess_energy_kwh: String(s.sources.bess_energy_kwh || ""),
          storage_kind: s.sources.storage_kind ?? "lithium_ion", initial_soc: String(s.sources.initial_soc ?? 80),
          head_m: String(s.sources.head_m ?? 100),
        });
        setDemandVal(s.max_demand_kw / 1000.0);
        setDemandUnit("MW");
        if (s.mv_voltage_kv) setMvKv(s.mv_voltage_kv);
        setLvVal(Math.round(s.lv_voltage_kv * 1000));
        setLvUnit("V");
        setPf(s.load_power_factor);
        setCritPct(s.critical_load_percent);
        setBackupGen(s.sources.backup_generator_required);
        setNMinus1(s.reliability.n_minus_1_required);
        if (s.economics.max_budget_usd) setBudgetUsd(s.economics.max_budget_usd);
        setVMin(s.constraints.v_min_pu);
        setVMax(s.constraints.v_max_pu);
        setMaxTxLoad(s.constraints.max_transformer_loading_percent);
        setMinPf(s.constraints.min_power_factor);
      }
    }).catch((err) => {
      if (!cancelled) setError(err instanceof Error ? err.message : "Could not load saved requirements.");
    });
    return () => { cancelled = true; };
  }, [project?.id]);

  if (!project) return <div className="text-sm text-slate-400">Select or create a project first.</div>;

  const handleInterpretNL = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.interpretRequirements(project.id, nlPrompt, true);
      setInterpretMeta(res);
      setCompiled(res.compiled_spec);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not interpret the requirements.");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveStructured = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.saveRequirements(project.id, {
        raw_input: {
          project_name: project.name,
          description: project.description,
          frequency_hz: project.frequency_hz,
          max_demand: { value: demandVal, unit: demandUnit },
          mv_voltage: { value: mvKv, unit: "kV" },
          lv_voltage: { value: lvVal, unit: lvUnit },
          load_power_factor: pf,
          critical_load_percent: critPct,
          ...Object.fromEntries(Object.entries(resources).filter(([,v])=>v!=="").map(([key,v])=>
            [key, ["storage_kind","transformer_group"].includes(key) ? v : Number(v)])),
          transformer_count: txCount,
          utility_sc_mva: scMva,
          backup_generator_required: backupGen,
          n_minus_1_required: nMinus1,
          max_budget_usd: budgetUsd,
          v_min_pu: vMin,
          v_max_pu: vMax,
          max_transformer_loading_percent: maxTxLoad,
          min_power_factor: minPf,
          apply_explicit_assumptions: true,
        },
      });
      setCompiled(res.specification);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the requirements.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-bold">Requirements Studio</h1>
          <p className="text-xs text-slate-400">Compile natural-language or structured engineering intent into unit-normalized constraints.</p>
        </div>
        {compiled && (
          <button onClick={() => navigate("/architectures")} className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium inline-flex items-center gap-1">
            <Check className="w-3.5 h-3.5" /> Proceed to Architecture Generator
          </button>
        )}
      </div>

      {error && <div className="p-3 rounded border border-red-800 bg-red-950/60 text-xs text-red-200">{error}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Natural Language Input */}
        <div className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-sky-400" /> Natural-Language Requirements Compiler
            </h2>
            {interpretMeta && <span className="text-[11px] font-mono text-slate-400">mode: {interpretMeta.mode_used}</span>}
          </div>
          <textarea
            value={nlPrompt}
            onChange={(e) => setNlPrompt(e.target.value)}
            rows={4}
            className="w-full p-2.5 rounded border border-slate-700 bg-slate-950 text-xs leading-relaxed"
          />
          <button onClick={handleInterpretNL} disabled={loading} className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium">
            {loading ? "Compiling..." : "Interpret & Compile Specification"}
          </button>
          {interpretMeta?.warnings?.length > 0 && (
            <div className="text-[11px] text-amber-300 bg-amber-950/40 border border-amber-800/60 p-2 rounded">
              {interpretMeta.warnings.join(" ")}
            </div>
          )}
        </div>

        {/* Structured Engineering Input */}
        <form onSubmit={handleSaveStructured} className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-3">
          <h2 className="text-sm font-semibold">Structured Engineering Parameters</h2>
          <div className="grid grid-cols-3 gap-2.5 text-xs">
            <div>
              <label className="text-slate-400 block mb-1">Max Demand</label>
              <div className="flex gap-1">
                <input type="number" step="0.1" value={demandVal} onChange={(e) => setDemandVal(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
                <select value={demandUnit} onChange={(e) => setDemandUnit(e.target.value)} className="px-1.5 rounded border border-slate-700 bg-slate-950">
                  <option>MW</option><option>kW</option>
                </select>
              </div>
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Utility MV (kV)</label>
              <input type="number" step="0.1" value={mvKv} onChange={(e) => setMvKv(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
            </div>
            <div>
              <label className="text-slate-400 block mb-1">LV Bus</label>
              <div className="flex gap-1">
                <input type="number" step="0.1" value={lvVal} onChange={(e) => setLvVal(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
                <select value={lvUnit} onChange={(e) => setLvUnit(e.target.value)} className="px-1.5 rounded border border-slate-700 bg-slate-950">
                  <option>V</option><option>kV</option>
                </select>
              </div>
            </div>

            <div>
              <label className="text-slate-400 block mb-1">Load PF</label>
              <input type="number" step="0.01" min="0.5" max="1" value={pf} onChange={(e) => setPf(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Critical Load (%)</label>
              <input type="number" value={critPct} onChange={(e) => setCritPct(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Utility SC (MVA)</label>
              <input type="number" value={scMva} onChange={(e) => setScMva(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
            </div>

            <div>
              <label className="text-slate-400 block mb-1">Vmin / Vmax (pu)</label>
              <div className="flex gap-1">
                <input type="number" step="0.01" value={vMin} onChange={(e) => setVMin(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
                <input type="number" step="0.01" value={vMax} onChange={(e) => setVMax(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
              </div>
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Max TX Load (%)</label>
              <input type="number" value={maxTxLoad} onChange={(e) => setMaxTxLoad(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Budget (USD)</label>
              <input type="number" step="5000" value={budgetUsd} onChange={(e) => setBudgetUsd(Number(e.target.value))} className="w-full px-2 py-1 rounded border border-slate-700 bg-slate-950 font-mono" />
            </div>
          </div>

          <div className="flex items-center gap-5 text-xs pt-1">
            <label className="inline-flex items-center gap-1.5">
              <input type="checkbox" checked={backupGen} onChange={(e) => setBackupGen(e.target.checked)} /> Backup Diesel Generator
            </label>
            <label className="inline-flex items-center gap-1.5">
              <input type="checkbox" checked={nMinus1} onChange={(e) => setNMinus1(e.target.checked)} /> N-1 Redundancy Required
            </label>
            <label className="inline-flex items-center gap-1.5">
              Min PF:
              <input type="number" step="0.01" value={minPf} onChange={(e) => setMinPf(Number(e.target.value))} className="w-16 px-1.5 py-0.5 rounded border border-slate-700 bg-slate-950 font-mono" />
            </label>
          </div>

          <fieldset className="space-y-2 border-t border-slate-300 pt-3 text-xs">
            <legend className="font-semibold">Transformer, renewables and storage</legend>
            <p className="text-slate-500">Blank ratings use automatic sizing. Choose the corresponding design in Architecture candidates. Hybrid microgrid includes solar, wind and storage.</p>
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
              <label>Preferred transformer count
                <select value={txCount} onChange={e=>setTxCount(Number(e.target.value))} className="mt-1 block w-full rounded border bg-slate-950 p-2">
                  <option value="1">One</option><option value="2">Two</option>
                </select>
              </label>
              {(["transformer_kva","transformer_group","storage_kind"] as const).map((key,i)=>
                <label key={key}>{["Unit rating (kVA)","Vector group","Storage type"][i]}
                  <select className="mt-1 block w-full rounded border bg-slate-950 p-2" value={resources[key]} onChange={e=>setResources({...resources,[key]:e.target.value})}>
                    {[["","500","1000","1250","1600","2000","2500","3150"],["Dyn11","Dyn1","Yyn0"],["lithium_ion","flow_battery","pumped_hydro","flywheel"]][i].map(v=>
                      <option key={v} value={v}>{v.replace(/_/g," ")||"Automatic"}</option>)}
                  </select>
                </label>)}
              {numberFields.map(([key,label,min,max])=>key==="head_m"&&resources.storage_kind!=="pumped_hydro"?null:
                <label key={key}>{label}<input type="number" className="mt-1 block w-full rounded border bg-slate-950 p-2" min={min} max={max} step={key==="panel_watts"?1:0.01} placeholder="Auto" value={resources[key]} onChange={e=>setResources({...resources,[key]:e.target.value})}/></label>)}
            </div>
          </fieldset>
          <button type="submit" disabled={loading} className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-600 text-xs font-medium">
            Validate & Save Structured Requirements
          </button>
        </form>
      </div>

      {/* Compiled Spec, Missing Parameters & Explicit Assumptions */}
      {compiled && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Normalized Specification</h3>
            <div className="text-xs font-mono space-y-1 text-slate-200">
              <div>Demand: {compiled.max_demand_kw} kW (Connected: {compiled.total_connected_power_kw} kW)</div>
              <div>Voltages: {compiled.mv_voltage_kv} kV → {compiled.lv_voltage_kv * 1000} V ({compiled.frequency_hz} Hz)</div>
              <div>Critical Share: {compiled.critical_load_percent}% | N-1: {String(compiled.reliability.n_minus_1_required)}</div>
              <div>Constraints: V∈[{compiled.constraints.v_min_pu}, {compiled.constraints.v_max_pu}] pu, PF≥{compiled.constraints.min_power_factor}</div>
            </div>
          </div>

          <div className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-400 flex items-center gap-1">
              <AlertTriangle className="w-3.5 h-3.5" /> Missing / Clarifications ({compiled.missing_parameters.length})
            </h3>
            {compiled.missing_parameters.length === 0 ? (
              <div className="text-xs text-emerald-400">All key specification fields populated.</div>
            ) : (
              <ul className="text-xs space-y-1 text-slate-300 list-disc pl-4">
                {compiled.clarification_questions.map((q, i) => <li key={i}>{q}</li>)}
              </ul>
            )}
          </div>

          <div className="p-4 rounded border border-slate-800 bg-slate-900/60 space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Explicitly Labeled Assumptions</h3>
            <ul className="text-[11px] space-y-1 text-slate-300 list-disc pl-4 max-h-36 overflow-y-auto">
              {compiled.explicit_assumptions.map((a, i) => <li key={i}>{a}</li>)}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
};

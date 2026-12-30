import React from "react";
import type { VerificationStatus } from "../../types/circuitproof";
import { StatusBadge } from "../../components/StatusBadge";
import { EngineeringChart } from "../../components/EngineeringChart";

type AnalysisMode = "electrical-analysis" | "short-circuit" | "protection" | "contingency" | "optimization" | "proofcheck" | "repair" | "scenarios" | "settings";

interface Props {
  onDecision?:(id:string,accept:boolean)=>void;
  busy?:boolean;
  mode: AnalysisMode;
  result: any;
}

interface Column {
  key: string;
  label: string;
  render?: (value: any, row: any) => React.ReactNode;
}

const number = (value: number | null | undefined, digits = 2) =>
  value == null || !Number.isFinite(Number(value)) ? "—" : Number(value).toLocaleString(undefined, { maximumFractionDigits: digits });

const humanize = (value: string) => value.replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());

const Metric: React.FC<{ label: string; value: React.ReactNode; note?: string }> = ({ label, value, note }) => (
  <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
    <div className="text-xs font-medium text-slate-500">{label}</div>
    <div className="mt-1 text-xl font-semibold text-slate-900">{value}</div>
    {note && <div className="mt-1 text-[11px] text-slate-500">{note}</div>}
  </div>
);

const ChartPanel: React.FC<{ title: string; description?: string; children: React.ReactNode }> = ({
  title,
  description,
  children,
}) => (
  <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
    <div className="mb-2">
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      {description && <p className="mt-1 text-[11px] text-slate-500">{description}</p>}
    </div>
    {children}
  </section>
);

const DataTable: React.FC<{ title: string; rows?: any[]; columns: Column[]; emptyText?: string }> = ({
  title,
  rows = [],
  columns,
  emptyText = "No records for this analysis.",
}) => (
  <section className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
    <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-800">{title}</div>
    {rows.length === 0 ? (
      <div className="px-4 py-5 text-xs text-slate-500">{emptyText}</div>
    ) : (
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
            <tr>{columns.map((column) => <th key={column.key} className="px-4 py-2.5 font-semibold">{column.label}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row, index) => (
              <tr key={row.id || row.bus_id || row.branch_id || row.transformer_id || row.rule_code || row.primary_relay_id || index}>
                {columns.map((column) => (
                  <td key={column.key} className="max-w-[360px] px-4 py-3 align-top text-slate-700">
                    {column.render ? column.render(row[column.key], row) : (row[column.key] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )}
  </section>
);

const Status: React.FC<{ value?: string }> = ({ value }) => (
  <StatusBadge status={(value || "UNKNOWN") as VerificationStatus} />
);

const BulletList: React.FC<{ title: string; items?: string[] }> = ({ title, items = [] }) =>
  items.length ? (
    <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-600">
        {items.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}
      </ul>
    </section>
  ) : null;

function comparison(title:string,unit:string,rows:any[],fields:[string,string,number?][]){
  if(!rows?.length)return null;
  const series=fields.map(([name,key,scale=1],index)=>({
    name,color:["#0369a1","#d97706","#047857"][index],
    values:rows.map(r=>Number.isFinite(r[key])?r[key]*scale:null),
  }));
  if(!series.some(s=>s.values.some(v=>v!=null)))return null;
  return <ChartPanel title={title}><EngineeringChart kind="grouped-bar"
    labels={rows.map(r=>r.transformer_id||r.branch_id||r.breaker_id||r.primary_relay_id||r.bus_id||r.scenario_name||r.name)}
    series={series} yAxisLabel={unit}/></ChartPanel>;
}

const ElectricalResult: React.FC<{ result: any }> = ({ result }) => {
  const loadFlow = result.load_flow || {};
  const balance = loadFlow.power_balance || {};
  const voltages = loadFlow.bus_voltages || [];
  const minVoltage = voltages.length ? Math.min(...voltages.map((bus: any) => bus.vm_pu)) : null;
  const maxVoltage = voltages.length ? Math.max(...voltages.map((bus: any) => bus.vm_pu)) : null;
  const transformers = result.transformer_analysis?.transformers || loadFlow.transformer_loadings || [];
  const branches = result.cable_analysis?.branches || loadFlow.branch_loadings || [];
  const loadingRows = [...transformers, ...branches];

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Metric label="Power flow" value={<Status value={loadFlow.converged ? "PASS" : "FAIL"} />} note={loadFlow.engine_name || "AC load-flow solver"} />
        <Metric label="Facility power factor" value={balance.facility_power_factor == null ? "—" : number(balance.facility_power_factor, 3)} />
        <Metric label="Active losses" value={`${number((balance.total_losses_mw || 0) * 1000)} kW`} />
        <Metric label="Bus voltage range" value={minVoltage == null ? "—" : `${number(minVoltage, 4)}–${number(maxVoltage, 4)} pu`} />
      </div>
      {loadFlow.error_message && <div className="rounded border border-red-200 bg-red-50 p-3 text-xs text-red-800">{loadFlow.error_message}</div>}
      {voltages.length > 0 && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <ChartPanel title="Voltage profile" description="Per-unit voltage at each modeled bus; the orange and red traces show each bus’s configured limits.">
            <EngineeringChart
              kind="line"
              labels={voltages.map((bus: any) => bus.name || bus.bus_id)}
              series={[{ name: "Bus voltage", color: "#0284c7", values: voltages.map((bus: any) => bus.vm_pu) },
                {name:"Minimum",color:"#dc2626",values:voltages.map((b:any)=>b.v_min_pu)},
                {name:"Maximum",color:"#ea580c",values:voltages.map((b:any)=>b.v_max_pu)}]}
              yAxisLabel="Voltage (pu)"
              yMin={0.9}
              yMax={1.1}
            />
          </ChartPanel>
          {loadingRows.length > 0 && (
            <ChartPanel title="Equipment loading" description="Compare the actual percentage against each configured loading limit.">
              <EngineeringChart
                kind="grouped-bar"
                labels={loadingRows.map((item: any) => item.name || item.transformer_id || item.branch_id)}
                series={[{ name: "Loading", color: "#0ea5e9", values: loadingRows.map((item: any) => item.loading_percent) },
                  {name:"Limit",color:"#dc2626",values:loadingRows.map((r:any)=>r.max_allowed_loading_percent)}]}
                yAxisLabel="Loading (%)"

              />
            </ChartPanel>
          )}
        </div>
      )}
      <div className="grid gap-4 xl:grid-cols-2">
        {comparison("Transformer utilization","kVA",transformers,[["Operating","s_actual_mva",1000],["Rated","sn_mva",1000]])}
        {comparison("Feeder current and thermal rating","A",branches,[["Current","i_ka",1000],["Ampacity","max_i_ka",1000]])}
        {comparison("Transformer winding current","A",transformers,[["HV winding","i_hv_a"],["LV winding","i_lv_a"]])}
        {comparison("Active losses by component","kW",loadingRows,[["Loss","pl_mw",1000]])}
        {comparison("Feeder voltage difference","% of nominal",branches,[["Magnitude","voltage_drop_percent"]])}
        {comparison("Bus phase angles","Degrees",voltages,[["Angle","va_degree"]])}
        {comparison("Transformer reactive exchange","kvar",transformers,[["HV side","q_hv_mvar",1000],["LV side","q_lv_mvar",1000]])}
      </div>
      <DataTable
        title="Bus voltage profile"
        rows={voltages}
        columns={[
          { key: "name", label: "Bus" },
          { key: "vn_kv", label: "Nominal", render: (value) => value < 1 ? `${number(value * 1000, 0)} V` : `${number(value)} kV` },
          { key: "vm_pu", label: "Voltage", render: (value) => `${number(value, 4)} pu` },
          { key: "va_degree", label: "Angle", render: (value) => `${number(value, 2)}°` },
          { key: "within_limits", label: "Limit check", render: (value) => <Status value={value ? "PASS" : "FAIL"} /> },
        ]}
      />
      <DataTable
        title="Transformer loading"
        rows={transformers}
        columns={[
          { key: "name", label: "Transformer" },
          { key: "sn_mva", label: "Rating", render: (value) => `${number(value)} MVA` },
          { key: "s_actual_mva", label: "Actual", render: (value) => `${number(value)} MVA` },
          { key: "loading_percent", label: "Loading", render: (value) => `${number(value)}%` },
          { key: "overloaded", label: "Status", render: (value) => <Status value={value ? "FAIL" : "PASS"} /> },
        ]}
      />
      <DataTable
        title="Cable and line loading"
        rows={branches}
        columns={[
          { key: "name", label: "Feeder" },
          { key: "i_ka", label: "Current", render: (value) => `${number(value, 3)} kA` },
          { key: "max_i_ka", label: "Rating", render: (value) => `${number(value, 3)} kA` },
          { key: "loading_percent", label: "Loading", render: (value) => `${number(value)}%` },
          { key: "voltage_drop_percent", label: "Voltage drop", render: (value) => `${number(value)}%` },
          { key: "overloaded", label: "Status", render: (value) => <Status value={value ? "FAIL" : "PASS"} /> },
        ]}
      />
      <BulletList title="Assumptions" items={loadFlow.assumptions} />
      <BulletList title="Study limitations" items={loadFlow.limitations} />
    </div>
  );
};

const ShortCircuitResult: React.FC<{ result: any }> = ({ result }) => {
  const faults = result.bus_faults || [];
  const maxFault = faults.reduce((max: number, fault: any) => Math.max(max, fault.ikss_max_ka || 0), 0);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-3">
        <Metric label="Study status" value={<Status value={result.status === "completed" ? "PASS" : result.status === "failed" ? "FAIL" : "UNKNOWN"} />} />
        <Metric label="Maximum initial fault current" value={`${number(maxFault, 3)} kA`} note="Three-phase maximum (Ik″)" />
        <Metric label="Breakers checked" value={result.breaker_checks?.length || 0} />
      </div>
      {faults.length > 0 && (
        <ChartPanel title="Three-phase fault current by bus" description="Maximum initial symmetrical short-circuit current (Ik″) from the IEC 60909 study.">
          <EngineeringChart
            kind="bar"
            labels={faults.map((fault: any) => fault.name || fault.bus_id)}
            series={[{ name: "Ik″ max", color: "#f97316", values: faults.map((fault: any) => fault.ikss_max_ka || 0) }]}
            yAxisLabel="Fault current (kA)"
          />
        </ChartPanel>
      )}
      <div className="grid gap-4 xl:grid-cols-2">
        {comparison("Breaker duty and capacity","kA",result.breaker_checks,[["Duty","bus_ikss_max_ka"],["Capacity","breaking_capacity_ka"]])}
        {comparison("Fault current envelope","kA",faults,[["Minimum","ikss_min_ka"],["Maximum","ikss_max_ka"],["Peak","ip_max_ka"]])}
      </div>
      <DataTable title="Bus fault levels" rows={faults} columns={[
        { key: "name", label: "Bus" },
        { key: "vn_kv", label: "Voltage", render: (value) => `${number(value)} kV` },
        { key: "ikss_max_ka", label: "Ik″ max", render: (value) => `${number(value, 3)} kA` },
        { key: "ip_max_ka", label: "Peak current", render: (value) => `${number(value, 3)} kA` },
        { key: "ikss_min_ka", label: "Ik″ min", render: (value) => value == null ? "Not calculated" : `${number(value, 3)} kA` },
      ]} />
      <DataTable title="Circuit-breaker duty" rows={result.breaker_checks} columns={[
        { key: "name", label: "Circuit breaker" },
        { key: "bus_id", label: "Bus" },
        { key: "breaking_capacity_ka", label: "Rating", render: (value) => `${number(value)} kA` },
        { key: "bus_ikss_max_ka", label: "Fault current", render: (value) => `${number(value, 3)} kA` },
        { key: "status", label: "Duty", render: (value) => <Status value={value} /> },
      ]} />
      <BulletList title="Missing inputs" items={result.missing_inputs} />
      <BulletList title="Study limitations" items={result.limitations} />
    </div>
  );
};

const ProtectionResult: React.FC<{ result: any }> = ({ result }) => (
  <div className="space-y-4">
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-3">
      <Metric label="Coordination status" value={<Status value={result.overall_status} />} />
      <Metric label="Minimum required margin" value={`${number(result.cti_required_s, 3)} s`} />
      <Metric label="Relay pairs evaluated" value={result.relay_pairs?.length || 0} />
    </div>
    {result.relay_pairs?.length > 0 && (
      <ChartPanel title="Relay operating-time coordination" description="Primary relays should clear a fault before backup relays; the time gap is the coordination margin.">
        <EngineeringChart
          kind="grouped-bar"
          labels={result.relay_pairs.map((pair: any) => `${pair.primary_relay_id} → ${pair.backup_relay_id}`)}
          series={[
            { name: "Primary trip", color: "#0284c7", values: result.relay_pairs.map((pair: any) => pair.primary_trip_s) },
            { name: "Backup trip", color: "#f59e0b", values: result.relay_pairs.map((pair: any) => pair.backup_trip_s) },
          ]}
          yAxisLabel="Trip time (s)"
        />
      </ChartPanel>
    )}
    {comparison("Coordination interval","s",result.relay_pairs,[["Actual","cti_actual_s"],["Required","cti_required_s"]])}
    <div className="grid gap-4 xl:grid-cols-2">
      {result.relay_pairs?.filter((p:any)=>p.trip_curve?.length).map((p:any)=>
        <ChartPanel key={p.primary_relay_id} title={p.primary_relay_id+" / "+p.backup_relay_id}
          description={"Inverse-time response against fault current (kA) at "+p.fault_bus_id+". Blank points are below pickup. Instantaneous trips excluded."}>
          <EngineeringChart kind="line" labels={p.trip_curve.map((v:any)=>String(v.ka))}
            series={[{name:"Primary",color:"#0369a1",values:p.trip_curve.map((v:any)=>v.primary)},
                     {name:"Backup",color:"#ea580c",values:p.trip_curve.map((v:any)=>v.backup)}]} yAxisLabel="Time (s)"/>
        </ChartPanel>)}
    </div>
    <DataTable title="Relay selectivity checks" rows={result.relay_pairs} columns={[
      { key: "primary_relay_id", label: "Primary relay" },
      { key: "backup_relay_id", label: "Backup relay" },
      { key: "fault_bus_id", label: "Fault bus" },
      { key: "primary_trip_s", label: "Primary trip", render: (value) => value == null ? "No trip" : `${number(value, 3)} s` },
      { key: "backup_trip_s", label: "Backup trip", render: (value) => value == null ? "No trip" : `${number(value, 3)} s` },
      { key: "cti_actual_s", label: "CTI margin", render: (value) => value == null ? "—" : `${number(value, 3)} s` },
      { key: "status", label: "Result", render: (value) => <Status value={value} /> },
    ]} />
  </div>
);

const ContingencyResult: React.FC<{ result: any }> = ({ result }) => (
  <div className="space-y-4">
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-3">
      <Metric label="N-1 result" value={<Status value={result.n_minus_1_passed ? "PASS" : "FAIL"} />} note="All modeled single-element outages" />
      <Metric label="Outages passed" value={result.passed_events || 0} />
      <Metric label="Outages failed" value={result.failed_events || 0} />
    </div>
    {comparison("Outage impact","Count",result.events?.map((r:any)=>({...r, lost:r.disconnected_loads?.length, overload:r.overloaded_elements?.length,voltage:r.voltage_violations?.length})),[["Lost loads","lost"],["Overloads","overload"],["Voltage issues","voltage"]])}
    <DataTable title="Single-element outage results" rows={result.events} columns={[
      { key: "scenario_name", label: "Outage scenario" },
      { key: "outage_element_type", label: "Equipment type", render: (value) => humanize(value || "") },
      { key: "outage_element_id", label: "Out of service" },
      { key: "mitigation_applied", label: "Mitigation" },
      { key: "survived_critical_loads", label: "Critical loads", render: (value) => <Status value={value ? "PASS" : "FAIL"} /> },
      { key: "status", label: "Result", render: (value) => <Status value={value} /> },
      { key: "explanation", label: "Assessment" },
    ]} />
    <BulletList title="Study limitations" items={result.limitations} />
  </div>
);

const ProofCheckResult: React.FC<{ result: any }> = ({ result }) => {
  const counts = result.counts || {};
  const checkStatuses = ["PASS", "FAIL", "UNKNOWN", "NOT_APPLICABLE", "PENDING"];
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {checkStatuses.map((status) => (
          <Metric key={status} label={humanize(status)} value={counts[status] || 0} />
        ))}
      </div>
      <div className={`rounded border p-3 text-xs ${result.overall_verified ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-amber-200 bg-amber-50 text-amber-900"}`}>
        {result.overall_verified ? "All applicable checks passed." : "Review failed, unknown or pending checks before relying on this design."}
      </div>
      <ChartPanel title="Verification outcome" description="Count of engineering rules by check result.">
        <EngineeringChart
          kind="bar"
          labels={checkStatuses.map(humanize)}
          series={[{ name: "Rules", color: "#0284c7", values: checkStatuses.map((status) => counts[status] || 0) }]}
          yAxisLabel="Rule count"
        />
      </ChartPanel>
      <DataTable title="Verification evidence" rows={result.records} columns={[
        { key: "rule_code", label: "Rule" },
        { key: "title", label: "Engineering check" },
        { key: "calculated_value", label: "Calculated value" },
        { key: "acceptance_threshold", label: "Acceptance" },
        { key: "status", label: "Status", render: (value) => <Status value={value} /> },
        { key: "explanation", label: "Evidence summary" },
      ]} />
      {result.certificate_disclaimer && <p className="text-[11px] text-slate-500">{result.certificate_disclaimer}</p>}
    </div>
  );
};

const OptimizationResult: React.FC<{ result: any }> = ({ result }) => (
  <div className="space-y-4">
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-3">
      <Metric label="Optimization status" value={<Status value={result.status === "optimal" ? "PASS" : result.status === "infeasible" ? "FAIL" : "UNKNOWN"} />} />
      <Metric label="Selected candidate" value={result.best_architecture_id ? result.best_architecture_id.slice(0, 8) : "None"} />
      <Metric label="Objective value" value={result.objective_value == null ? "—" : number(result.objective_value)} />
    </div>
    {result.explanation && <p className="rounded border border-slate-200 bg-white p-3 text-xs text-slate-600">{result.explanation}</p>}
    {result.status === "infeasible" && (
      <div className="rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
        No candidate satisfies every optimization constraint. The rejected-candidate table below lists the blocking constraints; this is a design result, not a software error.
      </div>
    )}
    {result.ranked_candidates?.length > 0 && (
      <ChartPanel title="Candidate trade-offs" description="Compare feasible architecture cost and operating losses; the preferred design is highlighted in the table.">
        <EngineeringChart
          kind="bar"
          labels={result.ranked_candidates.map((candidate: any) => candidate.name)}
          series={[{ name: "Losses", color: "#0284c7", values: result.ranked_candidates.map((candidate: any) => candidate.losses_kw) }]}
          yAxisLabel="Operating losses (kW)"
        />
      </ChartPanel>
    )}
    <DataTable title="Feasible candidates" rows={result.ranked_candidates} columns={[
      { key: "rank", label: "Rank" },
      { key: "name", label: "Architecture" },
      { key: "topology_type", label: "Topology", render: (value) => humanize(value || "") },
      { key: "capex_usd", label: "Estimated CAPEX", render: (value) => `$${number(value, 0)}` },
      { key: "losses_kw", label: "Losses", render: (value) => `${number(value)} kW` },
      { key: "max_transformer_loading_pct", label: "Max transformer", render: (value) => `${number(value)}%` },
    ]} />
    <DataTable title="Rejected candidates" rows={result.rejected_candidates} columns={[
      { key: "name", label: "Architecture" },
      { key: "topology_type", label: "Topology", render: (value) => humanize(value || "") },
      { key: "constraint_violations", label: "Reason", render: (value) => Array.isArray(value) ? value.join("; ") : "—" },
    ]} />
  </div>
);

const RepairResult: React.FC<Pick<Props,"result"|"busy"|"onDecision">> = ({ result,busy,onDecision }) => (
  <div className="space-y-3">
    {result.notes && <p className="rounded border border-slate-200 bg-white p-3 text-xs text-slate-600">{result.notes}</p>}
    {result.proposals?.length ? result.proposals.map((proposal: any) => (
      <article key={proposal.id || proposal.proposal_code} className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">{proposal.description}</h3>
            <p className="mt-1 text-xs text-slate-600">{proposal.engineering_reason}</p>
          </div>
          <Status value={proposal.all_checks_passed ? "PASS" : proposal.resolved_violation ? "UNKNOWN" : "FAIL"} />
        </div>
        <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-500">
          <span>Rule: {proposal.violated_rule_code}</span>
          <span>Component: {proposal.target_component_id}</span>
          <span>Cost change: ${number(proposal.cost_delta_usd, 0)}</span>
        </div>
        {proposal.status==="proposed"&&onDecision&&<div className="mt-3 flex flex-wrap gap-2 text-xs">
           <button className="rounded bg-sky-700 px-3 py-2 text-white disabled:opacity-50" disabled={busy} onClick={()=>onDecision(proposal.id,true)}>Accept & reverify</button>
           <button className="rounded border px-3 py-2 text-slate-700" disabled={busy} onClick={()=>onDecision(proposal.id,false)}>Reject</button>
         </div>}
        {proposal.status==="rejected"&&<p className="text-xs text-slate-600">Rejected</p>}
        {proposal.repaired_proofcheck&&<details className="mt-3 text-xs text-slate-700"><summary>Proposed verification evidence</summary><ProofCheckResult result={proposal.repaired_proofcheck}/></details>}
      </article>
    )) : <p className="rounded border border-slate-200 bg-white p-4 text-xs text-slate-500">No repair proposals were generated.</p>}
  </div>
);

const ScenarioResult: React.FC<{ result: any[] }> = ({ result }) => (
  <div className="space-y-4">
    {result.length > 0 && (
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ChartPanel title="Scenario minimum voltage" description="Lowest bus voltage when a solved profile is available. The shaded band is a 0.95–1.05 pu reference.">
          <EngineeringChart
            kind="bar"
            labels={result.map((scenario) => scenario.scenario_name)}
            series={[{ name: "Minimum voltage", color: "#0284c7", values: result.map((scenario) => scenario.min_voltage_pu) }]}
            yAxisLabel="Minimum voltage (pu)"
            yMin={0.9}
            yMax={1.1}
            targetBand={{ min: 0.95, max: 1.05 }}
          />
        </ChartPanel>
        <ChartPanel title="Scenario transformer loading" description="Maximum transformer loading per operating scenario; above 100% exceeds nameplate rating.">
          <EngineeringChart
            kind="bar"
            labels={result.map((scenario) => scenario.scenario_name)}
            series={[{ name: "Max transformer", color: "#0d9488", values: result.map((scenario) => scenario.max_transformer_loading_pct) }]}
            yAxisLabel="Loading (%)"
            targetBand={{ min: 100, max: 140, color: "#dc2626" }}
          />
        </ChartPanel>
      </div>
    )}
    <div className="grid gap-4 xl:grid-cols-2">
      {comparison("Scenario cable loading","%",result,[["Peak loading","max_cable_loading_pct"]])}
      {comparison("Scenario network losses","kW",result,[["Losses","total_losses_kw"]])}
    </div>
    <DataTable title="Operating scenarios" rows={result} columns={[
      { key: "scenario_name", label: "Scenario" },
      { key: "description", label: "Study condition" },
      { key: "converged", label: "Power flow", render: (value) => <Status value={value ? "PASS" : "FAIL"} /> },
      { key: "min_voltage_pu", label: "Minimum voltage", render: (value) => value == null ? "—" : `${number(value, 4)} pu` },
      { key: "max_transformer_loading_pct", label: "Max transformer", render: (value) => value == null ? "—" : `${number(value)}%` },
      { key: "total_losses_kw", label: "Losses", render: (value) => value == null ? "—" : `${number(value)} kW` },
      { key: "overall_passed", label: "Overall", render: (value) => <Status value={value ? "PASS" : "FAIL"} /> },
    ]} />
  </div>
);

const SummaryResult: React.FC<{ result: any }> = ({ result }) => {
  const entries = Object.entries(result || {}).filter(([, value]) =>
    value == null || ["string", "number", "boolean"].includes(typeof value),
  );
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold text-slate-800">System information</h3>
      <dl className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
        {entries.map(([key, value]) => (
          <div key={key} className="border-b border-slate-100 pb-2">
            <dt className="text-[11px] text-slate-500">{humanize(key)}</dt>
            <dd className="mt-1 text-xs font-medium text-slate-800">{value == null ? "Not available" : String(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
};

export const AnalysisResultView: React.FC<Props> = ({ mode, result, onDecision,busy }) => {
  if (!result) return null;
  if (mode === "electrical-analysis") return <ElectricalResult result={result} />;
  if (mode === "short-circuit") return <ShortCircuitResult result={result} />;
  if (mode === "protection") return <ProtectionResult result={result} />;
  if (mode === "contingency") return <ContingencyResult result={result} />;
  if (mode === "proofcheck") return <ProofCheckResult result={result} />;
  if (mode === "optimization") return <OptimizationResult result={result} />;
  if (mode === "repair") return <RepairResult result={result} onDecision={onDecision} busy={busy}/>;
  if (mode === "scenarios") return <ScenarioResult result={Array.isArray(result) ? result : []} />;
  return <SummaryResult result={result} />;
};

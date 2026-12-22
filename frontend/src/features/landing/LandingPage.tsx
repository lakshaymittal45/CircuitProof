import React from "react";
import { Activity, ArrowRight, CircuitBoard, Layers3, ShieldCheck, Sparkles } from "lucide-react";

interface Props {
  onStart: () => void;
}

export const LandingPage: React.FC<Props> = ({ onStart }) => {
  return (
    <main className="min-h-screen overflow-hidden bg-slate-950 text-slate-100">
      <nav className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl border border-sky-400/30 bg-sky-400/10"><CircuitBoard className="h-5 w-5 text-sky-400" /></div>
          <div><div className="text-sm font-bold tracking-[0.18em]">CIRCUITPROOF</div><div className="text-[10px] text-slate-500">Engineering design compiler</div></div>
        </div>
        <button onClick={onStart} className="rounded-full border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-200 hover:border-sky-500 hover:text-sky-300">Open workspace</button>
      </nav>

      <section className="mx-auto grid max-w-7xl items-center gap-12 px-6 pb-16 pt-12 lg:grid-cols-[1.05fr_0.95fr] lg:pt-20">
        <div className="space-y-7">
          <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/20 bg-sky-400/10 px-3 py-1.5 text-xs font-semibold text-sky-300"><Sparkles className="h-3.5 w-3.5" />From engineering intent to verified design</div>
          <h1 className="max-w-3xl text-5xl font-semibold leading-[1.04] tracking-tight sm:text-6xl">Design electrical systems with <span className="text-sky-400">proof</span>.</h1>
          <p className="max-w-2xl text-lg leading-8 text-slate-400">CircuitProof converts requirements into modeled, simulated, optimized, and traceably verified industrial distribution designs.</p>
          <div className="flex flex-wrap gap-3">
            <button onClick={onStart} className="flex items-center gap-2 rounded-full bg-sky-500 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-sky-950/40 hover:bg-sky-400">Start a project <ArrowRight className="h-4 w-4" /></button>
            <button onClick={onStart} className="rounded-full border border-slate-700 px-5 py-3 text-sm font-semibold text-slate-300 hover:bg-slate-900">Explore the demo</button>
          </div>
        </div>

        <div className="relative">
          <div className="absolute inset-8 rounded-full bg-sky-500/10 blur-3xl" />
          <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/80 p-4 shadow-2xl">
            <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-3">
              <div><div className="text-xs font-semibold">Industrial distribution study</div><div className="mt-1 text-[10px] text-slate-500">Verified evidence workspace</div></div>
              <div className="flex gap-1.5"><span className="h-2 w-2 rounded-full bg-red-400" /><span className="h-2 w-2 rounded-full bg-amber-400" /><span className="h-2 w-2 rounded-full bg-emerald-400" /></div>
            </div>
            <div className="grid grid-cols-[130px_1fr] gap-3">
              <div className="space-y-2 rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                {["Requirements", "Design space", "Load flow", "ProofCheck"].map((item, index) => <div key={item} className={`rounded px-2 py-2 text-[10px] ${index === 3 ? "bg-sky-500/15 text-sky-300" : "text-slate-500"}`}>{item}</div>)}
              </div>
              <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
                <div className="flex items-center justify-between"><span className="text-xs font-semibold">11 kV / 415 V plant</span><span className="rounded-full bg-emerald-400/10 px-2 py-1 text-[10px] text-emerald-300">12 PASS</span></div>
                <div className="h-28 rounded-lg border border-sky-900/40 bg-gradient-to-r from-sky-950/30 via-slate-950 to-emerald-950/20 p-3">
                  <div className="flex h-full items-center justify-around">
                    {[Activity, Layers3, ShieldCheck].map((Icon, index) => <div key={index} className="grid h-12 w-12 place-items-center rounded-full border border-slate-700 bg-slate-900"><Icon className="h-5 w-5 text-sky-400" /></div>)}
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  {[["Demand", "2 MW"], ["Losses", "12 kW"], ["Voltage", "0.99 pu"]].map(([label, value]) => <div key={label} className="rounded border border-slate-800 p-2"><div className="text-[9px] text-slate-500">{label}</div><div className="mt-1 text-xs font-semibold">{value}</div></div>)}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="border-t border-slate-900 px-6 py-12">
        <div className="mx-auto grid max-w-7xl gap-4 md:grid-cols-3">
          {[["Real engineering solvers", "pandapower, Pyomo/HiGHS, Z3, and optional OpenDSS cross-validation."], ["Traceable verification", "ProofCheck records numerical evidence and invalidates stale results."], ["One engineering conversation", "Keep requirements, revisions, analysis, decisions, and reports together."]].map(([title, copy]) => <div key={title} className="rounded-xl border border-slate-800 bg-slate-900/50 p-5"><h2 className="text-sm font-semibold">{title}</h2><p className="mt-2 text-xs leading-6 text-slate-400">{copy}</p></div>)}
        </div>
      </section>
    </main>
  );
};

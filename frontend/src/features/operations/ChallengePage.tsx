import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../../services/api";
import type { Project } from "../../types/circuitproof";
import type { Bounds, Study, StudyHeader } from "../../types/study";
import { Measurement, PreviewForm, outline, primary } from "./ChangeReview";

function download(study: Study) {
  const link = document.createElement("a");
  link.download = "challenge-" + study.id + ".json";
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(study, null, 2)], { type: "application/json" }),
  );
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function Replay({
  project,
  study,
  index,
}: {
  project: Project;
  study: Study;
  index: number;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <div className="my-3 flex flex-wrap items-center gap-2">
      <button
        className={outline}
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setText("");
          try {
            const result = await api.replay(project.id, study.id, index);
            setText(
              result.matches
                ? "Replay matches recorded outputs"
                : "Replay differs · " + result.case.outcome,
            );
          } catch (e) {
            setText(e instanceof Error ? e.message : "Replay failed");
          } finally {
            setBusy(false);
          }
        }}
      >
        {busy ? "Solving…" : "Replay sample"}
      </button>
      <span role="status">{text}</span>
    </div>
  );
}

export function ChallengePage({
  project,
  refresh,
}: {
  project: Project | null;
  refresh: () => void;
}) {
  const [bounds, setBounds] = useState<Bounds>({
    minimum_load_pct: 80,
    maximum_load_pct: 120,
    voltage_delta_pu: 0.03,
    samples: 3,
  });
  const [runs, setRuns] = useState<StudyHeader[]>([]);
  const [study, setStudy] = useState<Study>();
  const [params] = useSearchParams();
  const requested = params.get("study");
  const [run, setRun] = useState(requested ?? "");
  const [delayed, setDelayed] = useState(false);
  useEffect(() => {
    if (requested) {
      setRun(requested);
      setStudy(undefined);
      setIndex(0);
    }
  }, [requested]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [index, setIndex] = useState(0);
  const id = project?.id;
  useEffect(() => {
    if (!id) return;
    let active = true;
    api
      .challenges(id)
      .then((list) => {
        if (active) {
          setRuns(list);
          setRun((r) => r || list[0]?.id || "");
        }
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [id, project?.active_version_id, project?.updated_at]);
  useEffect(() => {
    if (!id || !run) return;
    let active = true,
      timer: number;
    setDelayed(false);
    let progress = -1,
      lastChange = Date.now();
    const poll = async () => {
      try {
        const result = await api.challenge(id, run);
        if (!active) return;
        setStudy(result);
        if (result.cases.length !== progress) {
          progress = result.cases.length;
          lastChange = Date.now();
        }
        setDelayed(
          result.status === "running" && Date.now() - lastChange > 60000,
        );
        setRuns((list) => [result, ...list.filter((r) => r.id !== result.id)]);
        if (result.status === "running") timer = window.setTimeout(poll, 1000);
      } catch (e) {
        if (active) {
          setDelayed(true);
          setError(e instanceof Error ? e.message : "Failed to load samples.");
        }
      }
    };
    poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id, run, project?.active_version_id, project?.updated_at]);
  if (!project) return <p>Select a project first.</p>;
  const current =
    study?.current && project.active_version_id === study.version_id;
  const selected = study?.cases[index];
  const limits = [
    ["minimum_load_pct", "Low demand (%)", 10, 100, 1],
    ["maximum_load_pct", "High demand (%)", 100, 200, 1],
    ["voltage_delta_pu", "Grid offset ± pu", 0, 0.1, 0.005],
  ] as const;
  const field =
    "mt-1 block w-full rounded border border-slate-300 bg-white p-2 text-slate-800";
  const levels =
    study &&
    Array.from(
      new Set(study.config.points.map((p: any) => p.load_pct as number)),
    ).sort((a, b) => a - b);
  const offsets =
    study &&
    Array.from(
      new Set(
        study.config.points.map((p: any) => p.voltage_delta_pu as number),
      ),
    ).sort((a, b) => a - b);
  return (
    <div className="space-y-4 text-xs">
      <header className="rounded-xl bg-[#102d44] p-5 text-white">
        <div className="mb-1 font-semibold uppercase tracking-widest text-sky-200">
          Engineering Adversary · {project.name}
        </div>
        <h1 className="text-xl font-bold">Demand and voltage challenge</h1>
        <p className="mt-2 max-w-3xl leading-5">
          Run balanced AC load flow across the selected range. Each sample
          scales active and reactive demand together and offsets all grid
          setpoints. Only the listed points are evaluated.
        </p>
      </header>
      {project.active_architecture_id ? (
        <form
          className="grid items-end gap-3 rounded-xl border border-slate-300 p-4 sm:grid-cols-2 xl:grid-cols-5"
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError("");
            try {
              const next = await api.startChallenge(project.id, bounds);
              setStudy(undefined);
              setRun(next.id);
              setIndex(0);
            } catch (e) {
              setError(e instanceof Error ? e.message : "Challenge failed");
            } finally {
              setBusy(false);
            }
          }}
        >
          {limits.map(([key, label, min, max, step]) => (
            <label key={key}>
              {label}
              <input
                type="number"
                required
                min={min}
                max={max}
                step={step}
                className={field}
                value={bounds[key]}
                onChange={(e) =>
                  setBounds({ ...bounds, [key]: Number(e.target.value) })
                }
              />
            </label>
          ))}
          <label>
            Demand levels
            <select
              className={field}
              value={bounds.samples}
              onChange={(e) =>
                setBounds({ ...bounds, samples: Number(e.target.value) })
              }
            >
              <option value={3}>3 · bounds and nominal</option>
              <option value={5}>5 · include midpoints</option>
            </select>
          </label>
          <button
            className={primary}
            disabled={busy || (!delayed && study?.status === "running")}
          >
            {busy ? "Starting…" : "Challenge active design"}
          </button>
        </form>
      ) : (
        <Link className="block underline" to="/architectures">
          Select an architecture to begin
        </Link>
      )}
      {error && (
        <p role="alert" className="text-red-600">
          {error}
        </p>
      )}
      {delayed && (
        <p role="status">
          No recent progress. You can start another challenge.
        </p>
      )}
      {runs.length > 0 && (
        <label className="block">
          Recorded studies
          <select
            className={field}
            value={run}
            onChange={(e) => {
              setRun(e.target.value);
              setIndex(0);
              setStudy(undefined);
              setError("");
            }}
          >
            {runs.map((r) => (
              <option value={r.id} key={r.id}>
                {r.current ? "Active" : "Historical"} · v{r.version} ·{" "}
                {new Date(r.created_at).toLocaleString()} · {r.id.slice(0, 8)}
              </option>
            ))}
          </select>
        </label>
      )}
      {study && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <b>
              {current ? "Active design" : "Historical design"} · v
              {study.version} · {study.status} · {study.cases.length}/
              {study.config.points.length} samples
            </b>
            <span className="rounded bg-red-50 px-2 py-1 text-red-800">
              {study.counts.VIOLATION ?? 0} with violations
            </span>
            <span>{study.counts.INCONCLUSIVE ?? 0} inconclusive</span>
            <button
              className={outline}
              onClick={() => setBounds(study.config.bounds)}
            >
              Reuse bounds
            </button>
            <button className={outline} onClick={() => download(study)}>
              Evidence JSON
            </button>
          </div>
          {study.error && <p role="alert">{study.error}</p>}
          <div className="grid gap-4 xl:grid-cols-2">
            <section className="min-w-0 rounded-xl border border-slate-300 bg-white p-4 text-slate-800">
              <h2 className="mb-2 text-sm font-bold">Load × grid offset</h2>
              <div className="overflow-x-auto">
                <table className="w-full border-separate border-spacing-1 text-center">
                  <thead>
                    <tr>
                      <th>Load</th>
                      {offsets?.map((v) => (
                        <th key={v}>
                          {v > 0 ? "+" : ""}
                          {v} pu
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {levels?.map((load) => (
                      <tr key={load}>
                        <th>{load}%</th>
                        {offsets?.map((offset) => {
                          const i = study.cases.findIndex(
                            (c) =>
                              c.load_pct === load &&
                              c.voltage_delta_pu === offset,
                          );
                          const sample = study.cases[i];
                          return (
                            <td key={offset}>
                              {sample ? (
                                <button
                                  aria-pressed={index === i}
                                  className={
                                    "w-full rounded p-3 " +
                                    (sample.outcome === "VIOLATION"
                                      ? "bg-red-100 text-red-900"
                                      : sample.outcome === "INCONCLUSIVE"
                                        ? "bg-amber-100 text-amber-900"
                                        : "bg-teal-50 text-teal-900") +
                                    (index === i ? " ring-2 ring-sky-700" : "")
                                  }
                                  onClick={() => setIndex(i)}
                                >
                                  <b>
                                    {sample.violations.length
                                      ? sample.violations.length + " failed"
                                      : sample.unknowns.length
                                        ? "Unknown"
                                        : "No violation"}
                                  </b>
                                  <span className="block">
                                    {sample.min_pu?.toFixed(5) ?? "—"} pu
                                  </span>
                                </button>
                              ) : (
                                "…"
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-2 text-slate-500">
                Cells show the lowest bus voltage. Select a cell to inspect its
                evidence or preview a change.
              </p>
              <details className="mt-4 space-y-2 break-words">
                <summary className="cursor-pointer">
                  Inputs, assumptions and limits
                </summary>
                <p>pandapower {study.config.engine_version} · Newton–Raphson</p>
                <p className="break-all">Model {study.config.model_hash}</p>
                <p className="break-all">
                  Requirements {study.config.spec_hash}
                </p>
                {[...study.config.limitations, ...study.config.assumptions].map(
                  (v, i) => (
                    <p key={i}>{v}</p>
                  ),
                )}
              </details>
            </section>
            {selected && (
              <section className="min-w-0">
                <Measurement
                  sample={selected}
                  title={"Sample " + (index + 1)}
                />
                <Replay
                  key={run + index}
                  project={project}
                  study={study}
                  index={index}
                />
                {current && (
                  <>
                    <p className="mb-2">
                      Compare a change at this operating point. Use an exact
                      equipment ID.
                    </p>
                    <PreviewForm
                      key={run + index}
                      project={project}
                      refresh={refresh}
                      sample={selected}
                      runId={run}
                      index={index}
                    />
                  </>
                )}
              </section>
            )}
          </div>
        </>
      )}
    </div>
  );
}

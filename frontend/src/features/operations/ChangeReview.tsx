import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../services/api";
import type { Message, Sample } from "../../types/study";
import type { Project } from "../../types/circuitproof";
import type { Device } from "./networkDrawing";

export const primary =
  "rounded-md bg-sky-700 px-3 py-2 font-semibold text-white hover:bg-sky-800 disabled:opacity-50";
export const outline =
  "rounded-md border border-slate-300 bg-white px-3 py-2 font-medium text-slate-700 disabled:opacity-50";
const fmt = (v?: number) =>
  v == null
    ? "—"
    : Number(v.toFixed(4)).toLocaleString("en-US", {
        maximumFractionDigits: 4,
      });

export function Measurement({
  sample: s,
  title,
}: {
  sample: Sample;
  title: string;
}) {
  return (
    <div className="min-w-0 space-y-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
      <div className="flex flex-wrap justify-between gap-1">
        <b>{title}</b>
        <span
          className={
            s.outcome === "VIOLATION"
              ? "text-red-700"
              : s.outcome === "INCONCLUSIVE"
                ? "text-amber-700"
                : "text-teal-700"
          }
        >
          {s.outcome.replace(/_/g, " ")}
        </span>
      </div>
      <p>
        {s.load_pct}% demand · Grid offset {s.voltage_delta_pu} pu ·{" "}
        {s.solver_status}
      </p>
      <dl className="grid grid-cols-2 gap-2">
        {[
          ["Bus range", fmt(s.min_pu) + " – " + fmt(s.max_pu) + " pu"],
          ["Load", fmt(s.demand_kw) + " kW"],
          ["Peak transformer", fmt(s.tx_pct) + "%"],
          ["Peak feeder", fmt(s.feeder_pct) + "%"],
          ["Active losses", fmt(s.losses_kw) + " kW"],
        ].map(([name, value]) => (
          <div key={name}>
            <dt className="text-slate-500">{name}</dt>
            <dd className="font-semibold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      {s.violations.map((v) => (
        <div
          key={v.component + v.rule}
          className="rounded border-l-2 border-red-500 bg-red-50 p-2 text-red-900"
        >
          <b>
            {v.rule} · {v.component}
          </b>
          <p>
            {Number(v.value.toFixed(7))} {v.unit} measured · required {v.relation} {v.limit}{" "}
            {v.unit}
          </p>
          <p>{v.investigate}</p>
        </div>
      ))}
      {s.unknowns.map((u) => (
        <p className="text-amber-800" key={u}>
          {u}
        </p>
      ))}
      <details>
        <summary className="cursor-pointer">
          Bus readings · pandapower {s.measurements.engine_version}
        </summary>
        {s.measurements.bus_voltages.map((b) => (
          <p key={b.bus_id}>
            {b.bus_id} · {b.vm_pu.toFixed(6)} pu
          </p>
        ))}
        {s.measurements.limitations.map((l) => (
          <p key={l}>{l}</p>
        ))}
      </details>
    </div>
  );
}

type Props = { project: Project; refresh: () => void };
export function ChangeReview({
  message,
  project,
  refresh,
}: Props & { message: Message }) {
  const [decision, setDecision] = useState<Message>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const r = (decision ?? message).review;
  if (!r) return <p>{message.content}</p>;
  const current =
    r.base_version_id === project.active_version_id &&
    (!project.spec_hash || project.spec_hash === r.spec_hash);
  async function decide(action: "approve" | "reject") {
    setBusy(true);
    setError("");
    try {
      setDecision(await api.decide(project.id, message.id, action));
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not record decision.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <article className="my-2 space-y-3 rounded-xl border border-slate-300 bg-white p-3 text-xs text-slate-800">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <b>{r.instruction}</b>
        <span className="rounded bg-sky-50 px-2 py-1 uppercase text-sky-800">
          {r.state} · v{r.version}
        </span>
      </header>
      {r.reference && (
        <p className="break-all">Challenge sample {r.reference}</p>
      )}
      {!current && (
        <p className="text-amber-700">Historical design or requirements</p>
      )}
      <div className={"grid gap-2 " + (r.after ? "lg:grid-cols-2" : "")}>
        <Measurement sample={r.before} title="Source" />
        {r.after && <Measurement sample={r.after} title="Proposed" />}
      </div>
      {r.after && (
        <>
          <div>
            Estimated equipment cost change{" "}
            <b>
              {r.cost_delta?.toLocaleString("en-US", {
                style: "currency",
                currency: "USD",
              })}
            </b>{" "}
            · Sample prices. Check protection settings separately.
          </div>
          <details>
            <summary className="cursor-pointer font-semibold">
              Changed parameters and affected checks
            </summary>
            <div className="max-h-48 overflow-auto">
              {r.delta?.map((d) => (
                <p key={d.id + d.field}>
                  {d.id} · {d.field} · {String(d.before ?? "—")} →{" "}
                  {String(d.after ?? "—")}
                </p>
              ))}
            </div>
            <p>Recheck {r.invalidated?.join(", ")}</p>
          </details>
        </>
      )}
      {r.state === "proposed" && (
        <>
          <p>
            Approval creates a new design version and runs nominal ProofCheck.
            {r.reference
              ? "The same challenge will run automatically on the new version."
              : "Run a challenge to evaluate other operating points."}
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              className={primary}
              disabled={busy || !current}
              onClick={() => decide("approve")}
            >
              {busy ? "Recording…" : "Approve & reverify"}
            </button>
            <button
              className={outline}
              disabled={busy}
              onClick={() => decide("reject")}
            >
              Reject
            </button>
          </div>
        </>
      )}
      {r.proofcheck && (
        <p>
          <b>
            Saved v{r.new_version} ·{" "}
            {r.overall_verified
              ? "Nominal ProofCheck satisfied"
              : "Review required"}
          </b>{" "}
          ·{" "}
          {Object.entries(r.proofcheck)
            .map(([k, v]) => k + " " + v)
            .join(" · ")}{" "}
          <Link
            className="underline"
            to={r.repeat_id ? "/challenge?study=" + r.repeat_id : "/challenge"}
          >
            {r.repeat_id ? "View repeated challenge" : "Challenge design"}
          </Link>
        </p>
      )}
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
    </article>
  );
}

export function PreviewForm({
  project,
  refresh,
  initial = "",
  sample,
  runId,
  index,
  device,
}: Props & {
  initial?: string;
  sample?: Sample;
  runId?: string;
  index?: number;
  device?: Device;
}) {
  const [instruction, setInstruction] = useState(initial);
  const [message, setMessage] = useState<Message>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const id = device?.raw.id;
  const examples: Record<string, string> = {
    load: "increase load " + id + " by 10%",
    transformer: "change " + id + " to 3.15 MVA",
    branch:
      "set " + id + " to " + ((device?.raw.parallel_runs ?? 1) + 1) + " runs",
    bus: "add 300 kvar capacitor bank at " + id,
  };
  if (device && !examples[device.data.kind]) return null;
  return (
    <div className="text-xs">
      {sample?.trial_note && (
        <p className="mb-2 text-amber-800">{sample.trial_note}</p>
      )}
      {!!sample?.trials?.length && (
        <section className="mb-3 space-y-2">
          <h3 className="font-semibold">
            Overload alternatives at this sample
          </h3>
          {sample.trials.map((t) => (
            <div
              key={t.instruction}
              className="rounded border border-slate-200 p-2 space-y-1"
            >
              <b>
                {t.instruction} ·{" "}
                {t.cost_delta.toLocaleString("en-US", {
                  style: "currency",
                  currency: "USD",
                })}
              </b>
              <p>
                Loading {fmt(t.before_pct)}% → {fmt(t.after_pct ?? undefined)}%
                · limit {fmt(t.limit_pct)}%
              </p>
              <p>
                Minimum {fmt(t.min_pu)} pu · losses {fmt(t.losses_kw)} kW
              </p>
              <p>
                {t.outcome.replace(/_/g, " ")} · {t.violations.length}{" "}
                violations · {t.unknowns.length} unknowns
              </p>
              <button
                type="button"
                className={outline}
                disabled={busy || t.outcome === "INCONCLUSIVE"}
                onClick={() => {
                  setMessage(undefined);
                  setInstruction(t.instruction);
                }}
              >
                Use this change
              </button>
            </div>
          ))}
          <p>
            Illustrative costs. Each alternative changes one device
            independently.
          </p>
        </section>
      )}
      <form
        className="flex flex-wrap gap-2"
        onSubmit={async (e) => {
          e.preventDefault();
          const command =
            instruction.trim() || (device && examples[device.data.kind]);
          if (!command) return;
          setBusy(true);
          setError("");
          setMessage(undefined);
          try {
            const messages = await api.sendMessage(project.id, command, {
              run_id: runId,
              case_index: index,
            });
            setMessage(messages[1]);
          } catch (e) {
            setError(e instanceof Error ? e.message : "Preview failed.");
          } finally {
            setBusy(false);
          }
        }}
      >
        <input
          disabled={busy}
          required={!device}
          aria-label="Design change"
          className="min-w-48 flex-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-slate-800"
          placeholder={
            device ? examples[device.data.kind] : "Change TX_1 to 3.15 MVA"
          }
          value={instruction}
          onChange={(e) => {
            setInstruction(e.target.value);
            setMessage(undefined);
          }}
        />
        <button
          className={primary}
          disabled={busy || (!device && !instruction.trim())}
        >
          {busy ? "Calculating…" : "Preview change"}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {message && (
        <ChangeReview
          key={message.id}
          message={message}
          project={project}
          refresh={refresh}
        />
      )}
    </div>
  );
}

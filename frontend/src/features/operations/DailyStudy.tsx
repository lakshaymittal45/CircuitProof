import { lazy, Suspense, useEffect, useState } from "react";
import { EngineeringChart } from "../../components/EngineeringChart";
import { api } from "../../services/api";
import { fmt, type Drawing } from "./networkDrawing";

const Scene = lazy(() => import("./Network3D"));
export interface Hour {
  hour: number;
  grid: number;
  load: number;
  pv: number;
  wind: number;
  storage: number;
  reactive: number;
  losses: number;
  balanced: boolean;
  speed: number;
  irradiance: number;
  violations: string[];
  values: Record<string, Record<string, number>>;
}
type Props = {
  archId: string;
  drawing?: Drawing;
  selected?: string;
  select?: (id: string) => void;
};
const palette = ["#0369a1", "#c2410c", "#047857", "#7c3aed", "#be185d"];
const clock = (h: number) => String(h).padStart(2, "0") + ":00";

function exportStudy(rows: Hour[]) {
  const headers = [
    "hour",
    "grid_kW",
    "load_kW",
    "pv_kW",
    "wind_kW",
    "storage_kW",
    "loss_kW",
    "grid_kvar",
    "wind_m_s",
    "sun_W_m2",
    "balanced",
    "violations",
  ];
  const fields = Object.entries(rows[0].values).flatMap(([id, v]) =>
    Object.keys(v).map((key) => ({ id, key })),
  );
  const data = [
    headers.concat(fields.map((f) => f.id + " " + f.key)),
    ...rows.map((r) => [
      r.hour,
      r.grid,
      r.load,
      r.pv,
      r.wind,
      r.storage,
      r.losses,
      r.reactive,
      r.speed,
      r.irradiance,
      r.balanced,
      r.violations.join(" | "),
      ...fields.map((f) => r.values[f.id]?.[f.key]),
    ]),
  ];
  const a = document.createElement("a");
  const csv = data
    .map((row) =>
      row
        .map(
          (v) =>
            '"' +
            (typeof v === "string"
              ? v.replace(/^[=+@-]/, "'$&").replace(/"/g, '""')
              : String(v ?? "")) +
            '"',
        )
        .join(","),
    )
    .join("\r\n");
  a.href = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv" }));
  a.download = "hourly-study.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function DailyStudy({ archId, drawing, selected, select }: Props) {
  const [rows, setRows] = useState<Hour[]>([]);
  const [hour, setHour] = useState(12);
  const [play, setPlay] = useState(false);
  const [local, setLocal] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [inputs, setInputs] = useState([1000, 8, 100]);
  const row = rows[hour];
  const selectedId = selected?.slice(selected.indexOf(":") + 1) || local;
  const id = row && (selectedId || Object.keys(row.values)[0]);
  useEffect(() => {
    if (!play) return;
    const timer = setInterval(() => setHour((h) => (h + 1) % 24), 1050);
    return () => clearInterval(timer);
  }, [play]);
  async function run() {
    setLoading(true);
    setPlay(false);
    setRows([]);
    setError("");
    try {
      setRows(
        await api.dailyStudy(
          archId,
          inputs[0] / 1000,
          inputs[1],
          inputs[2] / 100,
        ),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Hourly study failed");
    } finally {
      setLoading(false);
    }
  }
  function plot(
    title: string,
    unit: string,
    traces: Record<string, (h: Hour) => number>,
  ) {
    const series = Object.entries(traces).map(([name, get], i) => ({
      name,
      color: palette[i % palette.length],
      values: rows.map(get),
    }));
    return (
      <section
        key={title}
        className="min-w-0 rounded-xl border border-slate-200 bg-white p-3 text-slate-800"
      >
        <h4 className="font-semibold">{title}</h4>
        <div className="my-2 flex flex-wrap gap-3">
          {series.map((t) => (
            <span key={t.name} style={{ color: t.color }}>
              {t.name} {fmt(t.values[hour])} {unit}
            </span>
          ))}
        </div>
        <EngineeringChart
          kind="line"
          labels={rows.map((h) => clock(h.hour))}
          series={series}
          yAxisLabel={unit}
          cursor={hour}
          yMin={unit === "pu" ? 0.9 : undefined}
          yMax={unit === "pu" ? 1.1 : unit.includes("%") ? 100 : undefined}
          onPick={(index) => {
            setPlay(false);
            setHour(index);
          }}
        />
      </section>
    );
  }
  return (
    <div className="space-y-3 text-xs">
      <form
        className="flex flex-wrap items-end gap-4 rounded-xl bg-[#102d44] p-4 text-white"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <div className="mr-auto">
          <h3 className="text-base font-semibold">24-hour AC study</h3>
          <p className="text-sky-200">
            Hourly operating points · illustrative day
          </p>
        </div>
        {["Peak sun (W/m²)", "Mean wind (m/s)", "Peak demand (%)"].map(
          (label, i) => (
            <label key={label}>
              {label}
              <input
                type="number"
                step="any"
                required
                className="mt-1 block w-28 rounded bg-white p-1.5 text-slate-900"
                disabled={loading}
                value={inputs[i]}
                min={i === 2 ? 1 : 0}
                max={[1200, 35, 200][i]}
                onChange={(e) => {
                  setPlay(false);
                  setRows([]);
                  setInputs(
                    inputs.map((v, j) =>
                      i === j ? Number(e.target.value) : v,
                    ),
                  );
                }}
              />
            </label>
          ),
        )}
        <button
          disabled={loading}
          className="rounded-md bg-sky-600 px-4 py-2 font-semibold text-white"
        >
          {loading ? "Solving 24 hours…" : "Run day"}
        </button>
      </form>
      <p>
        Sample demand varies from 50–100% of peak. PV follows daylight from
        06:00 to 18:00 with 96% conversion. Wind varies ±30% with a 3 / 12 / 25
        m/s cut-in, rated and cut-out curve. Storage charges 10:00–16:00 and
        discharges 17:00–22:00 down to a 10% reserve. Grid charging is allowed.
      </p>
      {error && (
        <p role="alert" className="text-red-600">
          {error}
        </p>
      )}
      {row && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <button
              className="rounded bg-sky-700 px-3 py-2 text-white"
              onClick={() => setPlay(!play)}
            >
              {play ? "Pause" : "Play day"}
            </button>
            <b className="font-mono text-base">{clock(hour)}</b>
            <input
              className="min-w-32 flex-1"
              type="range"
              aria-label="Study hour"
              min="0"
              max="23"
              value={hour}
              onChange={(e) => {
                setPlay(false);
                setHour(+e.target.value);
              }}
            />
            <button
              className="rounded border px-3 py-2"
              onClick={() => exportStudy(rows)}
            >
              Hourly CSV
            </button>
          </div>
          <div className="flex flex-wrap gap-4 font-medium">
            <span>Grid {fmt(row.grid)} kW</span>
            <span>Loss {fmt(row.losses)} kW</span>
            <span>Wind {fmt(row.speed)} m/s</span>
            <span>Sun {fmt(row.irradiance)} W/m²</span>
            <span
              className={
                row.violations.length || !row.balanced
                  ? "text-red-600"
                  : "text-emerald-600"
              }
            >
              {row.balanced ? "" : "Power imbalance · "}
              {row.violations.length
                ? "Outside limits · " + row.violations.join(", ")
                : "Voltage and loading within limits"}
            </span>
          </div>
        </>
      )}
      {drawing && select && (
        <Suspense fallback={<p>Loading 3D…</p>}>
          <Scene
            drawing={drawing}
            select={select}
            selected={selected || ""}
            frame={row}
          />
        </Suspense>
      )}
      {row && (
        <>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            {[
              [
                "Grid import",
                rows.reduce((sum, h) => sum + Math.max(h.grid, 0), 0),
              ],
              [
                "Grid export",
                rows.reduce((sum, h) => sum + Math.max(-h.grid, 0), 0),
              ],
              ["PV and wind", rows.reduce((sum, h) => sum + h.pv + h.wind, 0)],
              ["Network losses", rows.reduce((sum, h) => sum + h.losses, 0)],
            ].map(([label, kwh]) => (
              <div
                key={label}
                className="rounded-lg bg-sky-50 p-3 text-slate-700"
              >
                {label} · 24 h
                <strong className="block text-base">
                  {Number(kwh).toFixed(1)} kWh
                </strong>
              </div>
            ))}
          </div>
          <label className="block font-semibold">
            Component traces
            <select
              className="ml-3 rounded border bg-white p-2 text-slate-800"
              value={id}
              onChange={(e) => {
                setLocal(e.target.value);
                const node = drawing?.nodes.find(
                  (n) => n.raw.id === e.target.value,
                );
                if (node) select?.(node.id);
              }}
            >
              {!row.values[id] && (
                <option value={id}>{id} · No hourly data</option>
              )}
              {Object.keys(row.values).map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <p>
            Click a graph to set the study hour. Negative grid power indicates
            export. Negative storage power indicates charging. Charge and
            reservoir values are end-of-hour estimates.
          </p>
          <div className="grid gap-3 xl:grid-cols-2">
            {Object.keys(row.values[id] ?? {}).map((key) =>
              plot(id + " · " + key, key, { [id]: (h) => h.values[id][key] }),
            )}
            {plot("Power exchange", "kW", {
              Grid: (h) => h.grid,
              Demand: (h) => h.load,
              PV: (h) => h.pv,
              Wind: (h) => h.wind,
              Storage: (h) => h.storage,
            })}
            {plot("Wind speed", "m/s", { Wind: (h) => h.speed })}
            {plot("Solar irradiance", "W/m²", { Sun: (h) => h.irradiance })}
            {plot("Network losses", "kW", { Loss: (h) => h.losses })}
            {plot("Reactive exchange", "kvar", { Grid: (h) => h.reactive })}
          </div>
        </>
      )}
    </div>
  );
}

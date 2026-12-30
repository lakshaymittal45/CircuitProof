import React from "react";

export interface ChartSeries {
  name: string;
  color: string;
  values: Array<number | null | undefined>;
}

interface Props {
  labels: string[];
  series: ChartSeries[];
  kind: "line" | "bar" | "grouped-bar";
  yAxisLabel: string;
  yMin?: number;
  yMax?: number;
  targetBand?: { min: number; max: number; color?: string };
  height?: number;
  cursor?: number;
  onPick?: (index: number) => void;
}

const WIDTH = 800;
const PLOT_LEFT = 58;
const PLOT_RIGHT = 18;
const PLOT_TOP = 18;
const PLOT_BOTTOM = 86;

const tick = (value: number) => Number(value.toPrecision(3)).toString();

export const EngineeringChart: React.FC<Props> = ({
  labels,
  series,
  kind,
  yAxisLabel,
  yMin,
  yMax,
  targetBand,
  height = 280,
  cursor,
  onPick,
}) => {
  const ref = React.useRef<SVGSVGElement>(null);
  function saveGraph() {
    if (!ref.current) return;
    const node = ref.current.cloneNode(true) as SVGSVGElement;
    const title =
      ref.current.closest("section")?.querySelector("h3,h4")?.textContent ||
      yAxisLabel;
    node.setAttribute("width", String(WIDTH));
    node.setAttribute("height", String(height + 30));
    node.setAttribute("viewBox", `0 -30 ${WIDTH} ${height + 30}`);
    node.setAttribute("font-family", "Arial, sans-serif");
    node.style.background = "white";
    node.style.cursor = "default";
    const caption = document.createElementNS(
      "http://www.w3.org/2000/svg",
      "text",
    );
    caption.setAttribute("x", "15");
    caption.setAttribute("y", "-9");
    caption.setAttribute("fill", "#173958");
    caption.textContent = title;
    node.append(caption);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([new XMLSerializer().serializeToString(node)], {
        type: "image/svg+xml",
      }),
    );
    link.download = title.replace(/[^A-Za-z0-9_-]+/g, "-") + ".svg";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
  const values = series
    .flatMap((item) => item.values)
    .filter(
      (value): value is number =>
        typeof value === "number" && Number.isFinite(value),
    );
  if (!labels.length || !values.length) {
    return (
      <div className="grid h-48 place-items-center text-xs text-slate-500">
        No numeric results are available to chart.
      </div>
    );
  }

  const rawMin = Math.min(yMin ?? 0, ...values, targetBand?.min ?? Infinity);
  const rawMax =
    Math.max(yMax ?? 0, ...values, targetBand?.max ?? -Infinity) *
    (yMax == null ? 1.12 : 1);
  const max = rawMax <= rawMin ? rawMin + 1 : rawMax;
  const min = rawMin;
  const plotWidth = WIDTH - PLOT_LEFT - PLOT_RIGHT;
  const plotHeight = height - PLOT_TOP - PLOT_BOTTOM;
  const bottom = PLOT_TOP + plotHeight;
  const x = (index: number) =>
    PLOT_LEFT + ((index + 0.5) * plotWidth) / labels.length;
  const y = (value: number) =>
    PLOT_TOP + ((max - value) * plotHeight) / (max - min);
  const tickCount = 4;
  const ticks = Array.from(
    { length: tickCount + 1 },
    (_, index) => min + ((max - min) * index) / tickCount,
  );
  const groupWidth = plotWidth / labels.length;
  const seriesWidth = Math.min(
    36,
    (groupWidth * 0.72) / Math.max(1, series.length),
  );
  const labelStep = Math.max(1, Math.ceil(labels.length / 12));

  return (
    <div className="w-full overflow-hidden">
      <svg
        ref={ref}
        role="img"
        aria-label={`${yAxisLabel} chart`}
        viewBox={`0 0 ${WIDTH} ${height}`}
        className="h-auto w-full"
        style={{ cursor: onPick ? "crosshair" : undefined }}
        onClick={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          const xValue = ((event.clientX - box.left) * WIDTH) / box.width;
          if (onPick && xValue >= PLOT_LEFT && xValue < WIDTH - PLOT_RIGHT)
            onPick(Math.floor((xValue - PLOT_LEFT) / groupWidth));
        }}
        preserveAspectRatio="xMidYMid meet"
      >
        {targetBand && (
          <rect
            x={PLOT_LEFT}
            y={y(targetBand.max)}
            width={plotWidth}
            height={Math.max(0, y(targetBand.min) - y(targetBand.max))}
            fill={targetBand.color || "#10b981"}
            fillOpacity="0.10"
          />
        )}
        {cursor != null && (
          <line
            x1={x(cursor)}
            x2={x(cursor)}
            y1={PLOT_TOP}
            y2={bottom}
            stroke="#0f172a"
            strokeDasharray="5 3"
          />
        )}
        {ticks.map((value, index) => (
          <g key={`tick-${index}`}>
            <line
              x1={PLOT_LEFT}
              x2={WIDTH - PLOT_RIGHT}
              y1={y(value)}
              y2={y(value)}
              stroke="#e2e8f0"
              strokeWidth="1"
            />
            <text
              x={PLOT_LEFT - 8}
              y={y(value) + 4}
              textAnchor="end"
              fill="#64748b"
              fontSize="11"
            >
              {tick(value)}
            </text>
          </g>
        ))}
        {targetBand &&
          [targetBand.min, targetBand.max].map((value) => (
            <line
              key={`target-${value}`}
              x1={PLOT_LEFT}
              x2={WIDTH - PLOT_RIGHT}
              y1={y(value)}
              y2={y(value)}
              stroke="#059669"
              strokeDasharray="4 4"
              strokeWidth="1"
            />
          ))}
        <line
          x1={PLOT_LEFT}
          x2={WIDTH - PLOT_RIGHT}
          y1={bottom}
          y2={bottom}
          stroke="#94a3b8"
        />
        {kind === "line" &&
          series.map((item) => {
            const points = item.values.map((value, index) => {
              if (value == null || !Number.isFinite(value)) return "";
              return (
                (Number.isFinite(item.values[index - 1]) ? "L" : "M") +
                x(index) +
                "," +
                y(value)
              );
            });
            return (
              <g key={item.name}>
                {points.length > 1 && (
                  <path
                    d={points.join(" ")}
                    fill="none"
                    stroke={item.color}
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                    strokeLinecap="round"
                  />
                )}
                {item.values.map((value, index) =>
                  value == null || !Number.isFinite(value) ? null : (
                    <circle
                      key={`${item.name}-${index}`}
                      cx={x(index)}
                      cy={y(value)}
                      r="4"
                      fill={item.color}
                      stroke="white"
                      strokeWidth="1.5"
                    >
                      <title>{`${labels[index]} · ${item.name}: ${tick(value)}`}</title>
                    </circle>
                  ),
                )}
              </g>
            );
          })}
        {(kind === "bar" || kind === "grouped-bar") &&
          series.map((item, seriesIndex) => (
            <g key={item.name}>
              {item.values.map((value, index) => {
                if (value == null || !Number.isFinite(value)) return null;
                const left =
                  kind === "grouped-bar"
                    ? x(index) -
                      (series.length * seriesWidth) / 2 +
                      seriesIndex * seriesWidth
                    : x(index) - Math.min(36, groupWidth * 0.58) / 2;
                const width =
                  kind === "grouped-bar"
                    ? seriesWidth * 0.88
                    : Math.min(36, groupWidth * 0.58);
                const baseline = y(Math.max(min, Math.min(0, max)));
                const top = Math.min(y(value), baseline);
                const barHeight = Math.max(1, Math.abs(y(value) - baseline));
                return (
                  <rect
                    key={`${item.name}-${index}`}
                    x={left}
                    y={top}
                    width={width}
                    height={barHeight}
                    rx="3"
                    fill={item.color}
                  >
                    <title>{`${labels[index]} · ${item.name}: ${tick(value)}`}</title>
                  </rect>
                );
              })}
            </g>
          ))}
        {labels.map(
          (label, index) =>
            index % labelStep === 0 && (
              <text
                key={`${label}-${index}`}
                x={x(index)}
                y={bottom + 18}
                textAnchor="end"
                transform={`rotate(-28 ${x(index)} ${bottom + 18})`}
                fill="#64748b"
                fontSize="10"
              >
                {label.length > 22 ? `${label.slice(0, 20)}…` : label}
              </text>
            ),
        )}
        <text
          x="14"
          y={PLOT_TOP + plotHeight / 2}
          textAnchor="middle"
          transform={`rotate(-90 14 ${PLOT_TOP + plotHeight / 2})`}
          fill="#475569"
          fontSize="11"
        >
          {yAxisLabel}
        </text>
        {series.length > 1 &&
          series.map((item, index) => (
            <g
              key={`legend-${item.name}`}
              transform={`translate(${PLOT_LEFT + index * 138}, ${height - 10})`}
            >
              <rect width="10" height="10" rx="2" fill={item.color} />
              <text x="15" y="9" fill="#475569" fontSize="10">
                {item.name}
              </text>
            </g>
          ))}
      </svg>
      <button
        type="button"
        onClick={saveGraph}
        className="ml-auto block rounded border border-slate-200 px-2 py-1 text-[11px] font-medium text-sky-700 hover:bg-sky-50"
      >
        Save graph · SVG
      </button>
    </div>
  );
};

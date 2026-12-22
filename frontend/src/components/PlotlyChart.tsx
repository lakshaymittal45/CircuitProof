import React, { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";

interface PlotlyChartProps {
  data: any[];
  layout?: Record<string, any>;
  className?: string;
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({ data, layout = {}, className = "w-full h-72" }) => {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const isLight = document.documentElement.classList.contains("light");

    const mergedLayout: Record<string, any> = {
      paper_bgcolor: isLight ? "#ffffff" : "rgba(0,0,0,0)",
      plot_bgcolor: isLight ? "#f8fafc" : "rgba(15,23,42,0.45)",
      font: { color: isLight ? "#334155" : "#cbd5e1", family: "Inter, sans-serif", size: 11 },
      margin: { t: 32, r: 20, b: 44, l: 54 },
      xaxis: { gridcolor: isLight ? "#e2e8f0" : "#1e293b", zerolinecolor: isLight ? "#94a3b8" : "#334155", ...(layout.xaxis || {}) },
      yaxis: { gridcolor: isLight ? "#e2e8f0" : "#1e293b", zerolinecolor: isLight ? "#94a3b8" : "#334155", ...(layout.yaxis || {}) },
      ...layout,
    };

    Plotly.newPlot(el, data, mergedLayout, { responsive: true, displayModeBar: false });

    return () => {
      Plotly.purge(el);
    };
  }, [data, layout]);

  return <div ref={containerRef} className={className} />;
};

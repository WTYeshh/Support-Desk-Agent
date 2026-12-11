import React from "react";

function gaussianKde(samples, grid) {
  const n = samples.length;
  if (n < 2) return null;
  const mean = samples.reduce((a, b) => a + b, 0) / n;
  const variance = samples.reduce((a, b) => a + (b - mean) ** 2, 0) / n;
  const std = Math.sqrt(variance);
  if (std < 1.0) return null;

  const bw = Math.max(1.06 * std * Math.pow(n, -0.2), 2.0);
  const coef = 1 / (n * bw * Math.sqrt(2 * Math.PI));
  return grid.map((x) => {
    let sum = 0;
    for (let i = 0; i < n; i++) {
      const z = (x - samples[i]) / bw;
      sum += Math.exp(-0.5 * z * z);
    }
    return coef * sum;
  });
}

function buildHistogram(samples, bins = 10) {
  const counts = new Array(bins).fill(0);
  const width = 100 / bins;
  samples.forEach((v) => {
    const idx = Math.min(bins - 1, Math.max(0, Math.floor(v / width)));
    counts[idx] += 1;
  });
  const total = samples.length || 1;
  return counts.map((c) => c / (total * width));
}

export default function ConfidenceCurve({
  values = [],
  handwrittenValues = [],
  thresholdPct = 45,
  markerPct = null,
  pointValues = [],
  title = "Confidence Distribution Across Action Zones",
}) {
  const W = 680;
  const H = 260;
  const PAD = { left: 42, right: 16, top: 28, bottom: 34 };
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;

  const xToPx = (pct) => PAD.left + (Math.min(100, Math.max(0, pct)) / 100) * plotW;

  const grid = Array.from({ length: 101 }, (_, i) => i);
  const isSpike =
    values.length < 2 ||
    values.filter((v) => v >= 99.5).length / values.length > 0.95;

  const kdeMain = isSpike ? null : gaussianKde(values, grid);
  const histMain = kdeMain ? null : buildHistogram(values, 10);
  const kdeHw =
    !isSpike && handwrittenValues.length >= 2
      ? gaussianKde(handwrittenValues, grid)
      : null;

  const maxY = Math.max(
    0.02,
    ...(kdeMain || [0]),
    ...(histMain || [0]),
    ...(kdeHw || [0])
  );
  const yToPx = (y) => PAD.top + plotH - (y / maxY) * (plotH * 0.9);

  const mainPath = kdeMain
    ? kdeMain
        .map((y, i) => `${i === 0 ? "M" : "L"}${xToPx(grid[i]).toFixed(1)},${yToPx(y).toFixed(1)}`)
        .join(" ")
    : "";
  const mainArea = kdeMain
    ? `${mainPath} L${xToPx(100).toFixed(1)},${(PAD.top + plotH).toFixed(1)} L${xToPx(0).toFixed(1)},${(PAD.top + plotH).toFixed(1)} Z`
    : "";

  const hwPath = kdeHw
    ? kdeHw
        .map((y, i) => `${i === 0 ? "M" : "L"}${xToPx(grid[i]).toFixed(1)},${yToPx(y).toFixed(1)}`)
        .join(" ")
    : "";

  const thX = xToPx(thresholdPct);
  const x75 = xToPx(Math.max(thresholdPct, 75));

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", background: "#161b22", borderRadius: 8, border: "1px solid #30363d" }}>
        <text x={PAD.left} y={18} fill="#e6edf3" fontSize="12" fontWeight="600">
          {title}
        </text>

        {/* Three shaded zones */}
        <rect x={PAD.left} y={PAD.top} width={Math.max(0, thX - PAD.left)} height={plotH} fill="rgba(248,81,73,0.14)" />
        {thresholdPct < 75 && (
          <rect x={thX} y={PAD.top} width={Math.max(0, x75 - thX)} height={plotH} fill="rgba(210,153,34,0.14)" />
        )}
        <rect x={x75} y={PAD.top} width={Math.max(0, xToPx(100) - x75)} height={plotH} fill="rgba(63,185,80,0.14)" />

        {/* Histogram fallback */}
        {histMain &&
          histMain.map((h, i) => {
            const bx = xToPx(i * 10);
            const bw = xToPx((i + 1) * 10) - bx - 1;
            const by = yToPx(h);
            return (
              <rect
                key={i}
                x={bx}
                y={by}
                width={Math.max(1, bw)}
                height={PAD.top + plotH - by}
                fill="rgba(79,139,249,0.55)"
                stroke="#79b8ff"
                strokeWidth="0.8"
              />
            );
          })}

        {/* KDE curves */}
        {kdeMain && (
          <>
            <path d={mainArea} fill="rgba(79,139,249,0.22)" />
            <path d={mainPath} fill="none" stroke="#4f8bf9" strokeWidth="2.2" />
          </>
        )}
        {kdeHw && <path d={hwPath} fill="none" stroke="#ffa657" strokeWidth="2" />}

        {/* Threshold line */}
        <line x1={thX} y1={PAD.top} x2={thX} y2={PAD.top + plotH} stroke="#f85149" strokeWidth="1.6" strokeDasharray="5 4" />

        {/* Optional DB ticket dots */}
        {pointValues.map((pct, idx) => (
          <circle
            key={idx}
            cx={xToPx(pct)}
            cy={PAD.top + plotH - 5}
            r="3.8"
            fill="#e6edf3"
            stroke="#4f8bf9"
            strokeWidth="1.3"
          />
        ))}

        {/* Live ticket marker */}
        {markerPct !== null && (
          <>
            <line
              x1={xToPx(markerPct)}
              y1={PAD.top}
              x2={xToPx(markerPct)}
              y2={PAD.top + plotH}
              stroke="#ffffff"
              strokeWidth="1.4"
              strokeDasharray="2 3"
            />
            <circle
              cx={xToPx(markerPct)}
              cy={PAD.top + plotH * 0.45}
              r="5.5"
              fill="#4f8bf9"
              stroke="#ffffff"
              strokeWidth="1.8"
            />
            <text
              x={Math.min(xToPx(markerPct) + 8, W - 95)}
              y={PAD.top + 16}
              fill="#ffffff"
              fontSize="11"
              fontWeight="600"
            >
              This ticket ({markerPct.toFixed(1)}%)
            </text>
          </>
        )}

        {/* X axis ticks */}
        {[0, 25, 50, 75, 100].map((t) => (
          <g key={t}>
            <line x1={xToPx(t)} y1={PAD.top + plotH} x2={xToPx(t)} y2={PAD.top + plotH + 4} stroke="#8b949e" />
            <text x={xToPx(t)} y={H - 12} fill="#8b949e" fontSize="10" textAnchor="middle">
              {t}%
            </text>
          </g>
        ))}
      </svg>
      <div className="muted" style={{ marginTop: "0.35rem" }}>
        How to read: curves show where ticket confidences fall across the three action zones (red = escalate, amber = review, green = confident); further right means higher certainty.
      </div>
    </div>
  );
}

import { useEffect, useRef, useState } from "react";

export interface Series {
  key: string;
  label: string;
  color: string;
}

interface Props {
  title: string;
  labels: string[]; // one per column (x axis)
  series: Series[]; // stacked bottom to top
  values: number[][]; // values[seriesIndex][columnIndex]
  format: (n: number) => string; // axis ticks and tooltip values
  ariaLabel: string;
}

const H = 260;
const PAD = { top: 12, right: 8, bottom: 28, left: 60 };
const GAP = 2; // surface gap between stacked segments

// "Nice" axis maximum and 4 evenly spaced ticks (1, 2, 2.5 or 5 × 10^n).
function niceTicks(max: number): number[] {
  if (max <= 0) return [0, 1];
  const raw = max / 4;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * pow).find((s) => s >= raw) ?? raw;
  return Array.from({ length: 5 }, (_, i) => i * step);
}

// Column with a 4px rounded top and a square base.
function column(x: number, y: number, w: number, h: number, rounded: boolean): string {
  const r = rounded ? Math.min(4, h, w / 2) : 0;
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
}

export default function ColumnChart({ title, labels, series, values, format, ariaLabel }: Props) {
  const [hover, setHover] = useState<number | null>(null);
  // Draw at the real pixel width, so axis text keeps its size on phones instead of scaling down.
  const bodyRef = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(720);
  useEffect(() => {
    const el = bodyRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setW(Math.max(280, Math.round(entry.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const totals = labels.map((_, i) => values.reduce((sum, s) => sum + (s[i] ?? 0), 0));
  const ticks = niceTicks(Math.max(...totals, 0));
  const top = ticks[ticks.length - 1];
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;
  const band = plotW / labels.length;
  const barW = Math.min(24, band * 0.62);
  const y = (v: number) => PAD.top + plotH - (v / top) * plotH;
  // Tooltip anchor in % of the width. Shifting it by the same % keeps it inside the chart.
  const tipX = hover === null ? 0 : ((PAD.left + band * hover + band / 2) / W) * 100;

  return (
    <figure className="chart">
      <figcaption className="chart-head">
        <span className="chart-title">{title}</span>
        {series.length > 1 && (
          <span className="legend">
            {series.map((s) => (
              <span key={s.key} className="legend-item">
                <span className="swatch" style={{ background: s.color }} />
                {s.label}
              </span>
            ))}
          </span>
        )}
      </figcaption>
      <div className="chart-body" ref={bodyRef}>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={ariaLabel} onMouseLeave={() => setHover(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className="grid" />
              <text x={PAD.left - 8} y={y(t)} className="tick" textAnchor="end" dominantBaseline="middle">
                {format(t)}
              </text>
            </g>
          ))}
          {labels.map((label, i) => {
            const x = PAD.left + band * i + (band - barW) / 2;
            let base = 0;
            const visible = series.map((_, si) => (values[si][i] ?? 0) > 0);
            const lastVisible = visible.lastIndexOf(true);
            return (
              <g key={label} opacity={hover === null || hover === i ? 1 : 0.45}>
                {series.map((s, si) => {
                  const v = values[si][i] ?? 0;
                  if (v <= 0) return null;
                  const y0 = y(base);
                  base += v;
                  const y1 = y(base);
                  const gap = si > 0 && base - v > 0 ? GAP : 0;
                  const h = Math.max(1, y0 - y1 - gap);
                  return <path key={s.key} d={column(x, y1, barW, h, si === lastVisible)} fill={s.color} />;
                })}
                {/* Hit target: the whole band, taller than the mark. */}
                <rect
                  x={PAD.left + band * i}
                  y={PAD.top}
                  width={band}
                  height={plotH}
                  fill="transparent"
                  onMouseEnter={() => setHover(i)}
                />
              </g>
            );
          })}
          {[0, Math.floor(labels.length / 2), labels.length - 1].map((i) => (
            <text key={i} x={PAD.left + band * i + band / 2} y={H - 6} className="tick" textAnchor="middle">
              {labels[i]}
            </text>
          ))}
        </svg>
        {hover !== null && (
          <div
            className="tooltip"
            style={{ left: `${tipX}%`, transform: `translateX(-${tipX}%)` }}
            role="status"
          >
            <strong>{labels[hover]}</strong>
            {series.map((s, si) => (
              <span key={s.key} className="tooltip-row">
                <span className="swatch" style={{ background: s.color }} />
                {s.label} <b>{format(values[si][hover] ?? 0)}</b>
              </span>
            ))}
          </div>
        )}
      </div>
    </figure>
  );
}

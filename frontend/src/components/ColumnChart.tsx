import { useEffect, useRef, useState } from "react";

export interface Series {
  label: string;
  color: string;
  values: number[]; // one per column
}

interface Props {
  title: string;
  labels: string[]; // one per column (x axis)
  series: Series[]; // stacked bottom to top
  formatValue: (value: number) => string; // axis ticks and tooltip values
  ariaLabel: string;
}

const HEIGHT = 260;
const PADDING = { top: 12, right: 8, bottom: 28, left: 60 };
const PLOT_HEIGHT = HEIGHT - PADDING.top - PADDING.bottom;
const INITIAL_WIDTH = 720;
const MIN_WIDTH = 280;
const MAX_COLUMN_WIDTH = 24;
const SEGMENT_GAP = 2; // surface gap between stacked segments

// Five evenly spaced ticks, from 0 to at least `max`. The step is a round number: 1, 2, 2.5 or 5 × 10^n.
function axisTicks(max: number): number[] {
  if (max <= 0) return [0, 1];
  const minStep = max / 4;
  const magnitude = 10 ** Math.floor(Math.log10(minStep));
  const roundSteps = [1, 2, 2.5, 5, 10].map((multiple) => multiple * magnitude);
  const step = roundSteps.find((candidate) => candidate >= minStep) ?? minStep;
  return [0, 1, 2, 3, 4].map((index) => index * step);
}

// Rectangle with a square base and, when `rounded`, 4px rounded top corners.
function segmentPath(x: number, y: number, width: number, height: number, rounded: boolean): string {
  const radius = rounded ? Math.min(4, height, width / 2) : 0;
  const right = x + width;
  const bottom = y + height;
  return (
    `M${x},${bottom}V${y + radius}Q${x},${y} ${x + radius},${y}` +
    `H${right - radius}Q${right},${y} ${right},${y + radius}V${bottom}Z`
  );
}

export default function ColumnChart({ title, labels, series, formatValue, ariaLabel }: Props) {
  const [hoveredColumn, setHoveredColumn] = useState<number | null>(null);

  // Draw at the real pixel width, so axis text keeps its size on phones instead of scaling down.
  const bodyRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(INITIAL_WIDTH);
  useEffect(() => {
    if (!bodyRef.current) return;
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.max(MIN_WIDTH, Math.round(entry.contentRect.width))),
    );
    observer.observe(bodyRef.current);
    return () => observer.disconnect();
  }, []);

  const columnTotals = labels.map((_, column) => series.reduce((sum, { values }) => sum + values[column], 0));
  const ticks = axisTicks(Math.max(...columnTotals, 0));
  const axisMax = ticks[ticks.length - 1];
  const yOf = (value: number) => PADDING.top + PLOT_HEIGHT - (value / axisMax) * PLOT_HEIGHT;

  // Each column is centered in a band, and the bands share the plot width equally.
  const bandWidth = (width - PADDING.left - PADDING.right) / labels.length;
  const bandLeft = (column: number) => PADDING.left + bandWidth * column;
  const bandCenter = (column: number) => bandLeft(column) + bandWidth / 2;
  const columnWidth = Math.min(MAX_COLUMN_WIDTH, bandWidth * 0.62);
  const labeledColumns = [0, Math.floor(labels.length / 2), labels.length - 1];

  return (
    <figure className="chart">
      <figcaption className="chart-head">
        <span className="chart-title">{title}</span>
        {series.length > 1 && (
          <span className="legend">
            {series.map(({ label, color }) => (
              <span key={label} className="legend-item">
                <span className="swatch" style={{ background: color }} />
                {label}
              </span>
            ))}
          </span>
        )}
      </figcaption>
      <div className="chart-body" ref={bodyRef}>
        <svg
          viewBox={`0 0 ${width} ${HEIGHT}`}
          role="img"
          aria-label={ariaLabel}
          onMouseLeave={() => setHoveredColumn(null)}
        >
          {ticks.map((tick) => (
            <g key={tick}>
              <line
                x1={PADDING.left}
                x2={width - PADDING.right}
                y1={yOf(tick)}
                y2={yOf(tick)}
                className="grid"
              />
              <text
                x={PADDING.left - 8}
                y={yOf(tick)}
                className="tick"
                textAnchor="end"
                dominantBaseline="middle"
              >
                {formatValue(tick)}
              </text>
            </g>
          ))}
          {labels.map((label, column) => (
            <g key={label} opacity={hoveredColumn === null || hoveredColumn === column ? 1 : 0.45}>
              <ColumnSegments
                series={series}
                column={column}
                x={bandLeft(column) + (bandWidth - columnWidth) / 2}
                width={columnWidth}
                yOf={yOf}
              />
              {/* Hit target: the whole band, taller than the mark. */}
              <rect
                x={bandLeft(column)}
                y={PADDING.top}
                width={bandWidth}
                height={PLOT_HEIGHT}
                fill="transparent"
                onMouseEnter={() => setHoveredColumn(column)}
              />
            </g>
          ))}
          {labeledColumns.map((column) => (
            <text key={column} x={bandCenter(column)} y={HEIGHT - 6} className="tick" textAnchor="middle">
              {labels[column]}
            </text>
          ))}
        </svg>
        {hoveredColumn !== null && (
          <Tooltip
            title={labels[hoveredColumn]}
            series={series}
            column={hoveredColumn}
            leftPercent={(bandCenter(hoveredColumn) / width) * 100}
            formatValue={formatValue}
          />
        )}
      </div>
    </figure>
  );
}

interface ColumnSegmentsProps {
  series: Series[];
  column: number;
  x: number;
  width: number;
  yOf: (value: number) => number;
}

// One column: its non-empty values stacked bottom to top, with only the top one rounded.
function ColumnSegments({ series, column, x, width, yOf }: ColumnSegmentsProps) {
  const visibleSeries = series.filter(({ values }) => values[column] > 0);
  let stackedValue = 0;

  return (
    <>
      {visibleSeries.map(({ label, color, values }, index) => {
        const bottom = yOf(stackedValue);
        stackedValue += values[column];
        const top = yOf(stackedValue);
        const gap = index > 0 ? SEGMENT_GAP : 0;
        const height = Math.max(1, bottom - top - gap);
        const isTopSegment = index === visibleSeries.length - 1;
        return <path key={label} d={segmentPath(x, top, width, height, isTopSegment)} fill={color} />;
      })}
    </>
  );
}

interface TooltipProps {
  title: string;
  series: Series[];
  column: number;
  leftPercent: number;
  formatValue: (value: number) => string;
}

function Tooltip({ title, series, column, leftPercent, formatValue }: TooltipProps) {
  return (
    <div
      className="tooltip"
      // Shifting the tooltip back by the same % keeps it inside the chart.
      style={{ left: `${leftPercent}%`, transform: `translateX(-${leftPercent}%)` }}
      role="status"
    >
      <strong>{title}</strong>
      {series.map(({ label, color, values }) => (
        <span key={label} className="tooltip-row">
          <span className="swatch" style={{ background: color }} />
          {/* The hovered column is gone if the period got shorter in the meantime. */}
          {label} <b>{formatValue(values[column] ?? 0)}</b>
        </span>
      ))}
    </div>
  );
}

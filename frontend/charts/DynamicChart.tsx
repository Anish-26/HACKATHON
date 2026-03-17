import React from 'react';
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  PieChart, Pie, Cell, AreaChart, Area
} from 'recharts';

const COLORS = ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#EC4899', '#14B8A6', '#F97316'];

function humanizeKey(value: string) {
  return value.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatValue(value: unknown) {
  const numeric = Number(value);
  if (Number.isNaN(numeric)) {
    return String(value ?? '');
  }
  if (Number.isInteger(numeric)) {
    return numeric.toLocaleString();
  }
  return numeric.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

interface ChartProps {
  data: any[];
  chartType: string;
  title?: string;
  highlightHighest?: boolean;
  highlightLabel?: string;
  highlightMetricLabel?: string;
  highlightMetricValue?: string;
}

export default function DynamicChart({
  data,
  chartType,
  title,
  highlightHighest = true,
  highlightLabel,
  highlightMetricLabel,
  highlightMetricValue
}: ChartProps) {
  if (!data || data.length === 0) {
    return <div className="flex items-center justify-center h-full text-gray-400 font-medium italic">No data points available for this visualization</div>;
  }

  // Auto-detect keys
  const keys = Object.keys(data[0] || {});
  const xAxisKey = keys.find(k => isNaN(Number(data[0][k]))) || keys[0];
  const yAxisKeys = keys.filter(k => k !== xAxisKey && typeof data[0][k] === 'number');

  if (yAxisKeys.length === 0) {
    yAxisKeys.push(keys.find(k => k !== xAxisKey) || keys[1] || keys[0]);
  }

  const chartTypeLower = chartType.toLowerCase();
  const primaryMetricKey = yAxisKeys[0];
  const highestEntry = highlightHighest
    ? [...data].sort((a, b) => Number(b?.[primaryMetricKey] || 0) - Number(a?.[primaryMetricKey] || 0))[0]
    : null;

  const renderTooltip = () => (
    <Tooltip
      contentStyle={{ 
        backgroundColor: 'rgba(15, 23, 42, 0.95)', 
        borderRadius: '16px', 
        border: '1px solid rgba(20, 184, 166, 0.3)', 
        backdropFilter: 'blur(12px)',
        boxShadow: '0 20px 25px -5px rgb(0 0 0 / 0.5)',
        color: '#fff',
        padding: '12px'
      }}
      itemStyle={{ color: '#2DD4BF', fontWeight: 'bold' }}
      cursor={{ fill: 'rgba(20, 184, 166, 0.08)' }}
    />
  );

  const CustomHeader = () => title ? (
    <div className="absolute top-0 left-0 w-full px-6 pt-4 z-10">
      <h3 className="text-sm font-bold text-slate-200 tracking-tight">{title}</h3>
    </div>
  ) : null;

  const HighlightBadge = highlightHighest && highestEntry ? (
    <div className="absolute right-5 top-4 z-10 rounded-2xl border border-amber-400/20 bg-slate-950/90 px-3 py-2 shadow-lg backdrop-blur">
      <p className="text-[9px] font-black uppercase tracking-[0.18em] text-amber-300">Highest Result</p>
      <p className="mt-1 text-xs font-bold text-white">{highlightLabel || String(highestEntry?.[xAxisKey] ?? 'Top result')}</p>
      {(highlightMetricLabel || highlightMetricValue) && (
        <p className="mt-1 text-[11px] text-slate-400">{highlightMetricLabel || humanizeKey(primaryMetricKey)}: {highlightMetricValue || formatValue(highestEntry?.[primaryMetricKey])}</p>
      )}
    </div>
  ) : null;

  if (chartTypeLower === 'line') {
    return (
      <div className="w-full h-full relative pt-10">
        <CustomHeader />
        {HighlightBadge}
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 30, left: 20, bottom: 20 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(229, 231, 235, 0.1)" />
            <XAxis dataKey={xAxisKey} stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
            <YAxis stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
            {renderTooltip()}
            <Legend wrapperStyle={{ paddingTop: "20px", fontSize: '10px' }} />
            {yAxisKeys.map((key, i) => (
              <Line
                key={key}
                type="monotone"
                dataKey={key}
                stroke={COLORS[i % COLORS.length]}
                strokeWidth={4}
                dot={(props: any) => {
                  const { cx, cy, payload, value } = props;
                  const maxVal = Math.max(...data.map(d => d[key]));
                  if (value === maxVal && highlightHighest) {
                    return (
                      <g key={cx}>
                        <circle cx={cx} cy={cy} r={6} fill="#14B8A6" stroke="#fff" strokeWidth={2} />
                        <text x={cx} y={cy - 15} textAnchor="middle" fill="#5EEAD4" fontSize="10" fontWeight="bold">Peak Result</text>
                      </g>
                    );
                  }
                  return <circle cx={cx} cy={cy} r={4} fill={COLORS[i % COLORS.length]} key={cx} />;
                }}
                activeDot={{ r: 8, stroke: '#fff', strokeWidth: 2 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chartTypeLower === 'area') {
    return (
      <div className="w-full h-full relative pt-10">
        <CustomHeader />
        {HighlightBadge}
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 30, left: 20, bottom: 20 }}>
            <defs>
              {COLORS.map((color, i) => (
                <linearGradient key={`grad-${i}`} id={`color-${i}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={color} stopOpacity={0.3}/>
                  <stop offset="95%" stopColor={color} stopOpacity={0}/>
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(229, 231, 235, 0.1)" />
            <XAxis dataKey={xAxisKey} stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
            <YAxis stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
            {renderTooltip()}
            <Legend wrapperStyle={{ paddingTop: "20px", fontSize: '10px' }} />
            {yAxisKeys.map((key, i) => (
              <Area
                key={key}
                type="monotone"
                dataKey={key}
                stroke={COLORS[i % COLORS.length]}
                fillOpacity={1}
                fill={`url(#color-${i})`}
                strokeWidth={3}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chartTypeLower === 'pie') {
    const mainYKey = yAxisKeys[0];
    return (
      <div className="w-full h-full relative pt-10">
        <CustomHeader />
        {HighlightBadge}
        <ResponsiveContainer width="100%" height="100%">
          <PieChart margin={{ top: 10, right: 30, left: 20, bottom: 20 }}>
            {renderTooltip()}
            <Legend wrapperStyle={{ paddingTop: "20px", fontSize: '10px' }} />
            <Pie
              data={data}
              nameKey={xAxisKey}
              dataKey={mainYKey}
              cx="50%"
              cy="50%"
              outerRadius={90}
              innerRadius={60}
              paddingAngle={4}
              label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
              labelLine={false}
              stroke="none"
            >
              {data.map((entry, index) => {
                 const maxVal = Math.max(...data.map(d => d[mainYKey]));
                 return (
                   <Cell 
                     key={`cell-${index}`} 
                     fill={COLORS[index % COLORS.length]} 
                     fillOpacity={entry[mainYKey] === maxVal ? 1 : 0.6}
                     stroke={entry[mainYKey] === maxVal ? '#fff' : 'none'}
                     strokeWidth={2}
                   />
                 );
              })}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
      </div>
    );
  }

  const isHorizontal = chartTypeLower.includes('horizontal');

  return (
    <div className="w-full h-full relative pt-10">
      <CustomHeader />
      {HighlightBadge}
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          layout={isHorizontal ? "vertical" : "horizontal"}
          data={data}
          margin={{ top: 10, right: 30, left: isHorizontal ? 60 : 20, bottom: 20 }}
        >
          <CartesianGrid strokeDasharray="3 3" vertical={!isHorizontal} horizontal={isHorizontal} stroke="rgba(229, 231, 235, 0.05)" />
          
          {isHorizontal ? (
            <>
              <XAxis type="number" stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis type="category" dataKey={xAxisKey} stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} width={80} />
            </>
          ) : (
            <>
              <XAxis dataKey={xAxisKey} stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis stroke="#9CA3AF" tick={{ fill: '#6B7280', fontSize: 10 }} tickLine={false} axisLine={false} />
            </>
          )}
          
          {renderTooltip()}
          <Legend wrapperStyle={{ paddingTop: "20px", fontSize: '10px' }} />
          {yAxisKeys.map((key, i) => {
            const maxVal = Math.max(...data.map(d => d[key] || 0));
            return (
              <Bar
                key={key}
                dataKey={key}
                radius={isHorizontal ? [0, 8, 8, 0] : [8, 8, 0, 0]}
                barSize={isHorizontal ? 20 : 36}
              >
                {data.map((entry, index) => (
                  <Cell 
                    key={`cell-${index}`} 
                    fill={entry[key] === maxVal && highlightHighest ? '#2DD4BF' : (isHorizontal ? 'rgba(45, 212, 191, 0.2)' : 'rgba(45, 212, 191, 0.4)')}
                    stroke={entry[key] === maxVal && highlightHighest ? '#5EEAD4' : 'none'}
                    strokeWidth={entry[key] === maxVal && highlightHighest ? 2 : 0}
                    className="transition-all duration-500"
                  />
                ))}
              </Bar>
            );
          })}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

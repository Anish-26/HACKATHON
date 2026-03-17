import React, { useEffect, useMemo, useRef, useState } from 'react';
import DynamicChart from '../charts/DynamicChart';
import {
  Activity,
  BarChart2,
  Check,
  ChevronDown,
  Code2,
  Copy,
  Database,
  Download,
  Filter,
  HelpCircle,
  Loader2,
  Maximize2,
  Mic,
  RefreshCw,
  Send,
  Settings,
  Sparkles,
  TrendingUp,
  Upload,
  User,
  Workflow
} from 'lucide-react';

type MetricCard = { title: string; value: string; subtext: string };
type AutoInsight = { text: string; chart?: { title?: string; type: string; data: any[] } | null };
type AnalysisBlock = { query: string; steps: string[]; result: string };
type KeyFinding = {
  title: string;
  subject_label: string;
  subject_value: string;
  metric_label: string;
  metric_value: string;
  context: string;
};
type SqlQueryBlock = {
  title: string;
  query: string;
  label: string;
  explanation: string[];
  execution_note?: string;
};
type PipelineStep = { label: string; detail: string };
type WhyContext = {
  available: boolean;
  focus_dimension?: string | null;
  focus_value?: string | null;
  metric_hint?: string | null;
};
type WhyAnalysis = {
  headline: string;
  explanation: string[];
  metrics: MetricCard[];
  charts: { title: string; chart_type: string; data: any[] }[];
};
type UserMessage = { id: number; role: 'user'; text: string };
type AssistantMessage = {
  id: number;
  role: 'assistant';
  text: string;
  query: string;
  data?: any[];
  chartType?: string;
  chartTitle?: string;
  analysis?: AnalysisBlock;
  keyFinding?: KeyFinding;
  queryMetrics?: MetricCard[];
  observations?: string[];
  sqlQuery?: SqlQueryBlock;
  pipeline?: PipelineStep[];
  highlight?: { label?: string | null; metric_label?: string | null; metric_value?: string | null };
  whyContext?: WhyContext;
  whyAnalysis?: WhyAnalysis | null;
  whyLoading?: boolean;
};
type ChatMessage = UserMessage | AssistantMessage;

const API_BASE = 'http://localhost:8000';

function buildCsv(rows: any[]) {
  if (!rows.length) return '';
  const headers = Object.keys(rows[0]);
  const escape = (value: unknown) => `"${String(value ?? '').replace(/"/g, '""')}"`;
  return [headers.join(','), ...rows.map((row) => headers.map((h) => escape(row[h])).join(','))].join('\n');
}

function latestAssistant(history: ChatMessage[]) {
  return [...history].reverse().find((item): item is AssistantMessage => item.role === 'assistant');
}

function KpiIcon({ index }: { index: number }) {
  const tones = ['text-teal-400 bg-teal-500/10', 'text-cyan-400 bg-cyan-500/10', 'text-blue-400 bg-blue-500/10'];
  const tone = tones[index % tones.length].split(' ');
  return (
    <div className={`rounded-xl p-2 ${tone[1]}`}>
      <TrendingUp className={`h-4 w-4 ${tone[0]}`} />
    </div>
  );
}

export default function Dashboard() {
  const [query, setQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTable, setActiveTable] = useState<string | null>(null);
  const [targetTableRows, setTargetTableRows] = useState<number | null>(null);
  const [targetTableCols, setTargetTableCols] = useState<number | null>(null);
  const [queryHistory, setQueryHistory] = useState<ChatMessage[]>([]);
  const [kpis, setKpis] = useState<MetricCard[]>([]);
  const [aiInsights, setAiInsights] = useState<string[]>([]);
  const [autoInsights, setAutoInsights] = useState<AutoInsight[]>([]);
  const [uniqueValues, setUniqueValues] = useState<Record<string, string[]>>({});
  const [activeFilters, setActiveFilters] = useState<Record<string, string>>({});
  const [isFiltersOpen, setIsFiltersOpen] = useState(false);
  const [analysisLoadingStep, setAnalysisLoadingStep] = useState<string | null>(null);
  const [sqlOpen, setSqlOpen] = useState<Record<number, boolean>>({});
  const [copiedSqlId, setCopiedSqlId] = useState<number | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const secondaryFileInputRef = useRef<HTMLInputElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const messageCounterRef = useRef(0);

  const activeAssistant = useMemo(() => latestAssistant(queryHistory), [queryHistory]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [queryHistory]);

  useEffect(() => {
    let cancelled = false;

    const checkHealth = async () => {
      try {
        const response = await fetch(`${API_BASE}/health`);
        if (!cancelled) {
          setBackendOnline(response.ok);
        }
      } catch {
        if (!cancelled) {
          setBackendOnline(false);
        }
      }
    };

    checkHealth();
    const intervalId = window.setInterval(checkHealth, 15000);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, []);

  const nextId = () => {
    messageCounterRef.current += 1;
    return messageCounterRef.current;
  };

  const showError = (message: string) => {
    setError(message);
    window.setTimeout(() => setError((current) => (current === message ? null : current)), 2600);
  };

  const downloadRows = (rows: any[], name: string) => {
    const blob = new Blob([buildCsv(rows)], { type: 'text/csv;charset=utf-8;' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!file.name.endsWith('.csv')) {
      showError('Only CSV files are supported.');
      return;
    }

    setIsUploading(true);
    setError(null);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch(`${API_BASE}/upload`, { method: 'POST', body: formData });
      if (!response.ok) {
        const errData = await response.json();
        throw new Error(errData.detail || 'Upload failed');
      }

      const data = await response.json();
      setBackendOnline(true);
      setActiveTable(data.table_name);
      setTargetTableRows(data.row_count);
      setTargetTableCols(data.columns?.length || 0);
      setKpis(data.kpis || []);
      setAiInsights(data.insights || []);
      setAutoInsights(data.auto_insights || []);
      setUniqueValues(data.unique_values || {});
      setQueryHistory([]);
      setActiveFilters({});
      setSqlOpen({});
      setCopiedSqlId(null);
    } catch (err: any) {
      console.error(err);
      showError(`Failed to process CSV: ${err.message}`);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
      if (secondaryFileInputRef.current) secondaryFileInputRef.current.value = '';
    }
  };

  const handleSubmit = async (event?: React.FormEvent, customQuery?: string) => {
    if (event) event.preventDefault();
    const submittedQuery = customQuery || query;
    if (!submittedQuery.trim() || !activeTable) return;
    if (backendOnline === false) {
      showError('InsightAI API is offline. Start the backend server on http://localhost:8000 and try again.');
      return;
    }

    setQueryHistory((prev) => [...prev, { id: nextId(), role: 'user', text: submittedQuery }]);
    setQuery('');
    setIsLoading(true);
    setError(null);

    for (const step of ['Analyzing dataset...', 'Generating SQL...', 'Ranking results...', 'Preparing explanation...']) {
      setAnalysisLoadingStep(step);
      await new Promise((resolve) => setTimeout(resolve, 320));
    }

    try {
      const response = await fetch(`${API_BASE}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: submittedQuery, target_table: activeTable })
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || 'Failed to fetch data');
      }

      const data = await response.json();
      setBackendOnline(true);
      const assistantMessage: AssistantMessage = {
        id: nextId(),
        role: 'assistant',
        text: data.narrative || 'InsightAI completed the analysis.',
        query: submittedQuery,
        data: data.data || [],
        chartType: data.chart_type,
        chartTitle: data.chart_title,
        analysis: data.analysis,
        keyFinding: data.key_finding,
        queryMetrics: data.query_metrics || [],
        observations: data.observations || [],
        sqlQuery: data.sql_query,
        pipeline: data.pipeline || [],
        highlight: data.highlight,
        whyContext: data.why_context,
        whyAnalysis: null,
        whyLoading: false
      };
      setQueryHistory((prev) => [...prev, assistantMessage]);
    } catch (err: any) {
      console.error(err);
      const message = err?.message?.includes('Failed to fetch')
        ? 'InsightAI API is unreachable at http://localhost:8000. Make sure the FastAPI backend is running.'
        : err?.message || 'An error occurred while generating insights.';
      setBackendOnline(false);
      showError(message);
      setQueryHistory((prev) => [
        ...prev,
        {
          id: nextId(),
          role: 'assistant',
          text: message,
          query: submittedQuery
        }
      ]);
    } finally {
      setAnalysisLoadingStep(null);
      setIsLoading(false);
    }
  };

  const handleExplain = (chartTitle: string) => {
    const prompt = `Explain the reasoning behind "${chartTitle}"`;
    setQuery(prompt);
    handleSubmit(undefined, prompt);
  };

  const handleCopySql = async (messageId: number, sql: string) => {
    try {
      await navigator.clipboard.writeText(sql);
      setCopiedSqlId(messageId);
      window.setTimeout(() => setCopiedSqlId((current) => (current === messageId ? null : current)), 1400);
    } catch (err) {
      console.error(err);
      showError('Unable to copy SQL.');
    }
  };

  const handleAskWhy = async (messageId: number) => {
    const message = queryHistory.find((item): item is AssistantMessage => item.role === 'assistant' && item.id === messageId);
    if (!message || !message.whyContext?.available || !activeTable) return;

    setQueryHistory((prev) =>
      prev.map((item) => item.role === 'assistant' && item.id === messageId ? { ...item, whyLoading: true } : item)
    );

    try {
      const response = await fetch(`${API_BASE}/query/why`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: message.query,
          target_table: activeTable,
          focus_dimension: message.whyContext.focus_dimension,
          focus_value: message.whyContext.focus_value,
          metric_hint: message.whyContext.metric_hint
        })
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || 'Unable to explain this result');
      }

      const whyAnalysis = await response.json();
      setQueryHistory((prev) =>
        prev.map((item) => item.role === 'assistant' && item.id === messageId ? { ...item, whyAnalysis, whyLoading: false } : item)
      );
    } catch (err: any) {
      console.error(err);
      showError(err.message || 'Unable to generate a deeper explanation.');
      setQueryHistory((prev) =>
        prev.map((item) => item.role === 'assistant' && item.id === messageId ? { ...item, whyLoading: false } : item)
      );
    }
  };

  const applyFilter = async (column: string, value: string) => {
    if (!activeTable) return;
    const newFilters = { ...activeFilters };
    if (!value) delete newFilters[column];
    else newFilters[column] = value;

    setActiveFilters(newFilters);
    setIsLoading(true);

    try {
      const response = await fetch(`${API_BASE}/filter`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_table: activeTable, filters: newFilters })
      });
      if (!response.ok) throw new Error('Filter fetch failed');
      const data = await response.json();
      setBackendOnline(true);
      setKpis(data.kpis || []);
      setAiInsights(data.insights || []);
      setAutoInsights(data.auto_insights || []);
    } catch (err) {
      console.error(err);
      showError('Failed to apply filter.');
    } finally {
      setIsLoading(false);
    }
  };

  const metricsPanel = activeAssistant?.queryMetrics?.length ? activeAssistant.queryMetrics : kpis.slice(0, 3);
  const observationsPanel = activeAssistant?.observations?.length ? activeAssistant.observations : aiInsights;

  return (
    <div className="flex min-h-screen flex-col overflow-hidden bg-slate-950 font-sans text-slate-100 selection:bg-teal-500/30">
      <nav className="shrink-0 border-b border-slate-800 bg-slate-950/80 px-6 py-4 backdrop-blur-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-500">
              <Sparkles className="h-5 w-5 text-slate-950" />
            </div>
            <div className="flex flex-col">
              <span className="text-xl font-bold tracking-tight text-white">InsightAI</span>
              <span className="text-xs font-medium tracking-wide text-teal-400">Business Intelligence Core</span>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-400">
              <div className={`h-2 w-2 rounded-full ${backendOnline === false ? 'bg-rose-500' : backendOnline === true ? 'animate-pulse bg-green-500' : 'bg-amber-400'}`} />
              {backendOnline === false ? 'API Offline' : backendOnline === true ? 'System Online' : 'Checking API'}
            </div>
            <button className="rounded-full p-2 text-slate-400 transition hover:bg-slate-800 hover:text-white">
              <Settings className="h-5 w-5" />
            </button>
            <div className="rounded-full bg-gradient-to-tr from-teal-500 to-cyan-400 p-0.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-900">
                <User className="h-5 w-5 text-teal-400" />
              </div>
            </div>
          </div>
        </div>
      </nav>

      <main className="relative flex flex-1 overflow-hidden">
        <aside className="hidden w-80 flex-col gap-4 overflow-y-auto border-r border-slate-800 bg-slate-950/50 p-4 xl:flex">
          <h3 className="pl-2 text-xs font-bold uppercase tracking-widest text-slate-500">Data Inventory</h3>
          {activeTable ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4 shadow-lg">
              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-teal-500/10 p-2">
                  <Database className="h-5 w-5 text-teal-500" />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-white">{activeTable}</p>
                  <p className="text-[10px] text-slate-500">Active data source</p>
                </div>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-center text-[10px] font-bold">
                <div className="rounded-xl border border-slate-800 bg-slate-950 p-3">
                  <p className="text-blue-400">{targetTableRows?.toLocaleString()}</p>
                  <p className="uppercase text-slate-600">Rows</p>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950 p-3">
                  <p className="text-purple-400">{targetTableCols}</p>
                  <p className="uppercase text-slate-600">Columns</p>
                </div>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/50 p-6 text-center">
              <Database className="mx-auto mb-2 h-8 w-8 text-slate-700" />
              <p className="text-xs text-slate-500">No active dataset</p>
            </div>
          )}

          <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
            <div className="mb-3 flex items-center justify-between">
              <h4 className="text-xs font-bold text-teal-400">Add New Data</h4>
              <Upload className="h-3.5 w-3.5 text-slate-500" />
            </div>
            <p className="mb-4 text-[10px] leading-relaxed text-slate-400">Expand your analysis by uploading another CSV file.</p>
            <input type="file" accept=".csv" className="hidden" ref={secondaryFileInputRef} onChange={handleFileUpload} />
            <button type="button" onClick={() => secondaryFileInputRef.current?.click()} disabled={isUploading} className="w-full rounded-xl border border-slate-700 bg-slate-800 py-2.5 text-[11px] font-bold text-white transition hover:bg-slate-700 disabled:opacity-50">
              {isUploading ? 'Uploading...' : 'Upload CSV'}
            </button>
          </div>
        </aside>

        <section className="relative flex flex-1 flex-col bg-slate-900/20">
          <div className="flex-1 overflow-y-auto p-6">
            {!activeTable ? (
              <div className="mx-auto flex h-full max-w-lg flex-col items-center justify-center text-center">
                <div className="mb-6 flex h-20 w-20 items-center justify-center rounded-full bg-teal-500/10 shadow-lg">
                  <BarChart2 className="h-10 w-10 text-teal-400" />
                </div>
                <h2 className="mb-4 text-3xl font-bold tracking-tight text-white">Welcome to InsightAI</h2>
                <p className="mb-8 leading-relaxed text-slate-400">Upload a dataset to trigger automated insights, then ask natural-language questions and get analyst-style answers.</p>
                <input type="file" accept=".csv" className="hidden" ref={fileInputRef} onChange={handleFileUpload} />
                <button type="button" onClick={() => fileInputRef.current?.click()} disabled={isUploading} className="rounded-full bg-teal-500 px-8 py-4 font-bold text-slate-950 transition hover:bg-teal-400 disabled:opacity-50">
                  {isUploading ? 'Initializing...' : 'Initialize Analysis Engine'}
                </button>
              </div>
            ) : (
              <div className="mx-auto flex max-w-5xl flex-col gap-8 pb-32">
                {queryHistory.length === 0 && autoInsights.length > 0 && (
                  <div className="space-y-8">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="rounded-xl bg-teal-500/20 p-2">
                          <Sparkles className="h-6 w-6 text-teal-400" />
                        </div>
                        <div>
                          <h2 className="text-2xl font-bold tracking-tight text-white">Auto Insights</h2>
                          <p className="text-xs text-slate-500">Immediate patterns surfaced from your uploaded dataset.</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 rounded-full border border-slate-700 bg-slate-800/50 px-3 py-1.5 text-[10px] font-bold uppercase tracking-widest text-teal-400">
                        <Activity className="h-3 w-3" />
                        Dynamic Discovery
                      </div>
                    </div>
                    <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
                      {autoInsights.map((insight, index) => (
                        <div key={index} className="flex flex-col gap-4 rounded-3xl border border-slate-800 bg-slate-900 p-5 shadow-xl transition hover:-translate-y-1 hover:border-teal-500/30">
                          <div className="flex items-start gap-3">
                            <div className="mt-0.5 h-5 w-5 rounded-full bg-teal-500/10 shrink-0" />
                            <p className="text-sm font-medium leading-relaxed text-slate-200">{insight.text}</p>
                          </div>
                          {insight.chart && (
                            <div className="mt-auto h-36">
                              <DynamicChart data={insight.chart.data} chartType={insight.chart.type} title={insight.chart.title} highlightHighest={false} />
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {queryHistory.map((message) => (
                  <div key={message.id} className={`flex flex-col gap-4 ${message.role === 'user' ? 'items-end' : 'items-start'}`}>
                    {message.role === 'user' ? (
                      <div className="max-w-[80%] rounded-2xl rounded-tr-sm bg-teal-600 px-5 py-3 text-sm font-medium leading-relaxed text-white shadow-xl">{message.text}</div>
                    ) : (
                      <div className="w-full space-y-5">
                        <div className="ml-1 flex items-center gap-3 opacity-80">
                          <span className="text-[10px] font-black uppercase tracking-[0.24em] text-teal-400">InsightAI Analysis</span>
                          <div className="h-px flex-1 bg-slate-800" />
                        </div>
                        <div className="flex items-start gap-3">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-slate-800 bg-slate-900">
                            <Sparkles className="h-4 w-4 text-teal-400" />
                          </div>
                          <div className="rounded-3xl rounded-tl-sm border border-slate-800 bg-slate-900/70 px-5 py-4 text-sm leading-relaxed text-slate-300 shadow-xl">
                            {message.text}
                          </div>
                        </div>

                        {message.analysis && (
                          <div className="ml-11 rounded-3xl border border-slate-800 bg-slate-900/90 p-6 shadow-2xl">
                            <div className="mb-5 flex items-center justify-between">
                              <div>
                                <p className="text-[10px] font-black uppercase tracking-[0.24em] text-teal-400">InsightAI Analysis</p>
                                <h3 className="mt-2 text-lg font-bold text-white">Structured reasoning for this answer</h3>
                              </div>
                              <div className="rounded-2xl border border-teal-500/20 bg-teal-500/10 px-3 py-2 text-[10px] font-bold uppercase tracking-[0.18em] text-teal-300">
                                Analyst Mode
                              </div>
                            </div>
                            <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
                              <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
                                <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">Query</p>
                                <p className="mt-3 text-sm font-medium leading-relaxed text-slate-200">{message.analysis.query}</p>
                              </div>
                              <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
                                <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">Result</p>
                                <p className="mt-3 text-sm font-medium leading-relaxed text-white">{message.analysis.result}</p>
                              </div>
                            </div>
                            <div className="mt-5 rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
                              <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">Analysis Steps</p>
                              <div className="mt-4 space-y-3">
                                {message.analysis.steps.map((step, index) => (
                                  <div key={index} className="flex gap-3 text-sm text-slate-300">
                                    <div className="mt-1.5 h-2 w-2 rounded-full bg-teal-400 shrink-0" />
                                    <span>{step}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          </div>
                        )}

                        {message.keyFinding && (
                          <div className="ml-11 rounded-3xl border border-teal-500/20 bg-gradient-to-br from-teal-500/12 via-slate-900 to-slate-900 p-6 shadow-2xl shadow-teal-500/10">
                            <div className="flex items-center justify-between">
                              <div>
                                <p className="text-[10px] font-black uppercase tracking-[0.24em] text-teal-400">{message.keyFinding.title}</p>
                                <h3 className="mt-2 text-2xl font-bold text-white">Decision-ready summary</h3>
                              </div>
                              <TrendingUp className="h-5 w-5 text-teal-300" />
                            </div>
                            <div className="mt-6 grid gap-4 md:grid-cols-2">
                              <div className="rounded-2xl border border-slate-800 bg-slate-950/80 p-5">
                                <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">{message.keyFinding.subject_label}</p>
                                <p className="mt-3 text-3xl font-black tracking-tight text-white">{message.keyFinding.subject_value}</p>
                              </div>
                              <div className="rounded-2xl border border-slate-800 bg-slate-950/80 p-5">
                                <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">{message.keyFinding.metric_label}</p>
                                <p className="mt-3 text-3xl font-black tracking-tight text-white">{message.keyFinding.metric_value}</p>
                              </div>
                            </div>
                            <div className="mt-4 rounded-2xl border border-slate-800 bg-slate-950/80 p-5">
                              <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">Context</p>
                              <p className="mt-3 text-sm leading-relaxed text-slate-300">{message.keyFinding.context}</p>
                            </div>
                            <div className="mt-5 flex justify-end">
                              <button type="button" onClick={() => handleAskWhy(message.id)} disabled={!message.whyContext?.available || message.whyLoading} className="inline-flex items-center gap-2 rounded-2xl border border-teal-500/30 bg-teal-500 px-4 py-3 text-sm font-bold text-slate-950 transition hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-50">
                                {message.whyLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <HelpCircle className="h-4 w-4" />}
                                Ask Why
                              </button>
                            </div>
                          </div>
                        )}

                        {message.whyAnalysis && (
                          <div className="ml-11 rounded-3xl border border-cyan-500/20 bg-slate-900/90 p-6 shadow-2xl">
                            <div className="flex items-center justify-between">
                              <div>
                                <p className="text-[10px] font-black uppercase tracking-[0.24em] text-cyan-400">Ask Why</p>
                                <h3 className="mt-2 text-xl font-bold text-white">{message.whyAnalysis.headline}</h3>
                              </div>
                              <div className="rounded-2xl border border-cyan-500/20 bg-cyan-500/10 px-3 py-2 text-[10px] font-bold uppercase tracking-[0.18em] text-cyan-300">Deeper Analysis</div>
                            </div>
                            <div className="mt-5 grid gap-3 md:grid-cols-3">
                              {message.whyAnalysis.metrics.map((metric, index) => (
                                <div key={index} className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4">
                                  <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">{metric.title}</p>
                                  <p className="mt-3 text-2xl font-bold text-white">{metric.value}</p>
                                  <p className="mt-2 text-xs leading-relaxed text-slate-400">{metric.subtext}</p>
                                </div>
                              ))}
                            </div>
                            <div className="mt-5 rounded-2xl border border-slate-800 bg-slate-950/70 p-5">
                              <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">Why This Result Leads</p>
                              <div className="mt-4 space-y-3">
                                {message.whyAnalysis.explanation.map((line, index) => (
                                  <div key={index} className="flex gap-3 text-sm text-slate-300">
                                    <div className="mt-1.5 h-2 w-2 rounded-full bg-cyan-400 shrink-0" />
                                    <span>{line}</span>
                                  </div>
                                ))}
                              </div>
                            </div>
                            <div className="mt-5 grid gap-4 xl:grid-cols-2">
                              {message.whyAnalysis.charts.map((chart, index) => (
                                <div key={index} className="rounded-3xl border border-slate-800 bg-slate-950/70 p-4">
                                  <div className="mb-4 flex items-center gap-2">
                                    <BarChart2 className="h-4 w-4 text-cyan-400" />
                                    <span className="text-xs font-bold uppercase tracking-[0.18em] text-slate-300">{chart.title}</span>
                                  </div>
                                  <div className="h-72">
                                    <DynamicChart data={chart.data} chartType={chart.chart_type} title={chart.title} highlightHighest />
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                        {message.data && message.data.length > 0 && (
                          <div className="ml-11 overflow-hidden rounded-3xl border border-slate-800 bg-slate-900 shadow-2xl">
                            <div className="flex items-center justify-between border-b border-slate-800 bg-slate-950/50 px-5 py-4">
                              <div className="flex items-center gap-2">
                                <BarChart2 className="h-4 w-4 text-teal-400" />
                                <span className="text-xs font-bold uppercase tracking-[0.18em] text-slate-300">{message.chartTitle || 'Analysis Visualization'}</span>
                              </div>
                              <div className="flex items-center gap-2">
                                <button type="button" onClick={() => handleExplain(message.chartTitle || 'this chart')} className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-[11px] font-bold text-slate-400 transition hover:bg-slate-800 hover:text-white">
                                  <HelpCircle className="h-3.5 w-3.5" />
                                  Explain
                                </button>
                                <button type="button" onClick={() => downloadRows(message.data || [], `insightai-query-${message.id}.csv`)} className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-[11px] font-bold text-slate-400 transition hover:bg-slate-800 hover:text-white">
                                  <Download className="h-3.5 w-3.5" />
                                  Download
                                </button>
                                <button type="button" className="rounded-xl p-2 text-slate-400 transition hover:bg-slate-800 hover:text-white">
                                  <Maximize2 className="h-4 w-4" />
                                </button>
                              </div>
                            </div>
                            <div className="h-[380px] p-6">
                              <DynamicChart data={message.data} chartType={message.chartType || 'bar'} title={message.chartTitle} highlightHighest highlightLabel={message.highlight?.label || undefined} highlightMetricLabel={message.highlight?.metric_label || undefined} highlightMetricValue={message.highlight?.metric_value || undefined} />
                            </div>
                          </div>
                        )}

                        {message.sqlQuery && (
                          <div className="ml-11 rounded-3xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
                            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                              <div>
                                <p className="text-[10px] font-black uppercase tracking-[0.24em] text-slate-500">{message.sqlQuery.title}</p>
                                <h3 className="mt-2 text-lg font-bold text-white">Generated SQL Query</h3>
                                <p className="mt-1 text-xs text-slate-500">{message.sqlQuery.label}</p>
                              </div>
                              <div className="flex items-center gap-2">
                                <button type="button" onClick={() => handleCopySql(message.id, message.sqlQuery?.query || '')} className="inline-flex items-center gap-2 rounded-2xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm font-bold text-slate-200 transition hover:border-teal-500/40 hover:text-white">
                                  {copiedSqlId === message.id ? <Check className="h-4 w-4 text-teal-400" /> : <Copy className="h-4 w-4" />}
                                  {copiedSqlId === message.id ? 'Copied' : 'Copy SQL'}
                                </button>
                                <button type="button" onClick={() => setSqlOpen((prev) => ({ ...prev, [message.id]: !prev[message.id] }))} className="inline-flex items-center gap-2 rounded-2xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm font-bold text-slate-200 transition hover:border-cyan-500/40 hover:text-white">
                                  <Code2 className="h-4 w-4" />
                                  Explain Query
                                </button>
                              </div>
                            </div>
                            <div className="mt-5 rounded-2xl border border-slate-800 bg-slate-950/80 p-4">
                              <pre className="whitespace-pre-wrap break-words text-sm leading-relaxed text-cyan-200"><code>{message.sqlQuery.query}</code></pre>
                            </div>
                            {message.sqlQuery.execution_note && <p className="mt-3 text-xs text-slate-500">{message.sqlQuery.execution_note}</p>}
                            {sqlOpen[message.id] && message.sqlQuery.explanation.length > 0 && (
                              <div className="mt-5 rounded-2xl border border-slate-800 bg-slate-950/70 p-4">
                                <p className="text-[10px] font-black uppercase tracking-[0.18em] text-slate-500">What This Query Does</p>
                                <div className="mt-4 space-y-3">
                                  {message.sqlQuery.explanation.map((line, index) => (
                                    <div key={index} className="flex gap-3 text-sm text-slate-300">
                                      <div className="mt-1.5 h-2 w-2 rounded-full bg-cyan-400 shrink-0" />
                                      <span>{line}</span>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        )}

                        {message.pipeline && message.pipeline.length > 0 && (
                          <div className="ml-11 rounded-3xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
                            <div className="flex items-center gap-2">
                              <Workflow className="h-4 w-4 text-teal-400" />
                              <div>
                                <p className="text-[10px] font-black uppercase tracking-[0.24em] text-slate-500">Query Pipeline</p>
                                <h3 className="mt-1 text-lg font-bold text-white">How InsightAI produced this result</h3>
                              </div>
                            </div>
                            <div className="mt-5 space-y-3">
                              {message.pipeline.map((step, index) => (
                                <div key={index} className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4">
                                  <p className="text-[10px] font-black uppercase tracking-[0.18em] text-teal-400">{step.label}</p>
                                  <p className="mt-2 text-sm leading-relaxed text-slate-300">{step.detail}</p>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}

                {isLoading && (
                  <div className="flex items-start gap-3">
                    <div className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-700 bg-slate-800">
                      <RefreshCw className="h-4 w-4 animate-spin text-slate-500" />
                    </div>
                    <div className="flex items-center gap-4 rounded-3xl rounded-tl-sm border border-slate-700/60 bg-slate-800/80 px-6 py-4 text-xs text-slate-300 shadow-2xl">
                      <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-teal-500/20">
                        <RefreshCw className="h-4 w-4 animate-spin text-teal-400" />
                      </div>
                      <div className="flex flex-col gap-1">
                        <span className="font-bold text-teal-100">{analysisLoadingStep}</span>
                        <span className="text-[10px] font-medium tracking-wide text-slate-500">Building the analysis story and transparency cards...</span>
                      </div>
                    </div>
                  </div>
                )}

                <div ref={chatEndRef} />
              </div>
            )}
          </div>
          {activeTable && (
            <div className="bg-gradient-to-t from-slate-950 via-slate-950/90 to-transparent p-6">
              <div className="mx-auto max-w-5xl">
                {Object.keys(uniqueValues).length > 0 && (
                  <div className="mb-4">
                    <button type="button" onClick={() => setIsFiltersOpen((prev) => !prev)} className="flex items-center gap-2 text-[10px] font-black uppercase tracking-[0.24em] text-slate-500 transition hover:text-teal-400">
                      <Filter className="h-3 w-3" />
                      Filters
                      <ChevronDown className={`h-3 w-3 transition ${isFiltersOpen ? 'rotate-180' : ''}`} />
                    </button>
                    {isFiltersOpen && (
                      <div className="mt-4 grid gap-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 md:grid-cols-4">
                        {Object.entries(uniqueValues).slice(0, 8).map(([column, values]) => (
                          <div key={column} className="flex flex-col gap-1.5">
                            <label className="px-1 text-[9px] font-bold uppercase text-slate-500">{column.replace(/_/g, ' ')}</label>
                            <div className="relative">
                              <select value={activeFilters[column] || ''} onChange={(event) => applyFilter(column, event.target.value)} className="w-full appearance-none rounded-lg border border-slate-800 bg-slate-900/80 px-3 py-2 pr-8 text-[10px] text-slate-300 focus:border-teal-500 focus:outline-none">
                                <option value="">All</option>
                                {values.slice(0, 10).map((value) => <option key={value} value={value}>{value}</option>)}
                              </select>
                              <ChevronDown className="pointer-events-none absolute right-2 top-1/2 h-3 w-3 -translate-y-1/2 text-slate-600" />
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                <div className="relative group">
                  <div className="absolute -inset-1 rounded-[2rem] bg-gradient-to-r from-teal-500/20 to-cyan-500/20 blur-xl opacity-0 transition duration-1000 group-focus-within:opacity-100" />
                  <form onSubmit={handleSubmit} className="relative flex items-center overflow-hidden rounded-3xl border border-slate-800 bg-slate-900 shadow-2xl transition focus-within:border-teal-500/50">
                    <button type="button" className="px-6 py-6 text-slate-500 transition hover:text-teal-400">
                      <Mic className="h-6 w-6" />
                    </button>
                    <input type="text" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Ask for best performers, comparisons, trends, or why a result leads..." className="flex-1 bg-transparent py-6 text-base font-medium text-white placeholder:text-slate-600 focus:outline-none" />
                    <div className="flex items-center gap-3 px-4 py-4">
                      <button type="submit" disabled={isLoading || !query.trim() || backendOnline === false} className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-teal-500 to-cyan-500 px-6 py-3 text-sm font-bold text-slate-950 shadow-lg shadow-teal-500/10 transition hover:from-teal-400 hover:to-cyan-400 disabled:cursor-not-allowed disabled:opacity-30">
                        <span className="hidden sm:inline">Analyze</span>
                        <Send className="h-4 w-4" />
                      </button>
                    </div>
                  </form>
                </div>

                <div className="mt-3 flex gap-2 overflow-x-auto px-2 pb-2">
                  {['Best video in each category', 'Top performing category', 'Video engagement comparison across categories', 'Why is the leading category ahead?'].map((suggestion) => (
                    <button key={suggestion} type="button" onClick={() => { setQuery(suggestion); handleSubmit(undefined, suggestion); }} className="shrink-0 rounded-full border border-teal-500/20 bg-teal-500/5 px-4 py-2 text-[10px] font-bold text-teal-400 transition hover:border-teal-500/40 hover:bg-teal-500/10">
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>

        <aside className="hidden w-80 flex-col gap-6 overflow-y-auto border-l border-slate-800 bg-slate-950/50 p-4 2xl:flex">
          <div className="flex flex-col gap-4">
            <h3 className="pl-2 text-xs font-bold uppercase tracking-widest text-slate-500">{activeAssistant?.queryMetrics?.length ? 'Query Metrics' : 'Real-time Metrics'}</h3>
            <div className="grid gap-3">
              {metricsPanel.map((metric, index) => (
                <div key={`${metric.title}-${index}`} className="rounded-2xl border border-slate-800 bg-slate-900 p-4 shadow-md">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{metric.title}</span>
                    <KpiIcon index={index} />
                  </div>
                  <div className="text-2xl font-bold text-white">{metric.value}</div>
                  <div className="mt-2 text-[11px] text-slate-500">{metric.subtext}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between pl-2">
              <h3 className="text-xs font-bold uppercase tracking-widest text-slate-500">AI Observations</h3>
              <Sparkles className="h-3.5 w-3.5 text-teal-400" />
            </div>
            <div className="rounded-3xl border border-slate-800 bg-slate-900 p-5 shadow-xl">
              {observationsPanel.length > 0 ? (
                <div className="space-y-4">
                  {observationsPanel.map((observation, index) => (
                    <div key={index} className="flex gap-3 border-b border-slate-800 pb-3 text-[12px] leading-relaxed text-slate-300 last:border-b-0 last:pb-0">
                      <div className="mt-1.5 h-1.5 w-1.5 rounded-full bg-teal-500 shrink-0" />
                      <span>{observation}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-[11px] italic text-slate-600">InsightAI is waiting for a query-specific result to summarize.</p>
              )}
            </div>
          </div>

          <div className="mt-auto rounded-2xl border border-teal-500/10 bg-gradient-to-br from-teal-500/5 to-cyan-500/5 p-4">
            <div className="mb-2 flex items-center gap-2">
              <HelpCircle className="h-4 w-4 text-teal-500" />
              <span className="text-xs font-bold text-white">Insight Tip</span>
            </div>
            <p className="text-[10px] leading-relaxed text-slate-400">Ask a follow-up like &quot;why does this lead?&quot; to trigger the deep-dive analysis workflow.</p>
          </div>
        </aside>
      </main>

      {error && (
        <div className="pointer-events-none fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-2xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200 shadow-xl">
          {error}
        </div>
      )}
    </div>
  );
}

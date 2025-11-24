import React, { useState, useEffect } from "react";
import ExportPDF from "../components/ExportPDF";
import DataTable from "../components/DataTable";
import TemplateManager from "../components/TemplateManager";
import SchedulerModal from "../components/SchedulerModal";
import InsightsCard from "../components/InsightsCard";
import { createTemplate } from "../api";

export default function ReportGenerator() {
  const [data, setData] = useState([]);
  const [jsonInput, setJsonInput] = useState("");
  const [error, setError] = useState("");
  const [dbName, setDbName] = useState("");
  const [tableName, setTableName] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [dateColumn, setDateColumn] = useState("");
  const [availableColumnsRemote, setAvailableColumnsRemote] = useState([]);
  const [timeGrain, setTimeGrain] = useState("");
  const [loading, setLoading] = useState(false);

  // Dynamic overrides state
  const [overrides, setOverrides] = useState({
    sections: []
  });

  const handleParse = () => {
    if (!jsonInput) {
      setData([]);
      setError("");
      return;
    }

    try {
      const parsed = JSON.parse(jsonInput);
      if (Array.isArray(parsed)) setData(parsed);
      else if (typeof parsed === "object") setData([parsed]);
      else throw new Error("JSON must be an object or an array of objects");
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };

  // Finalize preview mode
  const [finalizeMode, setFinalizeMode] = useState(false);
  const [analyzeLoading, setAnalyzeLoading] = useState(false);
  const [includeFullSample, setIncludeFullSample] = useState(false);
  const [showScheduler, setShowScheduler] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState(null);

  // Custom metric builder state
  const [customMetrics, setCustomMetrics] = useState([]);
  const [newMetricColumn, setNewMetricColumn] = useState("");
  const [newMetricAgg, setNewMetricAgg] = useState("avg");
  const [newMetricName, setNewMetricName] = useState("");
  const [newMetricPercentile, setNewMetricPercentile] = useState(90);

  const availableColumns = data && data.length > 0 ? Object.keys(data[0]) : [];

  const computeCustom = (metric) => {
    if (!data || data.length === 0) return null;
    const col = metric.column;
    const values = data.map(r => Number(r[col])).filter(v => !isNaN(v));
    if (values.length === 0) return null;
    if (metric.agg === 'sum') return values.reduce((a, b) => a + b, 0);
    if (metric.agg === 'avg') return values.reduce((a, b) => a + b, 0) / values.length;
    if (metric.agg === 'min') return Math.min(...values);
    if (metric.agg === 'max') return Math.max(...values);
    if (metric.agg === 'count') return values.length;
    if (metric.agg === 'percentile') {
      const p = Number(metric.percentile) / 100;
      values.sort((a, b) => a - b);
      const idx = Math.max(0, Math.min(values.length - 1, Math.floor(p * (values.length - 1))));
      return values[idx];
    }
    return null;
  }

  const addCustomMetric = () => {
    if (!newMetricName || !newMetricColumn) return setError('Provide name and column');
    const m = { name: newMetricName, column: newMetricColumn, agg: newMetricAgg, percentile: newMetricPercentile };
    setCustomMetrics(prev => [...prev, m]);
    setNewMetricName(''); setNewMetricColumn(''); setNewMetricAgg('avg'); setNewMetricPercentile(90);
  }

  const handleSaveTemplate = async () => {
    const name = window.prompt('Template name');
    if (!name) return;
    const body = {
      name,
      description: 'Saved from UI',
      ...overrides,
    };
    try {
      await createTemplate(body);
      alert('Template saved');
    } catch (e) {
      console.error(e);
      alert('Failed to save template');
    }
  }

  // Helper to update a specific section
  const updateSection = (index, key, value) => {
    const newSections = [...(overrides.sections || [])];
    newSections[index] = { ...newSections[index], [key]: value };
    setOverrides({ ...overrides, sections: newSections });
  };

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <h2 className="text-2xl font-semibold mb-6 text-white">Report Generator</h2>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: JSON input and DB fetch */}
        <div className="col-span-1 space-y-6">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
            <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
              <span className="w-2 h-6 bg-primary-500 rounded-full"></span>
              Data Source
            </h3>

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-slate-400 mb-2">Load from DB</label>
                <input placeholder="database" value={dbName} onChange={(e) => setDbName(e.target.value)} className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 mb-2 focus:ring-2 focus:ring-primary-500 outline-none" />
                <input placeholder="table" value={tableName} onChange={(e) => setTableName(e.target.value)} className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 mb-2 focus:ring-2 focus:ring-primary-500 outline-none" />
                <div className="flex gap-2">
                  <button
                    className="flex-1 px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg font-medium transition-colors disabled:opacity-50"
                    onClick={async () => {
                      if (!dbName || !tableName) {
                        setError("Provide both database and table names");
                        return;
                      }
                      setLoading(true);
                      setError("");
                      try {
                        // fetch available columns for dropdown
                        try {
                          const colRes = await fetch(`/api/columns/${encodeURIComponent(dbName)}/${encodeURIComponent(tableName)}`);
                          if (colRes.ok) {
                            const cj = await colRes.json();
                            setAvailableColumnsRemote(cj.columns || []);
                          }
                        } catch { /* ignore */ }

                        // Build query params with optional date filters
                        const params = new URLSearchParams();
                        params.set('db', dbName);
                        params.set('table', tableName);
                        if (startDate) params.set('start_date', startDate);
                        if (endDate) params.set('end_date', endDate);
                        if (dateColumn) params.set('date_column', dateColumn);
                        if (timeGrain) params.set('time_grain', timeGrain);

                        const res = await fetch(`/api/fetch-table?${params.toString()}`);
                        const contentType = res.headers.get("content-type") || "";
                        if (!res.ok) {
                          // try to parse JSON error, otherwise show text/html
                          if (contentType.includes("application/json")) {
                            const j = await res.json();
                            setError(j.message || j.error || `Server responded with ${res.status}`);
                          } else {
                            const txt = await res.text();
                            setError(txt ? txt.substring(0, 1000) : `Server responded with ${res.status}`);
                          }
                        } else {
                          if (contentType.includes("application/json")) {
                            const j = await res.json();
                            if (j.status === "success") {
                              setData(j.data || []);
                              setJsonInput("");
                            } else {
                              setError(j.message || "Failed to fetch table");
                            }
                          } else {
                            // server returned HTML (likely an error page); show first chunk
                            const txt = await res.text();
                            // strip tags for readability
                            const stripped = txt.replace(/<[^>]*>/g, " ").slice(0, 2000);
                            setError(`Unexpected response (not JSON): ${stripped}`);
                          }
                        }
                      } catch (err) {
                        setError(String(err));
                      } finally {
                        setLoading(false);
                      }
                    }}
                    disabled={loading}
                  >
                    {loading ? "Loading..." : "Load Table"}
                  </button>
                  <button className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg transition-colors" onClick={() => { setDbName(""); setTableName(""); setData([]); setError(""); }}>Clear</button>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-400 mb-2">Date filters (optional)</label>
                <div className="grid grid-cols-2 gap-2">
                  <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="bg-slate-800 border border-slate-700 text-white rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none" />
                  <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="bg-slate-800 border border-slate-700 text-white rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none" />
                  <select value={dateColumn} onChange={(e) => setDateColumn(e.target.value)} className="bg-slate-800 border border-slate-700 text-white rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none">
                    <option value="">Auto-detect date column</option>
                    {availableColumnsRemote.map(c => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <select value={timeGrain} onChange={(e) => setTimeGrain(e.target.value)} className="bg-slate-800 border border-slate-700 text-white rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none">
                    <option value="">No aggregation</option>
                    <option value="hour">Hour</option>
                    <option value="day">Day</option>
                    <option value="month">Month</option>
                  </select>
                </div>
              </div>

              {/* JSON input */}
              <div>
                <label className="block text-sm font-medium text-slate-400 mb-2">Optional JSON data (array of objects):</label>
                <textarea
                  rows={6}
                  className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-primary-500 outline-none font-mono text-sm"
                  value={jsonInput}
                  onChange={(e) => setJsonInput(e.target.value)}
                  placeholder='[ {"col1": "val1", "col2": 2 }, {"col1": "val2"} ]'
                />
                <div className="flex gap-2 mt-2">
                  <button className="flex-1 px-4 py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-lg font-medium transition-colors" onClick={handleParse}>Parse JSON</button>
                  <button className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg transition-colors" onClick={() => { setJsonInput(""); setData([]); setError(""); }}>Clear</button>
                </div>
              </div>
            </div>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
            <h4 className="font-semibold text-white mb-4">Custom Metric Builder</h4>
            <div className="space-y-3">
              <input placeholder="Metric name" value={newMetricName} onChange={(e) => setNewMetricName(e.target.value)} className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none" />
              <div className="grid grid-cols-2 gap-2">
                <select value={newMetricColumn} onChange={(e) => setNewMetricColumn(e.target.value)} className="bg-slate-800 border border-slate-700 text-white rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none">
                  <option value="">Select column</option>
                  {availableColumns.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
                <select value={newMetricAgg} onChange={(e) => setNewMetricAgg(e.target.value)} className="bg-slate-800 border border-slate-700 text-white rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none">
                  <option value="sum">Sum</option>
                  <option value="avg">Average</option>
                  <option value="min">Min</option>
                  <option value="max">Max</option>
                  <option value="count">Count</option>
                  <option value="percentile">Percentile</option>
                </select>
              </div>
              <input type="number" value={newMetricPercentile} onChange={(e) => setNewMetricPercentile(Number(e.target.value))} className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none" placeholder="Percentile (e.g. 90)" />

              <div className="flex gap-2 pt-2">
                <button className="flex-1 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-sm font-medium transition-colors" onClick={addCustomMetric}>Add Metric</button>
                <button className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-sm transition-colors" onClick={() => { setCustomMetrics([]) }}>Clear</button>
              </div>
            </div>

            {customMetrics.length > 0 && (
              <div className="mt-4 pt-4 border-t border-slate-800">
                <h5 className="font-medium text-slate-400 text-sm mb-2">Custom Metrics</h5>
                <ul className="space-y-1">
                  {customMetrics.map((cm, i) => (
                    <li key={i} className="text-sm text-slate-300 flex justify-between">
                      <span>{cm.name}</span>
                      <span className="text-primary-400">{String(computeCustom(cm))}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {error && (
            <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-lg text-red-400 text-sm">
              {error}
            </div>
          )}
        </div>

        {/* Middle: Table preview */}
        <div className="col-span-1 lg:col-span-2 space-y-6">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
            <h3 className="font-semibold text-white mb-4">Preview</h3>
            <DataTable data={data} />
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
            <div className="mb-6">
              <h4 className="font-semibold text-white mb-4">AI Analysis</h4>
              <p className="text-slate-400 text-sm mb-4">
                Click "Analyze with AI" to generate a generic report structure based on your data.
              </p>
            </div>

            <div className="pt-4 border-t border-slate-800">
              <div className="flex flex-wrap gap-6 mb-4">
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="rounded border-slate-600 bg-slate-700 text-primary-500 focus:ring-primary-500/50" checked={finalizeMode} onChange={(e) => setFinalizeMode(e.target.checked)} />
                  <span className="text-slate-300">Finalize report (preview & generate PDF)</span>
                </label>

                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="rounded border-slate-600 bg-slate-700 text-primary-500 focus:ring-primary-500/50" checked={includeFullSample} onChange={(e) => setIncludeFullSample(e.target.checked)} />
                  <span className="text-slate-300 text-sm">Include full sample for AI (longer prompt)</span>
                </label>
              </div>

              <button className="px-4 py-2 bg-yellow-600 hover:bg-yellow-500 text-white rounded-lg font-medium transition-colors flex items-center gap-2" onClick={async () => {
                // Call AI analyze endpoint
                setAnalyzeLoading(true);
                setError("");
                try {
                  const payload = { data: null, include_full_sample: includeFullSample };
                  if (data && data.length > 0) payload.data = data;
                  if ((!payload.data || payload.data.length === 0) && dbName && tableName) {
                    payload.db = dbName; payload.table = tableName; payload.start_date = startDate || null; payload.end_date = endDate || null; payload.date_column = dateColumn || null;
                  }
                  const res = await fetch('/api/analyze-ai', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                  const contentType = res.headers.get('content-type') || '';
                  if (!res.ok) {
                    const txt = contentType.includes('application/json') ? (await res.json()).message : await res.text();
                    setError(String(txt));
                    setAnalyzeLoading(false);
                    return;
                  }
                  const j = await res.json();
                  if (j.status !== 'success') {
                    setError(j.message || 'AI analysis failed');
                    setAnalyzeLoading(false);
                    return;
                  }
                  const ao = j.overrides || {};
                  // merge returned overrides into current overrides
                  setOverrides(prev => ({ ...prev, ...ao }));
                  // switch to finalize preview so user can edit results
                  setFinalizeMode(true);
                } catch (err) { setError(String(err)); }
                finally { setAnalyzeLoading(false); }
              }} disabled={analyzeLoading}>
                {analyzeLoading ? (
                  <>
                    <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    Analyzing...
                  </>
                ) : 'Analyze with AI'}
              </button>

              {!finalizeMode && <div className="mt-4"><ExportPDF data={data} overrides={overrides} /></div>}

              {finalizeMode && (
                <div className="mt-6 p-6 bg-slate-800 rounded-xl border border-slate-700 animate-fade-in">
                  <h4 className="font-semibold text-white mb-4 flex items-center gap-2">
                    <span className="w-2 h-6 bg-green-500 rounded-full"></span>
                    Final Preview (Editable)
                  </h4>

                  {/* Dynamic Sections Rendering */}
                  {overrides.sections && overrides.sections.length > 0 ? (
                    <div className="space-y-6">
                      {overrides.sections.map((section, idx) => (
                        <div key={idx} className="bg-slate-900 p-4 rounded-lg border border-slate-700">
                          <div className="flex justify-between items-center mb-2">
                            <input
                              value={section.title}
                              onChange={(e) => updateSection(idx, 'title', e.target.value)}
                              className="bg-transparent text-white font-semibold border-b border-transparent focus:border-primary-500 outline-none"
                            />
                            <span className="text-xs text-slate-500 uppercase">{section.type}</span>
                          </div>

                          {section.type === 'text' && (
                            <textarea
                              rows={3}
                              className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-primary-500 outline-none"
                              value={section.content || ''}
                              onChange={(e) => updateSection(idx, 'content', e.target.value)}
                            />
                          )}

                          {section.type === 'list' && (
                            <textarea
                              rows={4}
                              className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-primary-500 outline-none"
                              value={(section.items || []).join('\n')}
                              onChange={(e) => updateSection(idx, 'items', e.target.value.split('\n'))}
                              placeholder="One item per line"
                            />
                          )}

                          {section.type === 'metrics' && (
                            <div className="grid grid-cols-2 gap-4">
                              {Object.entries(section.data || {}).map(([k, v]) => (
                                <div key={k} className="flex flex-col">
                                  <span className="text-xs text-slate-400">{k}</span>
                                  <input
                                    className="bg-slate-800 border border-slate-700 text-white rounded px-2 py-1 text-sm"
                                    value={typeof v === 'object' ? JSON.stringify(v) : v}
                                    onChange={(e) => {
                                      const newData = { ...section.data, [k]: e.target.value };
                                      updateSection(idx, 'data', newData);
                                    }}
                                  />
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="text-slate-400 italic">No sections generated. Click "Analyze with AI" to generate a report structure.</div>
                  )}

                  <div className="flex gap-3 mt-6">
                    <button className="flex-1 px-4 py-3 bg-green-600 hover:bg-green-500 text-white rounded-lg font-semibold shadow-lg shadow-green-500/20 transition-all" onClick={async () => {
                      // Post data + overrides + filters to /api/export-pdf and download blob
                      try {
                        const formData = new FormData();
                        formData.append('data', JSON.stringify(data || []));
                        formData.append('overrides', JSON.stringify(overrides));
                        formData.append('title', 'Generated Report');
                        if (dbName) formData.append('db', dbName);
                        if (tableName) formData.append('table', tableName);
                        if (startDate) formData.append('start_date', startDate);
                        if (endDate) formData.append('end_date', endDate);
                        if (dateColumn) formData.append('date_column', dateColumn);
                        if (timeGrain) formData.append('time_grain', timeGrain);
                        const res = await fetch('/api/export-pdf', { method: 'POST', body: formData });
                        const contentType = res.headers.get('content-type') || '';
                        if (!res.ok) {
                          const txt = contentType.includes('application/json') ? (await res.json()).message : await res.text();
                          setError(String(txt));
                          return;
                        }
                        const blob = await res.blob();
                        const url = window.URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = 'final_report.pdf';
                        document.body.appendChild(a);
                        a.click();
                        a.remove();
                      } catch (err) { setError(String(err)); }
                    }}>Generate PDF</button>
                    <button className="px-6 py-3 bg-slate-700 hover:bg-slate-600 text-white rounded-lg font-medium transition-colors" onClick={() => setFinalizeMode(false)}>Exit Preview</button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
      {showScheduler && (
        <SchedulerModal isOpen={showScheduler} onClose={() => setShowScheduler(false)} template={selectedTemplate} db={dbName} table={tableName} />
      )}
    </div>
  );
}

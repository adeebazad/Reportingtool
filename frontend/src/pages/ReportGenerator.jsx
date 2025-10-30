import React, { useState, useEffect } from "react";
import ExportPDF from "../components/ExportPDF";
import DataTable from "../components/DataTable";
import ExecutiveSummaryCard from "../components/ExecutiveSummaryCard";
import MetricsCard from "../components/MetricsCard";
import RecommendationsPanel from "../components/RecommendationsPanel";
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
  // computed metrics and overrides
  const computeMetrics = (rows) => {
    if (!rows || rows.length === 0) return {
      totalDevices: 0,
      activeDevices: 0,
      criticalAlerts: 0,
      warningAlerts: 0,
      avgBattery: null,
      dataAccuracy: 0,
    };
    const headers = Object.keys(rows[0]);
    const findKey = (cands) => headers.find(h => cands.some(c => h.toLowerCase().includes(c)))
    const deviceKey = findKey(["device", "device_id", "id"]) || null;
    const alertKey = findKey(["alert", "alert_status", "status"]) || null;
    const batteryKey = findKey(["battery"]) || null;

    const totalDevices = deviceKey ? new Set(rows.map(r => r[deviceKey])).size : rows.length;
    const activeDevices = totalDevices;
    const criticalAlerts = alertKey ? rows.filter(r => String(r[alertKey]).toLowerCase() === 'critical').length : 0;
    const warningAlerts = alertKey ? rows.filter(r => String(r[alertKey]).toLowerCase() === 'warning').length : 0;
    const batteries = batteryKey ? rows.map(r => Number(r[batteryKey])).filter(v => !isNaN(v)) : [];
    const avgBattery = batteries.length ? (batteries.reduce((a,b)=>a+b,0)/batteries.length) : null;
    const totalCells = rows.length * headers.length;
    const nonNull = rows.reduce((acc, r) => acc + headers.reduce((c, h) => c + (r[h] !== null && r[h] !== undefined && String(r[h]).trim() !== '' ? 1 : 0), 0), 0);
    const dataAccuracy = totalCells ? (nonNull/totalCells)*100 : 0;
    return { totalDevices, activeDevices, criticalAlerts, warningAlerts, avgBattery, dataAccuracy };
  }

  const metrics = computeMetrics(data);
  const [overrides, setOverrides] = useState({
    totalDevices: metrics.totalDevices,
    activeDevices: metrics.activeDevices,
    criticalAlerts: metrics.criticalAlerts,
    warningAlerts: metrics.warningAlerts,
    dataAccuracy: metrics.dataAccuracy,
    recommendations: ["Calibrate sensors regularly to maintain accuracy.", "Integrate alert notifications with the relevant incident management dashboard."]
  });

  // keep overrides in sync when metrics change
  useEffect(() => {
    setOverrides(prev => ({
      ...prev,
      totalDevices: metrics.totalDevices,
      activeDevices: metrics.activeDevices,
      criticalAlerts: metrics.criticalAlerts,
      warningAlerts: metrics.warningAlerts,
      dataAccuracy: metrics.dataAccuracy,
    }))
  }, [metrics.totalDevices, metrics.activeDevices, metrics.criticalAlerts, metrics.warningAlerts, metrics.dataAccuracy])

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
    if (metric.agg === 'sum') return values.reduce((a,b)=>a+b,0);
    if (metric.agg === 'avg') return values.reduce((a,b)=>a+b,0)/values.length;
    if (metric.agg === 'min') return Math.min(...values);
    if (metric.agg === 'max') return Math.max(...values);
    if (metric.agg === 'count') return values.length;
    if (metric.agg === 'percentile') {
      const p = Number(metric.percentile) / 100;
      values.sort((a,b)=>a-b);
      const idx = Math.max(0, Math.min(values.length-1, Math.floor(p*(values.length-1))));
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

  // Finalize preview mode
  const [finalizeMode, setFinalizeMode] = useState(false);
  const [analyzeLoading, setAnalyzeLoading] = useState(false);
  const [includeFullSample, setIncludeFullSample] = useState(false);
  const [showScheduler, setShowScheduler] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState(null);

  // Derived overrides including custom metrics
  const mergedOverrides = {
    ...overrides,
  };
  // compute custom metrics values
  customMetrics.forEach(cm => {
    const val = computeCustom(cm);
    mergedOverrides[cm.name] = val;
  });

  const handleSaveTemplate = async () => {
    const name = window.prompt('Template name');
    if (!name) return;
    const body = {
      name,
      description: 'Saved from UI',
      sections: [],
      ...mergedOverrides,
    };
    try {
      await createTemplate(body);
      alert('Template saved');
    } catch (e) {
      console.error(e);
      alert('Failed to save template');
    }
  }

  return (
    <div className="p-6">
      <h2 className="text-2xl font-semibold mb-4">Report Generator</h2>

      <div className="grid grid-cols-3 gap-6">
        {/* Left: JSON input and DB fetch */}
        <div className="col-span-1">
          <div className="mb-4">
            <label className="block font-medium mb-1">Load from DB</label>
            <input placeholder="database" value={dbName} onChange={(e) => setDbName(e.target.value)} className="w-full border p-2 rounded mb-2" />
            <input placeholder="table" value={tableName} onChange={(e) => setTableName(e.target.value)} className="w-full border p-2 rounded mb-2" />
            <div className="flex gap-2">
              <button
                className="px-3 py-2 bg-green-600 text-white rounded"
                onClick={async () => {
                  if (!dbName || !tableName) {
                    setError("Provide both database and table names");
                    return;
                  }
                  setLoading(true);
                  setError("");
                  try {
                    // fetch available columns for dropdown
                    try{
                      const colRes = await fetch(`/api/columns/${encodeURIComponent(dbName)}/${encodeURIComponent(tableName)}`);
                      if (colRes.ok) {
                        const cj = await colRes.json();
                        setAvailableColumnsRemote(cj.columns || []);
                      }
                    }catch{ /* ignore */ }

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
              <button className="px-3 py-2 bg-gray-200 rounded" onClick={() => { setDbName(""); setTableName(""); setData([]); setError(""); }}>Clear</button>
            </div>
          </div>

          <div className="mb-3">
            <label className="block font-medium mb-1">Date filters (optional)</label>
            <div className="grid grid-cols-2 gap-2">
              <input type="date" value={startDate} onChange={(e)=>setStartDate(e.target.value)} className="border p-2 rounded" />
              <input type="date" value={endDate} onChange={(e)=>setEndDate(e.target.value)} className="border p-2 rounded" />
              <select value={dateColumn} onChange={(e)=>setDateColumn(e.target.value)} className="border p-2 rounded">
                <option value="">Auto-detect date column</option>
                {availableColumnsRemote.map(c=> <option key={c} value={c}>{c}</option>)}
              </select>
              <select value={timeGrain} onChange={(e)=>setTimeGrain(e.target.value)} className="border p-2 rounded">
                <option value="">No aggregation</option>
                <option value="hour">Hour</option>
                <option value="day">Day</option>
                <option value="month">Month</option>
              </select>
            </div>
          </div>

          {/* JSON input */}
        
          <label className="block font-medium mb-2">Optional JSON data (array of objects):</label>
          <textarea
            rows={12}
            className="w-full border p-2 rounded"
            value={jsonInput}
            onChange={(e) => setJsonInput(e.target.value)}
            placeholder='[ {"col1": "val1", "col2": 2 }, {"col1": "val2"} ]'
          />
          <div className="mt-3 p-3 border rounded bg-white">
            <h4 className="font-semibold mb-2">Custom Metric Builder</h4>
            <div className="grid grid-cols-2 gap-2 mb-2">
              <input placeholder="Metric name" value={newMetricName} onChange={(e)=>setNewMetricName(e.target.value)} className="border p-2 rounded" />
              <select value={newMetricColumn} onChange={(e)=>setNewMetricColumn(e.target.value)} className="border p-2 rounded">
                <option value="">Select column</option>
                {availableColumns.map(c=> <option key={c} value={c}>{c}</option>)}
              </select>
              <select value={newMetricAgg} onChange={(e)=>setNewMetricAgg(e.target.value)} className="border p-2 rounded">
                <option value="sum">Sum</option>
                <option value="avg">Average</option>
                <option value="min">Min</option>
                <option value="max">Max</option>
                <option value="count">Count</option>
                <option value="percentile">Percentile</option>
              </select>
              <input type="number" value={newMetricPercentile} onChange={(e)=>setNewMetricPercentile(Number(e.target.value))} className="border p-2 rounded" />
            </div>
            <div className="flex gap-2">
              <button className="px-3 py-2 bg-indigo-600 text-white rounded" onClick={addCustomMetric}>Add Metric</button>
              <button className="px-3 py-2 bg-gray-200 rounded" onClick={()=>{setCustomMetrics([])}}>Clear Metrics</button>
            </div>
            {customMetrics.length>0 && (
              <div className="mt-3">
                <h5 className="font-medium">Custom Metrics</h5>
                <ul className="list-disc pl-5">
                  {customMetrics.map((cm,i)=> (
                    <li key={i}>{cm.name} = {String(computeCustom(cm))} ({cm.agg} of {cm.column})</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          {error && <p className="text-red-600 mt-2">{error}</p>}
          <div className="flex gap-2 mt-3">
            <button className="px-3 py-2 bg-blue-600 text-white rounded" onClick={handleParse}>Parse JSON</button>
            <button className="px-3 py-2 bg-gray-200 rounded" onClick={() => { setJsonInput(""); setData([]); setError(""); }}>Clear</button>
          </div>
        </div>

        {/* Middle: Table preview */}
        <div className="col-span-2">
          <h3 className="font-semibold mb-2">Preview</h3>
          <div className="border rounded p-3 bg-white">
            <DataTable data={data} />
          </div>

          {/* Insights: consolidated, simpler UI for humans */}
          <div className="mt-4">
            <InsightsCard execSummary={overrides.exec_summary} metrics={mergedOverrides} recommendations={overrides.recommendations} onSave={handleSaveTemplate} />
            <div className="mt-3 flex items-center justify-between gap-4">
              <div className="w-2/3">
                <TemplateManager onApply={(t)=>{
                  if (!t) return;
                  setSelectedTemplate(t);
                  const flat = { ...t };
                  setOverrides(prev => ({ ...prev, ...flat }));
                }} />
              </div>
              <div className="w-1/3 flex justify-end">
                <button className="px-3 py-2 bg-indigo-600 text-white rounded" onClick={()=>setShowScheduler(true)}>Schedule</button>
              </div>
            </div>
          </div>

          <div className="mt-4">
            <div className="p-4 bg-white rounded shadow mb-4">
              <h4 className="font-semibold mb-2">Metrics (computed)</h4>
              <div className="grid grid-cols-2 gap-2">
                <div>Total Devices</div>
                <div>
                  <input className="border p-1 w-32" value={overrides.totalDevices} onChange={(e)=>setOverrides({...overrides, totalDevices: Number(e.target.value)})} />
                </div>
                <div>Active Devices</div>
                <div>
                  <input className="border p-1 w-32" value={overrides.activeDevices} onChange={(e)=>setOverrides({...overrides, activeDevices: Number(e.target.value)})} />
                </div>
                <div>Critical Alerts</div>
                <div>
                  <input className="border p-1 w-32" value={overrides.criticalAlerts} onChange={(e)=>setOverrides({...overrides, criticalAlerts: Number(e.target.value)})} />
                </div>
                <div>Warning Alerts</div>
                <div>
                  <input className="border p-1 w-32" value={overrides.warningAlerts} onChange={(e)=>setOverrides({...overrides, warningAlerts: Number(e.target.value)})} />
                </div>
                <div>Data Accuracy</div>
                <div>
                  <input className="border p-1 w-32" value={overrides.dataAccuracy} onChange={(e)=>setOverrides({...overrides, dataAccuracy: Number(e.target.value)})} />
                </div>
              </div>
              <div className="mt-3">
                <label className="block font-medium mb-1">Recommendations (one per line)</label>
                <textarea rows={4} className="w-full border p-2 rounded" value={overrides.recommendations.join('\n')} onChange={(e)=>setOverrides({...overrides, recommendations: e.target.value.split('\n').map(s=>s.trim()).filter(Boolean)})} />
              </div>
            </div>
            <div className="mt-4">
              <label className="inline-flex items-center gap-2">
                <input type="checkbox" checked={finalizeMode} onChange={(e)=>setFinalizeMode(e.target.checked)} />
                <span>Finalize report (preview & generate PDF)</span>
              </label>

              <label className="inline-flex items-center gap-2 ml-4">
                <input type="checkbox" checked={includeFullSample} onChange={(e)=>setIncludeFullSample(e.target.checked)} />
                <span className="text-sm">Include full sample for AI (longer prompt)</span>
              </label>

              <button className="ml-4 px-3 py-2 bg-yellow-600 text-white rounded" onClick={async ()=>{
                // Call AI analyze endpoint
                setAnalyzeLoading(true);
                setError("");
                try{
                  const payload = { data: null, include_full_sample: includeFullSample };
                  if (data && data.length>0) payload.data = data;
                  if ((!payload.data || payload.data.length===0) && dbName && tableName) {
                    payload.db = dbName; payload.table = tableName; payload.start_date = startDate || null; payload.end_date = endDate || null; payload.date_column = dateColumn || null;
                  }
                  const res = await fetch('/api/analyze-ai', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
                  const contentType = res.headers.get('content-type')||'';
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
                }catch(err){ setError(String(err)); }
                finally{ setAnalyzeLoading(false); }
              }} disabled={analyzeLoading}>
                {analyzeLoading ? 'Analyzing...' : 'Analyze with AI'}
              </button>

              {!finalizeMode && <ExportPDF data={data} overrides={mergedOverrides} />}

              {finalizeMode && (
                <div className="mt-4 p-4 bg-white rounded shadow">
                  <h4 className="font-semibold mb-2">Final Preview</h4>
                  <div className="mb-2">
                    <label className="block font-medium">Executive Summary</label>
                    <textarea rows={3} className="w-full border p-2 rounded" value={overrides.exec_summary || ''} onChange={(e)=>setOverrides({...overrides, exec_summary: e.target.value})} />
                  </div>
                  <div className="mb-2">
                    <label className="block font-medium">Alert Summary</label>
                    <textarea rows={2} className="w-full border p-2 rounded" value={overrides.alert_summary || ''} onChange={(e)=>setOverrides({...overrides, alert_summary: e.target.value})} />
                  </div>
                  <div className="mb-2">
                    <label className="block font-medium">Performance Metrics (read-only)</label>
                    <div className="grid grid-cols-2 gap-2">
                      {Object.keys(mergedOverrides).filter(k=>typeof mergedOverrides[k]!== 'object').map(k=> (
                        <>
                          <div className="font-medium">{k}</div>
                          <div>{String(mergedOverrides[k])}</div>
                        </>
                      ))}
                    </div>
                  </div>
                  <div className="mb-2">
                    <label className="block font-medium">Recommendations</label>
                    <textarea rows={4} className="w-full border p-2 rounded" value={overrides.recommendations.join('\n')} onChange={(e)=>setOverrides({...overrides, recommendations: e.target.value.split('\n').map(s=>s.trim()).filter(Boolean)})} />
                  </div>

                  <div className="flex gap-2 mt-3">
                    <button className="px-3 py-2 bg-green-600 text-white rounded" onClick={async ()=>{
                      // Post data + overrides + filters to /api/export-pdf and download blob
                      try{
                        const formData = new FormData();
                        formData.append('data', JSON.stringify(data || []));
                        formData.append('overrides', JSON.stringify(mergedOverrides));
                        formData.append('title', 'IoT Report');
                        if (dbName) formData.append('db', dbName);
                        if (tableName) formData.append('table', tableName);
                        if (startDate) formData.append('start_date', startDate);
                        if (endDate) formData.append('end_date', endDate);
                        if (dateColumn) formData.append('date_column', dateColumn);
                        if (timeGrain) formData.append('time_grain', timeGrain);
                        const res = await fetch('/api/export-pdf', { method: 'POST', body: formData });
                        const contentType = res.headers.get('content-type')||'';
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
                      }catch(err){ setError(String(err)); }
                    }}>Generate PDF</button>
                    <button className="px-3 py-2 bg-gray-200 rounded" onClick={()=>setFinalizeMode(false)}>Exit Preview</button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
      {showScheduler && (
        <SchedulerModal isOpen={showScheduler} onClose={()=>setShowScheduler(false)} template={selectedTemplate} db={dbName} table={tableName} />
      )}
    </div>
  );
}

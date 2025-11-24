import { useState, useEffect } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { sql } from "@codemirror/lang-sql";
import { runQuery, getColumns } from "../api";

export default function QueryEditor({ onData, selectedTable }) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // UI builder states
  const [columns, setColumns] = useState([]);
  const [selectedColumns, setSelectedColumns] = useState([]);
  const [filters, setFilters] = useState([{ column: "", operator: "=", value: "" }]);
  const [groupBy, setGroupBy] = useState("");
  const [orderBy, setOrderBy] = useState("");
  const [limit, setLimit] = useState(10);

  // Fetch columns when table changes
  useEffect(() => {
    if (selectedTable) {
      setQuery(`SELECT * FROM ${selectedTable} LIMIT 10;`);
      setSelectedColumns([]);
      setFilters([{ column: "", operator: "=", value: "" }]);
      setGroupBy("");
      setOrderBy("");
      setLimit(10);

      const [dbName, tableName] = selectedTable.split(".");
      getColumns(dbName, tableName).then((res) => {
        if (res.data && res.data.columns) {
          setColumns(res.data.columns);
        } else {
          setColumns([]);
        }
      }).catch(err => {
        console.error("Failed to fetch columns:", err);
        setColumns([]);
      });
    }
  }, [selectedTable]);

  const handleRunQuery = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await runQuery(query);
      if (res.data.status === "success") {
        onData(res.data.data);
      } else {
        setError(res.data.message);
      }
    } catch (err) {
      setError(err.message || "Query failed");
    } finally {
      setLoading(false);
    }
  };

  const buildQueryFromUI = () => {
    if (!selectedTable) return;
    const cols = selectedColumns.length ? selectedColumns.join(", ") : "*";

    // Build WHERE clause
    const whereClauses = filters
      .filter((f) => f.column && f.value)
      .map((f) => `${f.column} ${f.operator} '${f.value}'`);
    let q = `SELECT ${cols} FROM ${selectedTable}`;
    if (whereClauses.length) q += ` WHERE ${whereClauses.join(" AND ")}`;

    if (groupBy) q += ` GROUP BY ${groupBy}`;
    if (orderBy) q += ` ORDER BY ${orderBy}`;
    if (limit) q += ` LIMIT ${limit}`;

    setQuery(q + ";");
  };

  const handleFilterChange = (index, key, value) => {
    const newFilters = [...filters];
    newFilters[index][key] = value;
    setFilters(newFilters);
  };

  const addFilter = () => setFilters([...filters, { column: "", operator: "=", value: "" }]);
  const removeFilter = (index) => setFilters(filters.filter((_, i) => i !== index));

  return (
    <div className="p-6 bg-slate-900 border border-slate-800 rounded-xl shadow-lg space-y-6">
      {selectedTable && (
        <div className="space-y-4">
          <h4 className="font-semibold text-white flex items-center gap-2">
            <span className="w-2 h-6 bg-primary-500 rounded-full"></span>
            Query Builder
          </h4>

          {/* Columns */}
          <div>
            <p className="text-sm font-medium text-slate-400 mb-2">Select Columns:</p>
            <div className="flex flex-wrap gap-2">
              {columns.map((col) => (
                <label key={col} className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-sm cursor-pointer transition-colors ${selectedColumns.includes(col)
                    ? "bg-primary-500/10 border-primary-500 text-primary-400"
                    : "bg-slate-800 border-slate-700 text-slate-300 hover:border-slate-600"
                  }`}>
                  <input
                    type="checkbox"
                    className="rounded border-slate-600 bg-slate-700 text-primary-500 focus:ring-primary-500/50"
                    checked={selectedColumns.includes(col)}
                    onChange={(e) => {
                      if (e.target.checked)
                        setSelectedColumns([...selectedColumns, col]);
                      else setSelectedColumns(selectedColumns.filter((c) => c !== col));
                    }}
                  />
                  {col}
                </label>
              ))}
            </div>
          </div>

          {/* Filters */}
          <div>
            <p className="text-sm font-medium text-slate-400 mb-2">Filters:</p>
            {filters.map((f, i) => (
              <div key={i} className="flex gap-2 mb-2 items-center">
                <select
                  value={f.column}
                  onChange={(e) => handleFilterChange(i, "column", e.target.value)}
                  className="bg-slate-800 border border-slate-700 text-white rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none"
                >
                  <option value="">Select column</option>
                  {columns.map((col) => (
                    <option key={col} value={col}>{col}</option>
                  ))}
                </select>
                <select
                  value={f.operator}
                  onChange={(e) => handleFilterChange(i, "operator", e.target.value)}
                  className="bg-slate-800 border border-slate-700 text-white rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none"
                >
                  <option value="=">=</option>
                  <option value=">">&gt;</option>
                  <option value="<">&lt;</option>
                  <option value="LIKE">LIKE</option>
                </select>
                <input
                  type="text"
                  value={f.value}
                  onChange={(e) => handleFilterChange(i, "value", e.target.value)}
                  className="bg-slate-800 border border-slate-700 text-white rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none"
                  placeholder="Value"
                />
                <button onClick={() => removeFilter(i)} className="p-2 text-red-400 hover:bg-red-500/10 rounded transition-colors">
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
            ))}
            <button onClick={addFilter} className="text-sm text-primary-400 hover:text-primary-300 font-medium flex items-center gap-1">
              + Add Filter
            </button>
          </div>

          {/* Group By, Order By, Limit */}
          <div className="flex flex-wrap gap-3 items-center pt-2 border-t border-slate-800">
            <input
              type="text"
              placeholder="GROUP BY"
              value={groupBy}
              onChange={(e) => setGroupBy(e.target.value)}
              className="bg-slate-800 border border-slate-700 text-white rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none"
            />
            <input
              type="text"
              placeholder="ORDER BY"
              value={orderBy}
              onChange={(e) => setOrderBy(e.target.value)}
              className="bg-slate-800 border border-slate-700 text-white rounded px-3 py-2 text-sm focus:ring-2 focus:ring-primary-500 outline-none"
            />
            <input
              type="number"
              placeholder="Limit"
              value={limit}
              onChange={(e) => setLimit(e.target.value)}
              className="bg-slate-800 border border-slate-700 text-white rounded px-3 py-2 text-sm w-24 focus:ring-2 focus:ring-primary-500 outline-none"
            />
            <button
              className="px-4 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg text-sm font-medium transition-colors ml-auto"
              onClick={buildQueryFromUI}
            >
              Apply to Query
            </button>
          </div>
        </div>
      )}

      {/* Raw SQL Editor */}
      <div className="border border-slate-700 rounded-lg overflow-hidden">
        <CodeMirror
          value={query}
          height="200px"
          theme="dark"
          extensions={[sql()]}
          onChange={setQuery}
          className="text-base"
        />
      </div>

      <button
        onClick={handleRunQuery}
        disabled={loading}
        className="w-full py-3 bg-gradient-to-r from-primary-600 to-purple-600 hover:from-primary-500 hover:to-purple-500 text-white rounded-lg font-semibold shadow-lg shadow-primary-500/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
      >
        {loading ? (
          <>
            <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            Running Query...
          </>
        ) : (
          <>
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Run Query
          </>
        )}
      </button>

      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-lg text-red-400 text-sm flex items-start gap-2">
          <svg className="w-5 h-5 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          {error}
        </div>
      )}
    </div>
  );
}

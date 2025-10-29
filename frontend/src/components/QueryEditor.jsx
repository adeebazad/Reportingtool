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
        setColumns(res.data.columns); // <-- fix here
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
    <div className="p-4 bg-gray-50 rounded shadow space-y-4">
      {selectedTable && (
        <div className="space-y-4">
          <h4 className="font-semibold">Build Query via UI</h4>

          {/* Columns */}
          <div>
            <p className="font-medium mb-1">Select Columns:</p>
            <div className="flex flex-wrap gap-2">
              {columns.map((col) => (
                <label key={col} className="flex items-center gap-1 border p-1 rounded">
                  <input
                    type="checkbox"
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
            <p className="font-medium mb-1">Filters:</p>
            {filters.map((f, i) => (
              <div key={i} className="flex gap-2 mb-1 items-center">
                <select
                  value={f.column}
                  onChange={(e) => handleFilterChange(i, "column", e.target.value)}
                  className="border p-1 rounded"
                >
                  <option value="">Select column</option>
                  {columns.map((col) => (
                    <option key={col} value={col}>{col}</option>
                  ))}
                </select>
                <select
                  value={f.operator}
                  onChange={(e) => handleFilterChange(i, "operator", e.target.value)}
                  className="border p-1 rounded"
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
                  className="border p-1 rounded"
                  placeholder="Value"
                />
                <button onClick={() => removeFilter(i)} className="text-red-600">X</button>
              </div>
            ))}
            <button onClick={addFilter} className="px-2 py-1 bg-green-600 text-white rounded hover:bg-green-700">
              Add Filter
            </button>
          </div>

          {/* Group By, Order By, Limit */}
          <div className="flex gap-2 items-center">
            <input
              type="text"
              placeholder="GROUP BY column"
              value={groupBy}
              onChange={(e) => setGroupBy(e.target.value)}
              className="border p-1 rounded"
            />
            <input
              type="text"
              placeholder="ORDER BY column"
              value={orderBy}
              onChange={(e) => setOrderBy(e.target.value)}
              className="border p-1 rounded"
            />
            <input
              type="number"
              placeholder="Limit"
              value={limit}
              onChange={(e) => setLimit(e.target.value)}
              className="border p-1 rounded w-20"
            />
            <button
              className="px-3 py-1 bg-green-600 text-white rounded hover:bg-green-700"
              onClick={buildQueryFromUI}
            >
              Apply
            </button>
          </div>
        </div>
      )}

      {/* Raw SQL Editor */}
      <CodeMirror
        value={query}
        height="200px"
        extensions={[sql()]}
        onChange={setQuery}
      />

      <button
        onClick={handleRunQuery}
        className="mt-2 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
      >
        {loading ? "Running..." : "Run Query"}
      </button>

      {error && <p className="text-red-600 mt-2">{error}</p>}
    </div>
  );
}

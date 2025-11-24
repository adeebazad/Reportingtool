import React, { useState, useEffect } from "react";
import DatabaseCard from "../components/DatabaseCard";
import axios from "axios";
import { Link } from "react-router-dom";

export default function DataSources() {
  const [databases, setDatabases] = useState([]);
  const [selectedDb, setSelectedDb] = useState(null);
  const [tables, setTables] = useState([]);
  const [loading, setLoading] = useState(false);

  // New Connection State
  const [uri, setUri] = useState("");
  const [connectionStatus, setConnectionStatus] = useState(null); // null, 'success', 'error'
  const [connectionMsg, setConnectionMsg] = useState("");
  const [remoteDbs, setRemoteDbs] = useState([]);
  const [selectedRemoteDb, setSelectedRemoteDb] = useState("");
  const [remoteTables, setRemoteTables] = useState([]);

  useEffect(() => {
    fetchDatabases();
  }, []);

  const fetchDatabases = async () => {
    setLoading(true);
    try {
      const res = await axios.get("/api/databases");
      setDatabases(res.data.databases || []);
    } catch (err) {
      console.error("Failed to fetch databases", err);
    } finally {
      setLoading(false);
    }
  };

  const handleDbClick = async (db) => {
    setSelectedDb(db);
    setLoading(true);
    try {
      const res = await axios.get(`/api/tables/${db}`);
      setTables(res.data.tables || []);
    } catch (err) {
      console.error("Failed to fetch tables", err);
    } finally {
      setLoading(false);
    }
  };

  // Connection Handlers
  const testConnection = async () => {
    if (!uri) return;
    setConnectionStatus(null);
    setConnectionMsg("Testing connection...");
    try {
      const res = await axios.post("/api/connection/test", { uri });
      setConnectionStatus("success");
      setConnectionMsg(res.data.message);
      fetchRemoteDatabases();
    } catch (err) {
      setConnectionStatus("error");
      setConnectionMsg(err.response?.data?.message || "Connection failed");
    }
  };

  const fetchRemoteDatabases = async () => {
    try {
      const res = await axios.post("/api/connection/databases", { uri });
      setRemoteDbs(res.data.databases || []);
    } catch (err) {
      console.error("Failed to fetch remote databases", err);
    }
  };

  const handleRemoteDbChange = async (e) => {
    const db = e.target.value;
    setSelectedRemoteDb(db);
    if (!db) {
      setRemoteTables([]);
      return;
    }
    try {
      const res = await axios.post("/api/connection/tables", { uri, database: db });
      setRemoteTables(res.data.tables || []);
    } catch (err) {
      console.error("Failed to fetch remote tables", err);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8">
      <h2 className="text-3xl font-bold text-white mb-6">Data Sources</h2>

      {/* New Connection Section */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
        <h3 className="text-xl font-semibold text-white mb-4 flex items-center gap-2">
          <span className="w-2 h-6 bg-green-500 rounded-full"></span>
          Connect New Database
        </h3>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-400 mb-2">Database URI</label>
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="mysql+pymysql://user:password@host:port/dbname"
                value={uri}
                onChange={(e) => setUri(e.target.value)}
                className="flex-1 bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-green-500 outline-none transition-all font-mono text-sm"
              />
              <button
                onClick={testConnection}
                className="px-6 py-2 bg-green-600 hover:bg-green-500 text-white rounded-lg font-medium transition-colors shadow-lg shadow-green-500/20"
              >
                Test Connection
              </button>
            </div>
            {connectionMsg && (
              <div className={`mt-2 text-sm ${connectionStatus === 'success' ? 'text-green-400' : 'text-red-400'}`}>
                {connectionMsg}
              </div>
            )}
          </div>

          {connectionStatus === 'success' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 animate-fade-in">
              <div>
                <label className="block text-sm font-medium text-slate-400 mb-2">Select Database</label>
                <select
                  value={selectedRemoteDb}
                  onChange={handleRemoteDbChange}
                  className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-green-500 outline-none transition-all"
                >
                  <option value="">-- Select Database --</option>
                  {remoteDbs.map((db) => (
                    <option key={db} value={db}>{db}</option>
                  ))}
                </select>
              </div>

              {selectedRemoteDb && (
                <div>
                  <label className="block text-sm font-medium text-slate-400 mb-2">Available Tables</label>
                  <div className="bg-slate-800 border border-slate-700 rounded-lg p-2 max-h-48 overflow-y-auto custom-scrollbar">
                    {remoteTables.length > 0 ? (
                      <ul className="space-y-1">
                        {remoteTables.map((t) => (
                          <li key={t} className="text-slate-300 px-2 py-1 hover:bg-slate-700 rounded text-sm">
                            {t}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <div className="text-slate-500 text-sm px-2">No tables found</div>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Existing Local Databases */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
        <h3 className="text-xl font-semibold text-white mb-4 flex items-center gap-2">
          <span className="w-2 h-6 bg-primary-500 rounded-full"></span>
          Local Databases
        </h3>

        {loading && !selectedDb ? (
          <div className="flex justify-center py-12">
            <div className="w-8 h-8 border-4 border-primary-500/30 border-t-primary-500 rounded-full animate-spin"></div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {databases.map((db) => (
              <div
                key={db.name}
                onClick={() => handleDbClick(db.name)}
                className={`cursor-pointer p-4 rounded-xl border transition-all duration-200 group ${selectedDb === db.name
                  ? "bg-primary-900/20 border-primary-500 shadow-lg shadow-primary-500/10"
                  : "bg-slate-800 border-slate-700 hover:border-primary-500/50 hover:bg-slate-800/80"
                  }`}
              >
                <div className="flex items-center gap-3">
                  <div className={`p-2 rounded-lg ${selectedDb === db.name ? 'bg-primary-500 text-white' : 'bg-slate-700 text-slate-400 group-hover:text-primary-400'}`}>
                    <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4m0 5c0 2.21-3.582 4-8 4s-8-1.79-8-4" />
                    </svg>
                  </div>
                  <span className={`font-medium ${selectedDb === db.name ? 'text-primary-400' : 'text-slate-200'}`}>
                    {db.name}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Tables List */}
      {selectedDb && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg animate-slide-up">
          <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
            <span className="w-2 h-6 bg-purple-500 rounded-full"></span>
            Tables in <span className="text-primary-400">{selectedDb}</span>
          </h3>

          {loading ? (
            <div className="flex justify-center py-8">
              <div className="w-6 h-6 border-2 border-purple-500/30 border-t-purple-500 rounded-full animate-spin"></div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {tables.map((table) => (
                <Link
                  key={table}
                  to={`/query?db=${selectedDb}&table=${table}`}
                  className="flex items-center justify-between p-3 bg-slate-800 border border-slate-700 rounded-lg hover:border-purple-500/50 hover:bg-slate-700/50 transition-all group"
                >
                  <div className="flex items-center gap-3">
                    <svg className="w-4 h-4 text-slate-500 group-hover:text-purple-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                    </svg>
                    <span className="text-slate-300 group-hover:text-white text-sm font-medium">{table}</span>
                  </div>
                  <svg className="w-4 h-4 text-slate-600 group-hover:text-purple-400 opacity-0 group-hover:opacity-100 transition-all" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                  </svg>
                </Link>
              ))}
              {tables.length === 0 && (
                <div className="col-span-full text-center py-8 text-slate-500">
                  No tables found in this database.
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

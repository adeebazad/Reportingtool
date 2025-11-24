import React, { useState } from "react";
import axios from "axios";

export default function ExportPDF({ data, overrides = {}, db, table, start_date, end_date, date_column, time_grain }) {
  const [email, setEmail] = useState("");
  const [pageSize, setPageSize] = useState("A4");
  const [title, setTitle] = useState("IoT Report");
  const [description, setDescription] = useState("");
  const [observation, setObservation] = useState("");
  const [logo, setLogo] = useState(null);
  const [generatedBy, setGeneratedBy] = useState("");
  const [loading, setLoading] = useState(false);

  const handleExport = async () => {
    if (!data || data.length === 0) {
      alert("No data to export!");
      return;
    }

    setLoading(true);
    try {
      const formData = new FormData();
      formData.append("data", JSON.stringify(data));
      formData.append("overrides", JSON.stringify(overrides));
      formData.append("email", email);
      formData.append("pageSize", pageSize);
      formData.append("title", title);
      formData.append("description", description);
      formData.append("observation", observation);
      formData.append("generated_by", generatedBy);
      if (logo) formData.append("logo", logo);
      if (db) formData.append('db', db);
      if (table) formData.append('table', table);
      if (start_date) formData.append('start_date', start_date);
      if (end_date) formData.append('end_date', end_date);
      if (date_column) formData.append('date_column', date_column);
      if (time_grain) formData.append('time_grain', time_grain);

      const response = await axios.post(
        "/api/export-pdf",
        formData,
        { responseType: "blob" }
      );

      const contentType = response.headers["content-type"];
      const fileExt = contentType.includes("csv") ? "csv" : "pdf";
      const fileName = `iot_report.${fileExt}`;

      const blob = new Blob([response.data], { type: contentType });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", fileName);
      document.body.appendChild(link);
      link.click();
      link.remove();

      if (email) alert("Report exported and emailed successfully!");
    } catch (err) {
      console.error("PDF export failed:", err);
      alert("Failed to export or email report");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 bg-slate-900 border border-slate-800 rounded-xl shadow-lg space-y-6">
      <h3 className="font-semibold text-lg text-white flex items-center gap-2">
        <span className="w-2 h-6 bg-purple-500 rounded-full"></span>
        Export Report
      </h3>

      {/* Email input */}
      <div>
        <label className="block text-sm font-medium text-slate-400 mb-2">Recipient Email (optional):</label>
        <input
          type="email"
          placeholder="example@gmail.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
        />
      </div>

      {/* Report options */}
      <div className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-400 mb-2">Report Title:</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-400 mb-2">Page Size:</label>
            <select
              value={pageSize}
              onChange={(e) => setPageSize(e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
            >
              <option value="A4">A4</option>
              <option value="Letter">Letter</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-400 mb-2">Description:</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
            rows={3}
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-400 mb-2">Observation:</label>
          <textarea
            value={observation}
            onChange={(e) => setObservation(e.target.value)}
            className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
            rows={3}
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-400 mb-2">Generated By:</label>
          <input
            type="text"
            value={generatedBy}
            onChange={(e) => setGeneratedBy(e.target.value)}
            className="w-full bg-slate-800 border border-slate-700 text-white rounded-lg px-4 py-2 focus:ring-2 focus:ring-purple-500 outline-none transition-all"
            placeholder="Officer / Employee Name"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-400 mb-2">Upload Logo (optional):</label>
          <input
            type="file"
            accept="image/*"
            onChange={(e) => setLogo(e.target.files[0])}
            className="w-full bg-slate-800 border border-slate-700 text-slate-300 rounded-lg px-4 py-2 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-purple-500/10 file:text-purple-400 hover:file:bg-purple-500/20 transition-all"
          />
        </div>
      </div>

      {/* Export button */}
      <button
        onClick={handleExport}
        disabled={loading}
        className="w-full py-3 bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500 text-white rounded-lg font-semibold shadow-lg shadow-purple-500/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
      >
        {loading ? (
          <>
            <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            Exporting...
          </>
        ) : (
          <>
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
            </svg>
            Export PDF / CSV
          </>
        )}
      </button>
    </div>
  );
}

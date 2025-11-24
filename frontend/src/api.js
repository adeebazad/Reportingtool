import axios from "axios";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:5000", // Flask backend URL
  timeout: 5000,
});

// Run raw SQL query
export const runQuery = (query) => api.post("/api/query", { query });

export const getDashboardCharts = () => api.get("/api/dashboard/charts");

// List all databases
export const getDatabases = () => api.get("/api/databases");

// List all tables in a database
export const getTables = (dbName) => api.get(`/api/tables/${dbName}`);

// List all columns in a database.table
export const getColumns = (dbName, tableName) =>
  api.get(`/api/columns/${dbName}/${tableName}`);


// ✅ New endpoint: export PDF or send email
export const exportPDF = (data, email = "", pageSize = "A4", includeLogo = false) => {
  return api.post(
    "/api/export-pdf",
    { data, email, page_size: pageSize, include_logo: includeLogo },
    { responseType: "blob" } // Important for binary download
  );
};

// AI analyze
export const analyzeAI = (payload) => api.post('/api/analyze-ai', payload);

// Templates
export const listTemplates = () => api.get('/api/templates');
export const createTemplate = (body) => api.post('/api/templates', body);
export const deleteTemplate = (id) => api.delete(`/api/templates/${id}`);

// Scheduler
export const createSchedule = (body) => api.post('/api/schedule', body);
export const listSchedules = () => api.get('/api/schedule');
export const deleteSchedule = (id) => api.delete(`/api/schedule/${id}`);
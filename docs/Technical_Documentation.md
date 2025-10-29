# Technical Documentation — ExportPDF Backend

This document describes the architecture, API endpoints, data flow, and setup steps for the ExportPDF feature in the Reporting Tool project.

## Overview

- Frontend: React + Vite application located in `frontend/`.
- Backend: Flask application located in `backend/app.py`.
- PDF generation library: ReportLab (used in `backend/app.py`).
- Data transport: JSON over HTTP; frontend uses `axios` (see `frontend/src/components/ExportPDF.jsx` and `frontend/src/api.js`).

## Architecture

- UI (React): The `QueryDashboard` page calls SQL queries through `QueryEditor` which returns tabular data. When `DataTable` has rows, the `ExportPDF` component becomes visible and sends the rows to the backend to generate a PDF.

- API Layer (Flask): The backend exposes endpoints under `/api/*` including `/api/export-pdf` which accepts POST requests with JSON data (an array of objects). The server builds a PDF in memory using ReportLab and returns it as an application/pdf attachment.

- Database: The backend has a MySQL connection configured (pymysql) in `app.py`. The code uses a single global `conn` object for queries.

## Data flow

1. User runs a SQL query from the UI (QueryEditor).
2. Results are returned from `/api/query` and shown in `DataTable`.
3. The `ExportPDF` component sends a POST to `/api/export-pdf` with a JSON payload: `{ data: [...] }`.
4. The Flask endpoint builds a PDF with the first record's keys as headers and each record as a row, then returns the PDF blob.
5. The browser receives the blob and triggers a file download (`iot_report.pdf`).

## API Endpoints (from `backend/app.py`)

- POST /api/query
  - Purpose: Run a raw SQL query provided by the frontend.
  - Request body: { query: string }
  - Response: { status: "success", data: [...] } or { status: "error", message: string }

- GET /api/databases
  - Purpose: List all databases (MySQL `SHOW DATABASES;`).
  - Response: [{ name: "db1" }, { name: "db2" }, ...]

- GET /api/tables/<dbname>
  - Purpose: List tables for a chosen database.
  - Response: { database: dbname, tables: ["table1", "table2"] }

- GET /api/columns/<dbName>/<tableName>
  - Purpose: List column names for a table.
  - Response: { columns: ["col1", "col2"] }

- GET /api/dashboard/charts
  - Purpose: Return simple dashboard chart data.

- POST /api/export-pdf
  - Purpose: Generate a PDF from an array of row objects and return it as a downloadable file.
  - Request body: { data: [{col1: val, col2: val}, ...] }
  - Response: application/pdf (attachment: iot_report.pdf) on success, JSON error on failure.

## Important implementation notes

- The backend sets CORS to allow requests from the frontend.
- PDF generation uses ReportLab's `SimpleDocTemplate` and `Table`. The code builds table headers from the keys of the first data object.
- The frontend uses `axios.post('http://127.0.0.1:5000/api/export-pdf', { data }, { responseType: 'blob' })` and then creates a download link for the returned blob.
- The backend uses a persistent pymysql connection created at startup. This could be improved with connection pooling.

## Setup and Run (development)

Pre-requisites:
- Python 3.8+ and pip
- Node.js 18+ and npm or yarn
- MySQL server if using the built-in DB integration

Backend:
1. Create and activate a Python virtual environment.
2. Install dependencies: Flask, flask-cors, pymysql (or psycopg2), reportlab.
3. Configure DB credentials in `backend/app.py` (host, user, password, database).
4. Run the Flask app: `python app.py` (default runs on http://127.0.0.1:5000).

Frontend:
1. From `frontend/`, install dependencies: `npm install`.
2. Start dev server: `npm run dev` (Vite). The app will usually be at http://localhost:5173.

## Security and hardening notes

- The `/api/query` endpoint executes raw SQL from the client. This is dangerous; in production, avoid raw client-submitted SQL or strictly validate/whitelist queries.
- Database credentials are hard-coded; move them to environment variables or a config file and avoid committing secrets.
- Add authentication/authorization for endpoints that expose DB access and PDF export.
- Limit allowed origins in CORS to the production domain.

## Extensibility suggestions

- Add PDF templating (headers, footers, logo) and configurable page sizes.
- Support large datasets with streaming PDF generation and pagination or CSV fallback.
- Add email integration (e.g., SMTP or SendGrid) to optionally send generated PDFs directly.
- Replace persistent global DB connection with a connection pool or ORM (SQLAlchemy).

## Troubleshooting

- If PDF download fails with CORS or network error, check Flask logs and browser console. Ensure backend is reachable at the configured baseURL.
- If ReportLab raises errors when rendering complex content, sanitize data and limit cell length or wrap text.

---
*Generated from project files under `frontend/` and `backend/`.*

# Project Report — Reporting Tool

## Executive summary

The Reporting Tool is a small full-stack application that enables running SQL queries against configured databases, visualizing results, and exporting query results as a PDF. It was implemented with a React + Vite frontend and a Flask backend. The ExportPDF feature uses ReportLab to render tabular data into a downloadable PDF.

## Objectives

- Provide a UI for running SQL queries and exploring databases/tables.
- Allow users to export query results as PDFs for sharing and archiving.
- Keep the architecture simple for rapid prototyping and local deployments.

## Tech stack

- Frontend: React 19, Vite, Tailwind CSS (postcss), Axios.
- Backend: Python Flask, ReportLab for PDF generation, PyMySQL for MySQL connectivity.
- Dev tools: ESLint, Vite dev server.

## Implementation highlights

- Query execution endpoint: `/api/query` accepts raw SQL from the frontend and returns JSON rows.
- Dynamic UI components: `QueryEditor`, `DataSources`, `DataTable`, and `ExportPDF` combine to provide a query & export workflow.
- PDF export pipeline: `ExportPDF.jsx` sends data to `/api/export-pdf`. Flask builds a table-based PDF in-memory and returns it as an attachment.
- Simple CORS configuration to allow frontend dev server to talk to Flask backend.

## Limitations

- Security: Raw SQL from the client is accepted; there's no authentication or SQL validation.
- Scalability: The backend uses a single persistent DB connection; large query results may consume memory when generating PDFs.
- UX: PDF generation is synchronous; for large datasets the UI may appear to hang.

## Future scope

- Add authentication and role-based access control.
- Implement parameterized or server-side query templates to avoid arbitrary SQL execution.
- Streaming responses for large PDF generation and asynchronous job-based exports with progress updates.
- Email integration to send generated PDFs automatically.
- Add unit/integration tests and CI for both frontend and backend.

## Conclusion

This project demonstrates a practical MVP for exporting tabular database results to PDF directly from a web UI. With moderate hardening and scaling improvements, it can be adapted for production use cases such as IoT reporting or ad-hoc analytics.

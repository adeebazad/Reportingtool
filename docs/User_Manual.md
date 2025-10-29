# User Manual — Reporting Tool

This manual explains how an end user can use the Reporting Tool UI to run queries, view results, export them as PDF, and send reports by email (notes on email availability and recommended next steps).

## Accessing the UI

1. Ensure the backend (Flask) is running at http://127.0.0.1:5000.
2. Start the frontend dev server and open the app in your browser (typically http://localhost:5173).

## Running a query and viewing results

1. Open the SQL Query Dashboard from the app navigation.
2. Use the left sidebar `DataSources` to browse databases and tables. Click a table name to auto-fill the query editor (if implemented).
3. In the `QueryEditor` area, enter a SQL SELECT query to retrieve IoT data. Example:

```sql
SELECT timestamp, device_id, temperature, humidity FROM sensor_readings ORDER BY timestamp DESC LIMIT 100;
```

4. Execute the query. Results will display in the `DataTable` component in tabular form.

## Exporting query results to PDF

1. After a successful query, an `Export PDF` button will appear below the results (visible when there is at least one row).
2. Click `Export PDF` to generate and download a PDF named `iot_report.pdf`.
3. The frontend sends the displayed rows to the backend (`/api/export-pdf`) which generates a table-based PDF. The browser then downloads the PDF automatically.

Notes:
- The PDF table header is derived from the column names of the first row returned by your query.
- For best results, limit each exported query to a reasonable number of rows (e.g., less than 1000) to avoid long generation times or memory issues.

## Uploading IoT data

- The current application does not include a file upload or data ingestion UI in the presented code. To upload IoT data you can:
  - Insert data directly into the connected database (MySQL) using database tools (mysql client, MySQL Workbench, phpMyAdmin), or
  - Extend the application by adding a file upload form (CSV/JSON) in the frontend and an endpoint in the backend to accept and store the uploaded data.

Recommended minimal upload design:
- Frontend: A new page `Upload Data` with a file input and a preview table.
- Backend: A new endpoint `POST /api/upload-data` which accepts CSV or JSON, validates it, and inserts rows into the target table using parameterized queries.

## Emailing generated PDFs

- The current codebase does not include email-sending functionality.
- To enable email delivery of generated PDFs, implement one of the following:
  - Add a backend endpoint `POST /api/export-and-email` that generates the PDF (like `/api/export-pdf`) and then sends it as an attachment via SMTP or a third-party service (SendGrid, Mailgun, SES). The endpoint should accept `{ data, to_email, subject, message }`.
  - Alternatively, generate the PDF on the backend and return a URL to download it; then implement a separate email-sending endpoint that receives the PDF link and recipient email.

Security and compliance:
- Ensure email sending is rate-limited and authenticated to prevent abuse.

## Troubleshooting

- No Export button: Ensure your query returned at least one row; the `ExportPDF` button only shows when `data.length > 0`.
- PDF download fails with network/CORS error: Confirm backend is running and accessible at `http://127.0.0.1:5000`. Check browser console and Flask logs.
- PDF empty or malformed: Verify your query returned valid fields. ReportLab expects simple data types that can be stringified. Nulls are rendered as empty strings.

## Quick tips

- Export smaller batches for faster PDF generation.
- Add a WHERE clause to narrow the time window when exporting IoT telemetry.
- Keep copies of exported PDFs for audit trails.

---
*If you want, I can implement the upload and email endpoints and wire them into the UI — this will require backend changes and adding a secure email configuration.*

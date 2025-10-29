# Developer Guide — Reporting Tool

This guide helps new contributors get the project running locally and explains the code layout and contribution workflow.

## Repository layout

- backend/ — Flask backend and database integration (`app.py`).
- frontend/ — React + Vite frontend application.
- static/ — compiled static assets for production (CSS output).
- docs/ — project documentation (this folder).

## Prerequisites

- Node.js 18+ and npm (or yarn)
- Python 3.8+
- MySQL server (if using DB features)
- Git

## Backend setup (Windows)

1. Open PowerShell and navigate to the backend folder:

```powershell
cd "g:\Reporting Tool\backend"
```

2. Create a virtual environment and activate it:

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
```

3. Install required Python packages:

```powershell
pip install flask flask-cors pymysql reportlab
```

4. Configure the DB credentials in `backend/app.py` or set environment variables (recommended). Example in `app.py` uses hard-coded credentials; replace those with environment reads for production.

5. Run the backend:

```powershell
python app.py
```

By default the Flask app will run at http://127.0.0.1:5000.

## Frontend setup

1. Open a new terminal and go to the frontend folder:

```powershell
cd "g:\Reporting Tool\frontend"
```

2. Install dependencies:

```powershell
npm install
```

3. Start the dev server:

```powershell
npm run dev
```

The frontend dev server typically runs at http://localhost:5173. The frontend expects the backend at http://127.0.0.1:5000 (see `frontend/src/api.js`).

## Running the full app

1. Start the backend (Flask) in one terminal.
2. Start the frontend (Vite) in another terminal.
3. Open the frontend URL in your browser. Run queries and use Export PDF to download generated reports.

## Tests & Linting

- Lint with ESLint: from `/frontend` run `npm run lint`.
- There are no automated tests included. Adding unit tests (pytest for backend, Jest/React Testing Library for frontend) is recommended.

## Contribution workflow

- Fork the repo and create feature branches (e.g., `feature/export-email`).
- Keep commits small and focused. Write descriptive commit messages.
- Run linting and locally verify changes before creating pull requests.
- For backend changes that touch DB, provide migration steps or scripts.

## Developer notes

- The backend uses a global DB connection. Consider using connection pools or SQLAlchemy for production.
- Avoid exposing the `/api/query` endpoint in production without strict validation and authentication.
- To add email-sending capability, integrate an SMTP client or an external service like SendGrid and add a new endpoint `/api/export-pdf-and-email` that accepts email parameters.

---
*This guide was generated from the repository layout and current files.*

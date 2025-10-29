# Reporting Tool

This repository contains a two-part reporting application:

- `backend/` — Flask API that can query a MySQL database, analyze or accept UI-provided metrics, and generate PDF reports using ReportLab.
- `frontend/` — React (Vite) application which provides a Report Generator UI, table preview, custom metric builder, and PDF export.

This README helps you prepare the project for upload to GitHub and to run locally.

## Quick start (development)

Prerequisites:
- Node.js (16+ recommended)
- Python 3.10+ (tested with 3.11/3.13)
- MySQL server (or a test DB)
- Optional: Docker & Kubernetes for containerized deployment

1. Backend

- Create a Python virtual environment and install requirements:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

- Create a `.env` for local development (DO NOT commit `.env` to git). Example `.env` (place in repository root or `backend/` as you prefer):

```
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=yourpassword
DB_NAME=yourdb
DB_PORT=3306
EMAIL_USER=you@example.com
EMAIL_PASS=app-password
OPENAI_API_KEY=sk-...
```

- Run the backend:

```powershell
cd backend
python app.py
```

2. Frontend

- Install dependencies and run dev server (Vite):

```powershell
cd frontend
npm install
npm run dev
```

The frontend dev server proxies `/api` requests to the backend during development (see `vite.config.js`).

## Building Docker images

There are Dockerfiles in `backend/` and `frontend/` for production builds. Example build & run:

```powershell
# Build backend
docker build -t reporting-backend:latest -f backend/Dockerfile backend
# Build frontend
docker build -t reporting-frontend:latest -f frontend/Dockerfile frontend
```

## Kubernetes

Kubernetes manifests are under `k8s/`. They include Deployment and Service YAML for backend, frontend, and MySQL along with PVCs. Review and adapt resource names, images, and secrets before deploying.

## Preparing for GitHub

1. Make sure `.gitignore` includes environment files (`.env`) and local build artifacts (this repo already contains `.gitignore`).
2. Remove any sensitive credentials from the code and config. Use the `dotenv` approach (env vars) for secrets.
3. Optionally add a `LICENSE` file (MIT is included in this repo by default). Edit the author/year if needed.

### Create and push a new GitHub repo (PowerShell)

```powershell
# from repository root
git init
git add .
git commit -m "Initial commit"
# create remote repo on GitHub (use the website or GitHub CLI)
# using the GitHub CLI (optional):
# gh repo create yourusername/reporting-tool --public --source=. --remote=origin

# OR manually add remote:
git remote add origin https://github.com/<your-org-or-username>/reporting-tool.git
git branch -M main
git push -u origin main
```

If you accidentally committed secrets, remove them from history (see notes below) before pushing.

## Security & privacy

- Never commit `.env` files or any secrets to the repository.
- If you must store secrets, use GitHub Secrets (for Actions) or your cloud provider's secret manager.

## Next steps / features

- AI analysis endpoint that summarizes DB data and returns suggested metrics and recommendations.
- Improve PDF templates and preview WYSIWYG
- Add unit tests for backend endpoints

## Contact

If you need help preparing the repo or creating the GitHub repository, tell me the target GitHub repo name and whether you'd like the repository public or private. I can also create the repo using the GitHub CLI if you have it installed and authenticated.

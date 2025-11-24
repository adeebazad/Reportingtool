from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
import pymysql
from sqlalchemy import text
from io import BytesIO
from reportlab.lib.pagesizes import letter, landscape, A4
from reportlab.lib import colors
from flask import Flask
from flask_cors import CORS
import os
from dotenv import load_dotenv
import logging

# Load env and minimal config
load_dotenv()

# Create Flask app and enable CORS
app = Flask(__name__)
CORS(app)

# Register modular routes blueprints
try:
    from routes import query, ai, reports, schedule, connection
    app.register_blueprint(query.bp)
    app.register_blueprint(ai.bp)
    app.register_blueprint(reports.bp)
    app.register_blueprint(schedule.bp)
    app.register_blueprint(connection.bp)
except Exception as e:
    # Keep app usable for quick local debugging even if blueprint import fails
    logging.getLogger(__name__).warning("Could not register api blueprints: %s", e)
else:
    # start scheduler when blueprints registered
    try:
        from services import scheduler_service
        scheduler_service.start()
    except Exception:
        logging.getLogger(__name__).exception('Failed to start scheduler')


@app.route("/", methods=["GET"])
def index():
    return {"status": "ok", "message": "Reporting Tool API"}



def build_dataset_summary(records, max_sample=8):
    """Return compact summary: columns, sample rows, numeric aggregates."""
    if not records:
        return {"columns": [], "sample": [], "numeric_stats": {}}
    cols = list(records[0].keys())
    sample = records[:max_sample]
    numeric_stats = {}
    for c in cols:
        vals = []
        for r in records:
            v = r.get(c)
            try:
                vnum = float(v)
                if not (vnum != vnum):
                    vals.append(vnum)
            except Exception:
                pass
        if vals:
            try:
                numeric_stats[c] = {
                    "count": len(vals),
                    "min": min(vals),
                    "max": max(vals),
                    "mean": sum(vals) / len(vals)
                }
            except Exception:
                pass
    return {"columns": cols, "sample": sample, "numeric_stats": numeric_stats}


# JSON schema for expected LLM output
LLM_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "exec_summary": {"type": "string"},
        "alert_summary": {"type": "string"},
        "metrics": {"type": "object"},
        "recommendations": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["exec_summary", "alert_summary", "metrics", "recommendations"]
}


@app.route("/api/analyze-ai", methods=["POST"])
def analyze_ai():
    # Route moved to backend/routes/api_routes.py and ai_service.py
    return jsonify({"status": "error", "message": "Route moved to modular routes. Please register blueprint."}), 501

@app.route("/api/export-pdf", methods=["POST"])
def export_pdf():
    # Route moved to backend/routes/api_routes.py and pdf_service.py
    return jsonify({"status": "error", "message": "Route moved to modular routes. Please register blueprint."}), 501
    

@app.route("/api/fetch-table", methods=["GET"])
def fetch_table():
    # Route moved to backend/routes/api_routes.py and db_service.py
    return jsonify({"status": "error", "message": "Route moved to modular routes. Please register blueprint."}), 501


if __name__ == "__main__":
    # Bind to 0.0.0.0 so the container is reachable from other pods/services
    app.run(host="0.0.0.0", port=5000, debug=True)

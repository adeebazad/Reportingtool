from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
import pymysql
from sqlalchemy import text
from io import BytesIO
from reportlab.lib.pagesizes import letter, landscape, A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
import pandas as pd
import smtplib
from email.message import EmailMessage
import tempfile
import os
from dotenv import load_dotenv
from reportlab.lib.units import cm
from datetime import datetime
import json
import statistics
import requests
import time
import hashlib
from jsonschema import validate as jsonschema_validate, ValidationError
from openai import OpenAI
import json, hashlib, time, os,re
# Helper to convert non-serializable objects (pandas Timestamp, numpy types, datetimes) to plain Python types
def make_serializable(obj):
    # handle primitives
    if obj is None:
        return None
    if isinstance(obj, (str, int, float, bool)):
        return obj
    # datetime
    if isinstance(obj, datetime):
        return obj.isoformat()

    # pandas types
    try:
        import pandas as _pd
        if isinstance(obj, _pd.Timestamp):
            return obj.isoformat()
        if getattr(obj, "__class__", None) is getattr(_pd, 'NaT', None).__class__:
            return None
    except Exception:
        pass

    # numpy types
    try:
        import numpy as _np
        if isinstance(obj, (_np.integer, _np.floating)):
            return obj.item()
        if isinstance(obj, _np.ndarray):
            return obj.tolist()
    except Exception:
        pass

    # containers
    if isinstance(obj, dict):
        return {k: make_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [make_serializable(v) for v in obj]

    # fallback to string
    try:
        return str(obj)
    except Exception:
        return None

# Load environment variables
load_dotenv()
app = Flask(__name__)
CORS(app)  # ← enable CORS for all routes

DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")
DB_PORT = int(os.getenv("DB_PORT", 3306))
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")
# Hugging Face API token (expected env var name: HF_API_TOKEN)
HF_API_TOKEN = os.getenv("HF_API_TOKEN")
# Model id for the Hugging Face Inference API. Set to a model you have access to.
HF_MODEL = os.getenv("HF_MODEL")


# Simple in-memory cache for AI analysis: key -> (timestamp, overrides)
CACHE = {}
CACHE_TTL = int(os.getenv("AI_CACHE_TTL", 2))  # seconds
# DB Connection
conn = pymysql.connect(
    host=DB_HOST,
    user=DB_USER,
    password=DB_PASSWORD,
    database=DB_NAME,
    port=DB_PORT,
    cursorclass=pymysql.cursors.DictCursor
)

@app.route("/api/query", methods=["POST"])
def run_query():
    data = request.json
    sql_query = data.get("query")
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql_query)
            result = cursor.fetchall()
        return jsonify({"status": "success", "data": result})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/databases", methods=["GET"])
def list_databases():
    # Example: list all databases in MySQL
    try:
        with conn.cursor() as cursor:
            cursor.execute("SHOW DATABASES;")
            dbs = cursor.fetchall()
        # Format as list of objects
        db_list = [{"name": db["Database"]} for db in dbs]
        return jsonify(db_list)
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/health", methods=["GET"])
def health():
    """Simple health check for Kubernetes liveness/readiness probes."""
    try:
        # Optionally check DB connection quickly
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1;")
            _ = cursor.fetchall()
    except Exception:
        # If DB is not reachable, still return 200 so that readiness can be controlled separately.
        # For stricter checks, return 503 instead.
        return jsonify({"status": "ok", "db": "unavailable"}), 200
    return jsonify({"status": "ok", "db": "ok"}), 200
    
@app.route("/api/dashboard/charts", methods=["GET"])
def dashboard_charts():
    # For example, return dummy data
    charts = [
        {"title": "Total Users", "value": 120},
        {"title": "Total Sales", "value": 5400},
        {"title": "Active Sessions", "value": 87},
    ]
    return jsonify(charts)


@app.route("/api/tables/<dbname>", methods=["GET"])
def list_tables(dbname):
    try:
        # Switch to the selected database
        with conn.cursor() as cursor:
            cursor.execute(f"USE `{dbname}`;")
            cursor.execute("SHOW TABLES;")
            tables = cursor.fetchall()

        # MySQL returns keys like "Tables_in_<dbname>"
        key_name = f"Tables_in_{dbname}"
        table_list = [t[key_name] for t in tables]
        return jsonify({"database": dbname, "tables": table_list})
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/columns/<dbName>/<tableName>", methods=["GET"])
def get_columns(dbName, tableName):
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SHOW COLUMNS FROM {dbName}.{tableName};")
            cols = cursor.fetchall()
        column_names = [col["Field"] for col in cols]
        return jsonify({"columns": column_names})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

# ========================
# EMAIL SENDER
# ========================

def send_email_with_attachment(recipient_email, pdf_buffer):
    """Send PDF as email attachment using SMTP (configure credentials)."""
    try:
        msg = EmailMessage()
        msg["Subject"] = "IoT Report PDF"
        msg["From"] = "noreply@iotapp.com"
        msg["To"] = recipient_email
        msg.set_content("Attached is your IoT dataset report PDF.")

        msg.add_attachment(pdf_buffer.getvalue(), maintype="application", subtype="pdf", filename="iot_report.pdf")

        with smtplib.SMTP("smtp.gmail.com", 587) as smtp:
            smtp.starttls()
            smtp.login(EMAIL_USER, EMAIL_PASS)  # TODO: replace or use app password
            smtp.send_message(msg)
        print(f"Email sent successfully to {recipient_email}")
    except Exception as e:
        print(f"Error sending email: {e}")

# ========================
# PDF EXPORT WITH TEMPLATE
# ========================

def generate_pdf(data, title="IoT Report", description="", observation="", logo_path=None, page_size="A4",generated_by="", overrides=None):
    buffer = BytesIO()
    # compute concrete pagesize tuple so we can calculate available width for tables
    pagesize_tuple = landscape(A4) if page_size == "A4" else landscape(letter)
    left_margin = 20
    right_margin = 20
    top_margin = 40
    bottom_margin = 30
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=pagesize_tuple,
        rightMargin=right_margin, leftMargin=left_margin, topMargin=top_margin, bottomMargin=bottom_margin
    )

    elements = []
    styles = getSampleStyleSheet()

    # Logo
    if logo_path and os.path.exists(logo_path):
        elements.append(Image(logo_path, width=80, height=40))

    # Title and metadata
    elements.append(Paragraph(f"<b>{title}</b>", styles["Title"]))
    generated_on = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    meta = f"Generated on: {generated_on}"
    if generated_by:
        meta += f"    Generated by: {generated_by}"
    elements.append(Paragraph(meta, styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Description / Observation
    if description:
        elements.append(Paragraph(f"<b>Description:</b> {description}", styles["Normal"]))
        elements.append(Spacer(1, 8))
    if observation:
        elements.append(Paragraph(f"<b>Observation:</b> {observation}", styles["Normal"]))
        elements.append(Spacer(1, 12))

    # Normalize data to list of dicts
    records = []
    if data:
        # ensure list of dicts
        if isinstance(data, list):
            records = [r if isinstance(r, dict) else {"value": r} for r in data]
        elif isinstance(data, dict):
            records = [data]
        else:
            records = [{"value": data}]

    # Dynamic report rendering driven by AI-provided `overrides`.
    # Expected override patterns (examples):
    # - overrides['sections'] = [ {title, type, body/metrics/recommendations, key}, ... ]
    # - or legacy keys like exec_summary, alert_summary, recommendations, and metric keys
    known = {"totalDevices","activeDevices","criticalAlerts","warningAlerts","avgBattery","dataAccuracy","exec_summary","alert_summary","recommendations","metrics"}

    def render_metrics_table(metrics_dict):
        # wrap metric names and values in Paragraphs so long text wraps
        avail_width = pagesize_tuple[0] - (left_margin + right_margin)
        col_widths = [avail_width * 0.6, avail_width * 0.4]
        rows = []
        header_style = styles.get('Heading4', styles['Normal'])
        rows.append([Paragraph(f"<b>Metric</b>", header_style), Paragraph(f"<b>Value</b>", header_style)])
        for k, v in metrics_dict.items():
            try:
                key_text = str(k).replace('_', ' ').title()
                val_text = str(v)
            except Exception:
                key_text = str(k)
                val_text = str(v)
            rows.append([Paragraph(key_text, styles['Normal']), Paragraph(val_text, styles['Normal'])])
        t = Table(rows, colWidths=col_widths, hAlign='LEFT')
        t.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('ALIGN', (0,0), (-1,0), 'CENTER'),
            ('LEFTPADDING', (0,0), (-1,-1), 4),
            ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ]))
        return t

    def render_recommendations_list(recs):
        if not recs:
            elements.append(Paragraph("No recommendations provided.", styles["Normal"]))
            return
        for r in recs:
            elements.append(Paragraph(f"- {r}", styles["Normal"]))

    def render_table_from_records(title="Data Table"):
        if not records:
            elements.append(Paragraph("No tabular data available.", styles["Normal"]))
            return
        hdrs = list(records[0].keys())
        # compute column widths evenly across available width but enforce a min width
        avail_width = pagesize_tuple[0] - (left_margin + right_margin)
        num_cols = max(1, len(hdrs))
        col_width = max(60, avail_width / num_cols)
        col_widths = [col_width] * num_cols

        # build table rows using Paragraphs for wrapping
        header_cells = [Paragraph(f"<b>{h.replace('_', ' ').title()}</b>", styles['Normal']) for h in hdrs]
        table_data = [header_cells]
        for r in records:
            row = [Paragraph(str(r.get(h, "")), styles['Normal']) for h in hdrs]
            table_data.append(row)

        tbl = Table(table_data, repeatRows=1, colWidths=col_widths)
        tbl_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#34495e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('LEFTPADDING', (0,0), (-1,-1), 4),
            ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ])
        tbl.setStyle(tbl_style)
        elements.append(tbl)

    # If the AI returned an explicit sections list, render in that order
    if overrides and isinstance(overrides, dict) and isinstance(overrides.get("sections"), list):
        for sec in overrides.get("sections"):
            title = sec.get("title") or sec.get("name") or "Section"
            elements.append(Paragraph(f"<b>{title}</b>", styles.get("Heading2", styles["Normal"])) )
            stype = (sec.get("type") or "text").lower()
            if stype == "text":
                body = sec.get("body") or sec.get("text") or overrides.get(sec.get("key")) or ""
                if body:
                    elements.append(Paragraph(str(body), styles["Normal"]))
            elif stype == "metrics":
                m = sec.get("metrics") or overrides.get("metrics") or {k:v for k,v in (overrides.items() if overrides else []) if k not in known}
                if isinstance(m, dict) and m:
                    elements.append(render_metrics_table(m))
                else:
                    elements.append(Paragraph("No metrics provided.", styles["Normal"]))
            elif stype == "recommendations":
                recs = sec.get("recommendations") or overrides.get("recommendations") or []
                render_recommendations_list(recs)
            elif stype == "table":
                render_table_from_records(title)
            else:
                # generic: try body then metrics then recommendations
                body = sec.get("body") or sec.get("text")
                if body:
                    elements.append(Paragraph(str(body), styles["Normal"]))
                elif sec.get("metrics"):
                    elements.append(render_metrics_table(sec.get("metrics")))
                elif sec.get("recommendations"):
                    render_recommendations_list(sec.get("recommendations"))
            elements.append(Spacer(1, 12))
    else:
        # Backward-compatible rendering using known override keys but without rigid static ordering
        # Executive summary
        if overrides and overrides.get("exec_summary"):
            elements.append(Paragraph("<b>Executive Summary</b>", styles["Heading2"]))
            elements.append(Paragraph(str(overrides.get("exec_summary")), styles["Normal"]))
            elements.append(Spacer(1, 8))

        # Alert summary
        if overrides and overrides.get("alert_summary"):
            elements.append(Paragraph("<b>Alert Summary</b>", styles["Heading3"]))
            elements.append(Paragraph(str(overrides.get("alert_summary")), styles["Normal"]))
            elements.append(Spacer(1, 8))

        # Metrics (either nested or flat)
        metrics_obj = None
        if overrides:
            metrics_obj = overrides.get("metrics") if isinstance(overrides.get("metrics"), dict) else None
            if not metrics_obj:
                # collect numeric/string metric-like top-level keys excluding known
                metrics_obj = {k:v for k,v in overrides.items() if k not in known and not isinstance(v, (list, dict))}

        if metrics_obj:
            elements.append(Paragraph("<b>Performance Metrics</b>", styles["Heading3"]))
            elements.append(render_metrics_table(metrics_obj))
            elements.append(Spacer(1, 8))

        # Recommendations
        if overrides and overrides.get("recommendations"):
            elements.append(Paragraph("<b>Recommendations</b>", styles["Heading3"]))
            render_recommendations_list(overrides.get("recommendations"))
            elements.append(Spacer(1, 8))

        # Always include raw data table at end if present
        elements.append(Paragraph("<b>IoT Device Summary</b>", styles["Heading3"]))
        render_table_from_records("IoT Device Summary")

    # Footer: Report generated by
    if generated_by:
        elements.append(Spacer(1, 12))
        footer = Paragraph(f"<b>Report generated by:</b> {generated_by}", styles["Normal"])
        # Use canvas to place it at bottom-left
        def add_footer(canvas, doc):
            footer.wrap(doc.width, doc.bottomMargin)
            footer.drawOn(canvas, doc.leftMargin, 1 * cm)  # 1cm from bottom

        pdf.build(elements, onFirstPage=add_footer, onLaterPages=add_footer)
    else:
        pdf.build(elements)

    buffer.seek(0)
    return buffer


def fetch_rows_for_analysis(db_name, table_name, start_date=None, end_date=None, date_column=None, limit=1000):
    """Fetch rows from DB with optional date filtering. Returns list of dicts."""
    def valid_identifier(s):
        if not s or not isinstance(s, str):
            return False
        import re
        return re.match(r"^[A-Za-z0-9_]+$", s) is not None

    if not valid_identifier(db_name) or not valid_identifier(table_name):
        raise ValueError("Invalid db/table name")

    with conn.cursor() as cursor:
        # infer date column if needed
        def infer_date_col(dbn, tabn):
            cursor.execute(f"SHOW COLUMNS FROM `{dbn}`.`{tabn}`;")
            cols = cursor.fetchall()
            candidates = ['timestamp','ts','time','created_at','created','date','datetime']
            for c in cols:
                name = c.get('Field', '').lower()
                if name in candidates:
                    return c.get('Field')
                for cand in candidates:
                    if cand in name:
                        return c.get('Field')
            return None

        params = []
        if (start_date or end_date) and not date_column:
            date_column = infer_date_col(db_name, table_name)

        if date_column:
            # try parsing dates
            from datetime import datetime as _dt
            s = None
            e = None
            try:
                s = _dt.fromisoformat(start_date) if start_date else None
            except Exception:
                s = None
            try:
                e = _dt.fromisoformat(end_date) if end_date else None
            except Exception:
                e = None

            sql = f"SELECT * FROM `{db_name}`.`{table_name}` WHERE 1=1"
            if s:
                sql += " AND `{}` >= %s".format(date_column)
                params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
            if e:
                sql += " AND `{}` <= %s".format(date_column)
                params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
            sql += f" LIMIT {limit};"
            cursor.execute(sql, params)
            rows = cursor.fetchall()
        else:
            sql = f"SELECT * FROM `{db_name}`.`{table_name}` LIMIT {limit};"
            cursor.execute(sql)
            rows = cursor.fetchall()

    return rows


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
    HF_API_TOKEN = os.getenv("HF_API_TOKEN")
    HF_MODEL = "meta-llama/Llama-3.2-1B-Instruct"
    CACHE = {}
    CACHE_TTL = 0  # cache for 1 hour

    try:
        payload = request.get_json(force=True)
        data = payload.get("data")
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400

        # ✅ Summarize dataset for AI
        summary = f"Columns: {list(data[0].keys())}\nSample: {data[:3]}"

        system_prompt = (
            "You are an Executive Data Analytics Assistant. "
            "Your role is to analyze structured tabular data and deliver insights in a business-oriented, decision-ready format. "
            "Always respond in valid JSON with the following keys:\n\n"
            "- 'Executive_Summary': a 3–5 sentence overview of the data trends and key insights.\n"
            "- 'Performance_Metrics': a dictionary of calculated KPIs, trends, and statistical highlights.\n"
            "- 'Recommendations': 3–5 concise, actionable business suggestions based on the data.\n\n"
            "Be professional, concise, and avoid repeating data values unless needed for clarity."
        )
        user_prompt = f"Data summary: {summary}"

        # ✅ Cache key to prevent repeated analysis
        key_source = json.dumps(data, sort_keys=True)
        cache_key = hashlib.sha256(key_source.encode()).hexdigest()
        if cache_key in CACHE and (time.time() - CACHE[cache_key][0]) < CACHE_TTL:
            return jsonify({"status": "success", "overrides": CACHE[cache_key][1], "cached": True})

        # ✅ Hugging Face router via OpenAI-compatible client
        client = OpenAI(base_url="https://router.huggingface.co/v1", api_key=HF_API_TOKEN)
        response = client.responses.create(
            model=HF_MODEL,
            instructions=system_prompt,
            input=user_prompt,
            temperature=0.2,
            max_output_tokens=512
        )

        # ✅ Inspect raw model output
        text = response.output_text or ""
        print("\n🔍 RAW MODEL OUTPUT:\n", text, "\n")

        # ✅ Clean markdown fences and extra formatting
        clean_text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()

        # Helper: try to extract a JSON object from a mixed text response
        def extract_json_from_text(s):
            # direct parse
            try:
                return json.loads(s)
            except Exception:
                pass

            # look for triple-fence JSON blocks
            m = re.search(r"```(?:json)?\\n(.*?)```", s, re.S)
            if m:
                try:
                    return json.loads(m.group(1))
                except Exception:
                    pass

            # attempt to find the first balanced {...} JSON object in the text
            start = s.find('{')
            if start == -1:
                return None
            stack = []
            for i in range(start, len(s)):
                ch = s[i]
                if ch == '{':
                    stack.append(i)
                elif ch == '}':
                    if stack:
                        stack.pop()
                        if not stack:
                            candidate = s[start:i+1]
                            try:
                                return json.loads(candidate)
                            except Exception:
                                # try next possible start (find next '{')
                                next_start = s.find('{', start+1)
                                if next_start == -1:
                                    break
                                start = next_start
                                stack = []
            return None

        # ✅ Try to load JSON safely from possibly-mixed text
        result_json = extract_json_from_text(clean_text)
        if result_json is None:
            print("⚠️ Could not parse model output as JSON. Returning raw text excerpt.")
            result_json = {
                "exec_summary": clean_text[:800],
                "metrics": {},
                "recommendations": []
            }

        # Normalize LLM output into expected overrides shape:
        # { exec_summary: str, alert_summary: str, recommendations: [str], <metric_key>: number/string }
        def normalize_llm_output(obj):
            """Normalize diverse LLM outputs into a stable overrides dict.
            Handles case-insensitive keys like 'Executive_Summary', 'Performance_Metrics', etc.
            """
            overrides = {"exec_summary": "", "alert_summary": "", "recommendations": []}
            try:
                if not isinstance(obj, dict):
                    overrides["exec_summary"] = str(obj)
                    return overrides

                # Build a canonical mapping of lowercased/normalized keys -> original key
                norm_map = {}
                for k, v in obj.items():
                    if not isinstance(k, str):
                        continue
                    nk = k.strip().lower().replace(' ', '_').replace('-', '_')
                    norm_map[nk] = (k, v)

                def pick_key(matches):
                    for m in matches:
                        if m in norm_map:
                            return norm_map[m]
                    # try substring match
                    for nk, (orig, val) in norm_map.items():
                        for m in matches:
                            if m in nk:
                                return (orig, val)
                    return (None, None)

                # exec summary candidates
                exec_key, exec_val = pick_key(['exec_summary', 'executive_summary', 'executive_summary', 'executive', 'summary', 'execution_summary'])
                if exec_val is None:
                    # try common capitalized variants
                    exec_key, exec_val = pick_key(['executive_summary', 'executive_summary'])

                # alert summary candidates
                alert_key, alert_val = pick_key(['alert_summary', 'alerts', 'alert'])

                # metrics candidates
                metrics_key, metrics_val = pick_key(['metrics', 'performance_metrics', 'performance_metrics', 'performance', 'performance_metrics'])

                # recommendations candidates
                rec_key, rec_val = pick_key(['recommendations', 'recommendation', 'recs', 'suggestions'])

                # Fallback: If none matched, try common TitleCase keys like Executive_Summary
                if exec_val is None and 'executive_summary' in obj:
                    exec_val = obj.get('executive_summary')
                if metrics_val is None:
                    # try keys that contain 'metric' or 'performance'
                    for k, v in obj.items():
                        kl = k.lower()
                        if 'metric' in kl or 'performance' in kl:
                            metrics_val = v
                            break
                if rec_val is None:
                    for k, v in obj.items():
                        kl = k.lower()
                        if 'recommend' in kl or 'suggest' in kl:
                            rec_val = v
                            break

                # Assign exec summary
                if exec_val is not None:
                    if isinstance(exec_val, str):
                        overrides['exec_summary'] = exec_val
                    else:
                        try:
                            overrides['exec_summary'] = json.dumps(exec_val)
                        except Exception:
                            overrides['exec_summary'] = str(exec_val)

                # Assign alert summary
                if alert_val is not None:
                    if isinstance(alert_val, str):
                        overrides['alert_summary'] = alert_val
                    else:
                        try:
                            overrides['alert_summary'] = json.dumps(alert_val)
                        except Exception:
                            overrides['alert_summary'] = str(alert_val)

                # Normalize recommendations into list[str]
                norm_recs = []
                if rec_val is not None:
                    if isinstance(rec_val, list):
                        for r in rec_val:
                            norm_recs.append(str(r))
                    elif isinstance(rec_val, str):
                        # split by newlines or bullets
                        parts = [ln.strip('-• \t') for ln in re.split(r"[\r\n]+", rec_val) if ln.strip()]
                        if len(parts) > 1:
                            norm_recs.extend(parts)
                        else:
                            norm_recs = [rec_val]
                    else:
                        norm_recs = [json.dumps(rec_val)]

                overrides['recommendations'] = norm_recs

                # Normalize metrics: prefer dicts; if string, attempt to parse simple key: value lines
                metrics_obj = {}
                if isinstance(metrics_val, dict):
                    metrics_obj = metrics_val
                elif isinstance(metrics_val, str):
                    # try to parse lines like "Key: value"
                    for ln in metrics_val.splitlines():
                        if ':' in ln:
                            k, v = ln.split(':', 1)
                            metrics_obj[k.strip().replace(' ', '_').lower()] = v.strip()
                else:
                    # sometimes model returns top-level other dicts (like Performance_Metrics in TitleCase)
                    # capture any dict-valued top-level keys that look metric-like
                    for k, v in obj.items():
                        if isinstance(v, dict) and ('metric' in k.lower() or 'performance' in k.lower()):
                            metrics_obj.update(v)

                # Merge metrics into overrides as top-level keys, preserving strings/numbers
                if isinstance(metrics_obj, dict):
                    for k, v in metrics_obj.items():
                        key = str(k)
                        # try to coerce numeric-ish strings to numbers
                        if isinstance(v, str):
                            vs = v.strip().replace(',', '')
                            try:
                                if '.' in vs:
                                    nv = float(vs)
                                else:
                                    nv = int(vs)
                                overrides[key] = nv
                                continue
                            except Exception:
                                pass
                        overrides[key] = v

                # Also capture any top-level numeric/string metric-like keys returned outside 'metrics'
                for k, v in obj.items():
                    kl = k.lower()
                    if kl in ('exec_summary', 'executive_summary', 'alert_summary', 'alerts', 'metrics', 'recommendations', 'recs'):
                        continue
                    if isinstance(v, (int, float, str)):
                        # avoid overwriting parsed exec/recs
                        if k not in overrides:
                            overrides[str(k)] = v

                return overrides
            except Exception as e:
                print("Normalization failed:", e)
                return {"exec_summary": str(obj)}

        overrides = normalize_llm_output(result_json)

        # ✅ Store in cache
        CACHE[cache_key] = (time.time(), overrides)

        return jsonify({"status": "success", "overrides": overrides})

    except Exception as e:
        import traceback
        print("❌ ERROR:", traceback.format_exc())
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/export-pdf", methods=["POST"])
def export_pdf():
    try:
        # Check if it's JSON (fallback) or FormData
        content_type = request.content_type or ""
        if content_type.startswith("application/json"):
            payload = request.get_json()
            data = payload.get("data", [])
            overrides = payload.get("overrides")
            email = payload.get("email")
            title = payload.get("title", "IoT Report")
            description = payload.get("description", "")
            observation = payload.get("observation", "")
            generated_by = payload.get("generated_by", "")
            logo_file = None
        else:
            data = request.form.get("data")
            if data:
                data = pd.read_json(data).to_dict(orient="records")
            else:
                data = []
            email = request.form.get("email")
            title = request.form.get("title", "IoT Report")
            description = request.form.get("description", "")
            observation = request.form.get("observation", "")
            generated_by=request.form.get("generated_by", "")
            logo_file = request.files.get("logo")
            overrides_raw = request.form.get("overrides")
            overrides = None
            if overrides_raw:
                try:
                    overrides = json.loads(overrides_raw)
                except Exception:
                    overrides = None

        # If no data provided but db/table specified, fetch rows from DB
        db_name = None
        table_name = None
        # check both JSON and form inputs
        if content_type.startswith("application/json"):
            db_name = payload.get("db") or payload.get("db_name")
            table_name = payload.get("table") or payload.get("table_name")
        else:
            db_name = request.form.get("db") or request.form.get("db_name")
            table_name = request.form.get("table") or request.form.get("table_name")

        def valid_identifier(s):
            if not s or not isinstance(s, str):
                return False
            import re
            return re.match(r"^[A-Za-z0-9_]+$", s) is not None

        # Accept optional date filtering params from the request
        start_date = None
        end_date = None
        date_column = None
        time_grain = None
        if content_type.startswith("application/json"):
            start_date = payload.get("start_date") or payload.get("start")
            end_date = payload.get("end_date") or payload.get("end")
            date_column = payload.get("date_column") or payload.get("dateCol")
            time_grain = payload.get("time_grain") or payload.get("timeGrain")
        else:
            start_date = request.form.get("start_date") or request.form.get("start")
            end_date = request.form.get("end_date") or request.form.get("end")
            date_column = request.form.get("date_column") or request.form.get("dateCol")
            time_grain = request.form.get("time_grain") or request.form.get("timeGrain")

        if (not data or len(data) == 0) and db_name and table_name:
            # validate identifiers to avoid injection
            if not valid_identifier(db_name) or not valid_identifier(table_name):
                return jsonify({"status": "error", "message": "Invalid db/table name"}), 400
            try:
                with conn.cursor() as cursor:
                    # reuse infer logic similar to fetch_table
                    def infer_date_col(dbn, tabn):
                        cursor.execute(f"SHOW COLUMNS FROM `{dbn}`.`{tabn}`;")
                        cols = cursor.fetchall()
                        candidates = ['timestamp','ts','time','created_at','created','date','datetime']
                        for c in cols:
                            name = c.get('Field', '').lower()
                            if name in candidates or any(name.endswith('_at') and name.startswith(tuple([x for x in ['created','updated','event','record']] ))):
                                return c.get('Field')
                            for cand in candidates:
                                if cand in name:
                                    return c.get('Field')
                        return None

                    params = []
                    if start_date or end_date:
                        if not date_column:
                            date_column = infer_date_col(db_name, table_name)
                        if not date_column:
                            return jsonify({"status": "error", "message": "No date column found; provide date_column parameter."}), 400

                        from datetime import datetime as _dt
                        try:
                            s = _dt.fromisoformat(start_date) if start_date else None
                            e = _dt.fromisoformat(end_date) if end_date else None
                        except Exception:
                            return jsonify({"status": "error", "message": "Invalid date format. Use ISO YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS"}), 400

                        if time_grain and time_grain.lower() in ('hour','day','month'):
                            # double the percent signs so Python/DB-API doesn't try to interpolate them
                            fmt = {'hour':'%%Y-%%m-%%d %%H:00:00','day':'%%Y-%%m-%%d','month':'%%Y-%%m-%%d'}[time_grain.lower()]
                            sql = f"SELECT DATE_FORMAT(`{date_column}`, '{fmt}') as period, COUNT(*) as records FROM `{db_name}`.`{table_name}` WHERE 1=1"
                            if s:
                                sql += " AND `{}` >= %s".format(date_column)
                                params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
                            if e:
                                sql += " AND `{}` <= %s".format(date_column)
                                params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
                            sql += " GROUP BY period ORDER BY period LIMIT 1000;"
                            cursor.execute(sql, params)
                            rows = cursor.fetchall()
                        else:
                            sql = f"SELECT * FROM `{db_name}`.`{table_name}` WHERE 1=1"
                            if s:
                                sql += " AND `{}` >= %s".format(date_column)
                                params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
                            if e:
                                sql += " AND `{}` <= %s".format(date_column)
                                params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
                            sql += " LIMIT 1000;"
                            cursor.execute(sql, params)
                            rows = cursor.fetchall()
                    else:
                        sql = f"SELECT * FROM `{db_name}`.`{table_name}` LIMIT 50;"
                        cursor.execute(sql)
                        rows = cursor.fetchall()
                data = rows if rows else []
            except Exception as e:
                return jsonify({"status": "error", "message": f"DB fetch failed: {e}"}), 400

        # Save uploaded logo temporarily
        logo_path = None
        if logo_file:
            logo_path = os.path.join(tempfile.gettempdir(), logo_file.filename)
            logo_file.save(logo_path)

        # Fallback to CSV if dataset too large
        if len(data) > 10000:
            temp_csv = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
            pd.DataFrame(data).to_csv(temp_csv.name, index=False)
            return send_file(temp_csv.name, as_attachment=True, download_name="iot_data.csv")

        # Generate PDF
        pdf_buffer = generate_pdf(
            data,
            title=title,
            description=description,
            observation=observation,
            logo_path=logo_path,
            page_size="A4",
            generated_by=generated_by,
            overrides=overrides
        )

        # Optionally send via email
        if email:
            send_email_with_attachment(email, pdf_buffer)

        return send_file(pdf_buffer, as_attachment=True, download_name="iot_report.pdf", mimetype="application/pdf")
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    

@app.route("/api/fetch-table", methods=["GET"])
def fetch_table():
    db_name = request.args.get("db") or request.args.get("db_name")
    table_name = request.args.get("table") or request.args.get("table_name")
    # Optional date filtering params
    start_date = request.args.get("start_date") or request.args.get("start")
    end_date = request.args.get("end_date") or request.args.get("end")
    date_column = request.args.get("date_column") or request.args.get("dateCol")
    time_grain = request.args.get("time_grain") or request.args.get("timeGrain")
    def valid_identifier(s):
        if not s or not isinstance(s, str):
            return False
        import re
        return re.match(r"^[A-Za-z0-9_]+$", s) is not None

    if not valid_identifier(db_name) or not valid_identifier(table_name):
        return jsonify({"status": "error", "message": "Invalid db/table name"}), 400

    try:
        # If start/end provided, attempt to filter by a date column
        with conn.cursor() as cursor:
            # detect date column if not provided
            def infer_date_col(dbn, tabn):
                cursor.execute(f"SHOW COLUMNS FROM `{dbn}`.`{tabn}`;")
                cols = cursor.fetchall()
                candidates = ['timestamp','ts','time','created_at','created','date','datetime']
                for c in cols:
                    name = c.get('Field', '').lower()
                    if name in candidates or any(name.endswith('_at') and name.startswith(tuple([x for x in ['created','updated','event','record']] ))):
                        return c.get('Field')
                    for cand in candidates:
                        if cand in name:
                            return c.get('Field')
                return None

            params = []
            if start_date or end_date:
                # ensure date_column
                if not date_column:
                    date_column = infer_date_col(db_name, table_name)
                if not date_column:
                    return jsonify({"status": "error", "message": "No date column found; provide date_column parameter."}), 400

                # parse dates
                from datetime import datetime as _dt
                try:
                    s = _dt.fromisoformat(start_date) if start_date else None
                    e = _dt.fromisoformat(end_date) if end_date else None
                except Exception:
                    return jsonify({"status": "error", "message": "Invalid date format. Use ISO YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS"}), 400

                # Build aggregated or filtered query based on time_grain
                if time_grain and time_grain.lower() in ('hour','day','month'):
                    # escape percent signs for Python formatting
                    fmt = {'hour':'%%Y-%%m-%%d %%H:00:00','day':'%%Y-%%m-%%d','month':'%%Y-%%m-%%d'}[time_grain.lower()]
                    sql = f"SELECT DATE_FORMAT(`{date_column}`, '{fmt}') as period, COUNT(*) as records FROM `{db_name}`.`{table_name}` WHERE 1=1"
                    if s:
                        sql += " AND `{}` >= %s".format(date_column)
                        params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
                    if e:
                        sql += " AND `{}` <= %s".format(date_column)
                        params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
                    sql += " GROUP BY period ORDER BY period LIMIT 1000;"
                    cursor.execute(sql, params)
                    rows = cursor.fetchall()
                else:
                    sql = f"SELECT * FROM `{db_name}`.`{table_name}` WHERE 1=1"
                    if s:
                        sql += " AND `{}` >= %s".format(date_column)
                        params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
                    if e:
                        sql += " AND `{}` <= %s".format(date_column)
                        params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
                    sql += " LIMIT 50;"
                    cursor.execute(sql, params)
                    rows = cursor.fetchall()
            else:
                sql = f"SELECT * FROM `{db_name}`.`{table_name}` LIMIT 50;"
                cursor.execute(sql)
                rows = cursor.fetchall()
        return jsonify({"status": "success", "data": rows})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


if __name__ == "__main__":
    # Bind to 0.0.0.0 so the container is reachable from other pods/services
    app.run(host="0.0.0.0", port=5000, debug=True)

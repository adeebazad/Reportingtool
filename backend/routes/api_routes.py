from flask import Blueprint, request, jsonify, send_file
from services import db_service, pdf_service, email_service
from services.utils import make_serializable
from services import templates_service, scheduler_service
import pandas as pd
import json
import os

bp = Blueprint('api', __name__)


@bp.route('/api/query', methods=['POST'])
def run_query():
    data = request.json or {}
    sql_query = data.get('query')
    try:
        result = db_service.run_query(sql_query)
        return jsonify({'status': 'success', 'data': result})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@bp.route('/api/databases', methods=['GET'])
def list_databases():
    try:
        dbs = db_service.list_databases()
        return jsonify(dbs)
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/health', methods=['GET'])
def health():
    try:
        # quick DB check
        db_service.run_query('SELECT 1;')
    except Exception:
        return jsonify({'status': 'ok', 'db': 'unavailable'}), 200
    return jsonify({'status': 'ok', 'db': 'ok'}), 200


@bp.route('/api/tables/<dbname>', methods=['GET'])
def list_tables(dbname):
    try:
        tables = db_service.list_tables(dbname)
        return jsonify({'database': dbname, 'tables': tables})
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/api/columns/<dbName>/<tableName>', methods=['GET'])
def get_columns(dbName, tableName):
    try:
        cols = db_service.get_columns(dbName, tableName)
        return jsonify({'columns': cols})
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/api/analyze-ai', methods=['POST'])
def analyze_ai():
    try:
        payload = request.get_json(force=True)
        data = payload.get('data')
        if not data:
            return jsonify({'status': 'error', 'message': 'No data provided'}), 400
        # import ai_service lazily to avoid heavy imports on app startup
        from services import ai_service
        res = ai_service.analyze_with_ai(data)
        return jsonify({'status': 'success', 'overrides': res.get('overrides'), 'cached': res.get('cached', False)})
    except RuntimeError as e:
        # Known runtime problems (AI client, missing model/token etc.) are reported as 400
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        # unexpected issues
        return jsonify({'status': 'error', 'message': 'Internal server error'}), 500


# ----------------
# Templates
# ----------------
@bp.route('/api/templates', methods=['GET'])
def list_templates():
    try:
        t = templates_service.list_templates()
        return jsonify({'status': 'success', 'templates': t})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/templates', methods=['POST'])
def create_template():
    try:
        payload = request.get_json(force=True)
        t = templates_service.create_template(payload)
        return jsonify({'status': 'success', 'template': t})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@bp.route('/api/templates/<template_id>', methods=['GET'])
def get_template(template_id):
    try:
        t = templates_service.get_template(template_id)
        return jsonify({'status': 'success', 'template': t})
    except FileNotFoundError:
        return jsonify({'status': 'error', 'message': 'not found'}), 404
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/templates/<template_id>', methods=['DELETE'])
def delete_template(template_id):
    try:
        ok = templates_service.delete_template(template_id)
        return jsonify({'status': 'success', 'deleted': ok})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ----------------
# Scheduling
# ----------------
@bp.route('/api/schedule', methods=['POST'])
def schedule_report():
    try:
        payload = request.get_json(force=True)
        # Accept two shapes from clients:
        # 1) top-level meta { type: 'daily', db: ..., table: ..., email: 'a@b' }
        # 2) wrapped { schedule: { type: 'daily', ... }, emails: [...], name: ... }
        meta = {}
        if isinstance(payload.get('schedule'), dict):
            # merge top-level and schedule, schedule overrides top-level keys
            meta.update({k: v for k, v in payload.items() if k != 'schedule'})
            meta.update(payload.get('schedule') or {})
        else:
            meta = payload or {}

        # normalize emails -> single email string expected by email_service
        if 'emails' in payload and payload.get('emails'):
            if isinstance(payload.get('emails'), list):
                meta['email'] = ','.join([e for e in payload.get('emails') if e])
            else:
                meta['email'] = str(payload.get('emails'))

        # ensure a job type is present
        if not meta.get('type'):
            return jsonify({'status': 'error', 'message': 'missing job type (once|daily|event)'}), 400

        jid = scheduler_service.schedule_job(meta)
        return jsonify({'status': 'success', 'job_id': jid})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@bp.route('/api/schedule', methods=['GET'])
def list_schedules():
    try:
        jobs = scheduler_service.list_jobs()
        return jsonify({'status': 'success', 'jobs': jobs})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/schedule/<job_id>', methods=['DELETE'])
def delete_schedule(job_id):
    try:
        ok = scheduler_service.delete_job(job_id)
        return jsonify({'status': 'success', 'deleted': ok})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/schedule/<job_id>/run', methods=['POST'])
def run_schedule_now(job_id):
    """Trigger generation and sending for a scheduled job immediately (useful for testing)."""
    try:
        jobs = scheduler_service.list_jobs()
        meta = jobs.get(job_id)
        if not meta:
            return jsonify({'status': 'error', 'message': 'job not found'}), 404
        # attempt to generate and store, then send
        try:
            scheduler_service._generate_and_store(meta)
        except Exception:
            # continue to send path even if generation failed
            pass
        try:
            scheduler_service._send_stored_or_generate(meta)
        except Exception as e:
            return jsonify({'status': 'error', 'message': f'send failed: {e}'}), 500
        return jsonify({'status': 'success', 'message': 'job executed (generate + send)'}), 200
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/schedule/<job_id>/preview', methods=['GET'])
def preview_schedule(job_id):
    """Return last AI/final overrides and stored PDF path for a job for inspection."""
    try:
        jobs = scheduler_service.list_jobs()
        meta = jobs.get(job_id)
        if not meta:
            return jsonify({'status': 'error', 'message': 'job not found'}), 404
        preview = {
            'stored_pdf': meta.get('_stored_pdf'),
            'last_ai_overrides': meta.get('_last_ai_overrides'),
            'last_final_overrides': meta.get('_last_final_overrides')
        }
        return jsonify({'status': 'success', 'preview': preview}), 200
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/export-pdf', methods=['POST'])
def export_pdf():
    try:
        content_type = (request.content_type or '').lower()
        # support JSON body or multipart/form-data (FormData from the frontend)
        if content_type.startswith('application/json'):
            payload = request.get_json()
            data = payload.get('data', [])
            overrides = payload.get('overrides')
            email = payload.get('email')
            title = payload.get('title', 'IoT Report')
            description = payload.get('description', '')
            observation = payload.get('observation', '')
            generated_by = payload.get('generated_by', '')
            logo_file = None
        else:
            # form / multipart
            data_raw = request.form.get('data')
            data = []
            if data_raw:
                # try to parse as JSON first, fallback to pandas reader
                try:
                    data = json.loads(data_raw)
                except Exception:
                    try:
                        data = pd.read_json(data_raw).to_dict(orient='records')
                    except Exception:
                        data = []

            email = request.form.get('email')
            title = request.form.get('title', 'IoT Report')
            description = request.form.get('description', '')
            observation = request.form.get('observation', '')
            generated_by = request.form.get('generated_by', '')
            logo_file = request.files.get('logo')
            overrides_raw = request.form.get('overrides')
            overrides = None
            if overrides_raw:
                try:
                    overrides = json.loads(overrides_raw)
                except Exception:
                    # sometimes frontends double-stringify or send a bare string
                    try:
                        # strip surrounding quotes if present and try again
                        s = overrides_raw
                        if isinstance(s, bytes):
                            s = s.decode('utf-8', errors='ignore')
                        s = s.strip('"')
                        overrides = json.loads(s)
                    except Exception:
                        overrides = None

        db_name = None
        table_name = None
        if content_type.startswith('application/json'):
            db_name = payload.get('db') or payload.get('db_name')
            table_name = payload.get('table') or payload.get('table_name')
        else:
            db_name = request.form.get('db') or request.form.get('db_name')
            table_name = request.form.get('table') or request.form.get('table_name')

        start_date = None
        end_date = None
        date_column = None
        time_grain = None
        if content_type.startswith('application/json'):
            start_date = payload.get('start_date') or payload.get('start')
            end_date = payload.get('end_date') or payload.get('end')
            date_column = payload.get('date_column') or payload.get('dateCol')
            time_grain = payload.get('time_grain') or payload.get('timeGrain')
        else:
            start_date = request.form.get('start_date') or request.form.get('start')
            end_date = request.form.get('end_date') or request.form.get('end')
            date_column = request.form.get('date_column') or request.form.get('dateCol')
            time_grain = request.form.get('time_grain') or request.form.get('timeGrain')

        if (not data or len(data) == 0) and db_name and table_name:
            rows = db_service.fetch_rows_for_analysis(db_name, table_name, start_date, end_date, date_column, limit=1000)
            data = rows if rows else []

        # DEBUG: print summary of received payload to server logs for troubleshooting
        try:
            print(f"export-pdf: received data_len={len(data) if data is not None else 'None'}, overrides_type={type(overrides).__name__ if overrides is not None else 'None'}")
        except Exception:
            pass

        logo_path = None
        if logo_file:
            logo_path = os.path.join(__import__('tempfile').gettempdir(), logo_file.filename)
            logo_file.save(logo_path)

        if len(data) > 10000:
            temp_csv = __import__('tempfile').NamedTemporaryFile(delete=False, suffix='.csv')
            import pandas as _pd
            _pd.DataFrame(data).to_csv(temp_csv.name, index=False)
            return send_file(temp_csv.name, as_attachment=True, download_name='iot_data.csv')

        pdf_buffer = pdf_service.generate_pdf(
            data,
            title=title,
            description=description,
            observation=observation,
            logo_path=logo_path,
            page_size='A4',
            generated_by=generated_by,
            overrides=overrides
        )

        if email:
            email_service.send_email_with_attachment(email, pdf_buffer)

        return send_file(pdf_buffer, as_attachment=True, download_name='iot_report.pdf', mimetype='application/pdf')
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/api/fetch-table', methods=['GET'])
def fetch_table():
    db_name = request.args.get('db') or request.args.get('db_name')
    table_name = request.args.get('table') or request.args.get('table_name')
    start_date = request.args.get('start_date') or request.args.get('start')
    end_date = request.args.get('end_date') or request.args.get('end')
    date_column = request.args.get('date_column') or request.args.get('dateCol')
    time_grain = request.args.get('time_grain') or request.args.get('timeGrain')
    if not db_service.valid_identifier(db_name) or not db_service.valid_identifier(table_name):
        return jsonify({'status': 'error', 'message': 'Invalid db/table name'}), 400
    try:
        rows = db_service.fetch_rows_for_analysis(db_name, table_name, start_date, end_date, date_column, limit=50)
        return jsonify({'status': 'success', 'data': rows})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

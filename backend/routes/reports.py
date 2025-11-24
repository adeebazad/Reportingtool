from flask import Blueprint, request, jsonify, send_file
from services import templates_service, pdf_service, email_service, db_service
import json
import os
import pandas as pd

bp = Blueprint('reports', __name__, url_prefix='/api')

# ----------------
# Templates
# ----------------
@bp.route('/templates', methods=['GET'])
def list_templates():
    try:
        t = templates_service.list_templates()
        return jsonify({'status': 'success', 'templates': t})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/templates', methods=['POST'])
def create_template():
    try:
        payload = request.get_json(force=True)
        t = templates_service.create_template(payload)
        return jsonify({'status': 'success', 'template': t})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@bp.route('/templates/<template_id>', methods=['GET'])
def get_template(template_id):
    try:
        t = templates_service.get_template(template_id)
        return jsonify({'status': 'success', 'template': t})
    except FileNotFoundError:
        return jsonify({'status': 'error', 'message': 'not found'}), 404
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/templates/<template_id>', methods=['DELETE'])
def delete_template(template_id):
    try:
        ok = templates_service.delete_template(template_id)
        return jsonify({'status': 'success', 'deleted': ok})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ----------------
# PDF Export
# ----------------
@bp.route('/export-pdf', methods=['POST'])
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
        
        print(f"DEBUG: export_pdf received overrides: {json.dumps(overrides, indent=2) if overrides else 'None'}")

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

        logo_path = None
        if logo_file:
            logo_path = os.path.join(__import__('tempfile').gettempdir(), logo_file.filename)
            logo_file.save(logo_path)

        if len(data) > 10000:
            temp_csv = __import__('tempfile').NamedTemporaryFile(delete=False, suffix='.csv')
            pd.DataFrame(data).to_csv(temp_csv.name, index=False)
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

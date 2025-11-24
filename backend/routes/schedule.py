from flask import Blueprint, request, jsonify
from services import scheduler_service

bp = Blueprint('schedule', __name__, url_prefix='/api')

@bp.route('/schedule', methods=['POST'])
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


@bp.route('/schedule', methods=['GET'])
def list_schedules():
    try:
        jobs = scheduler_service.list_jobs()
        return jsonify({'status': 'success', 'jobs': jobs})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/schedule/<job_id>', methods=['DELETE'])
def delete_schedule(job_id):
    try:
        ok = scheduler_service.delete_job(job_id)
        return jsonify({'status': 'success', 'deleted': ok})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/schedule/<job_id>/run', methods=['POST'])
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


@bp.route('/schedule/<job_id>/preview', methods=['GET'])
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

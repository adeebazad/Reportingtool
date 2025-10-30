import os
import json
import time
from datetime import datetime
from typing import Dict, Any, Optional
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.cron import CronTrigger
from .email_service import send_email_with_attachment
from .pdf_service import generate_pdf
from .db_service import fetch_rows_for_analysis
from . import templates_service
import importlib
import logging

JOBS_FILE = os.path.join(os.path.dirname(__file__), '..', 'scheduled_jobs.json')
# Allow overriding the outputs directory via env var (useful in containers)
OUTPUTS_DIR = os.environ.get('SCHEDULED_OUTPUTS_DIR') or os.path.join(os.path.dirname(__file__), '..', 'scheduled_outputs')
os.makedirs(OUTPUTS_DIR, exist_ok=True)

logger = logging.getLogger(__name__)

try:
    # Python 3.9+ zoneinfo preferred
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

# Allow configuring scheduler timezone via env var SCHEDULER_TZ (e.g. 'Asia/Kolkata' or 'UTC')
SCHEDULER_TZ = os.environ.get('SCHEDULER_TZ', 'UTC')
if ZoneInfo is not None:
    try:
        TZ = ZoneInfo(SCHEDULER_TZ)
    except Exception:
        TZ = None
else:
    TZ = None

if TZ is not None:
    scheduler = BackgroundScheduler(timezone=TZ)
else:
    # fallback to default (APSheduler will use its internal default)
    scheduler = BackgroundScheduler()


def _persist_jobs(jobs: Dict[str, Any]):
    try:
        with open(JOBS_FILE, 'w', encoding='utf-8') as f:
            json.dump(jobs, f, indent=2, default=str)
    except Exception as e:
        logger.exception('Failed to persist jobs: %s', e)


def _load_jobs() -> Dict[str, Any]:
    if not os.path.exists(JOBS_FILE):
        return {}
    try:
        with open(JOBS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def start():
    if not scheduler.running:
        scheduler.start()
        # restore persisted jobs (they will re-schedule on start)
        jobs = _load_jobs()
        for jid, meta in jobs.items():
            try:
                schedule_job_from_meta(jid, meta)
            except Exception:
                logger.exception('Failed to restore job %s', jid)


def schedule_job_from_meta(jid: str, meta: Dict[str, Any]):
    # meta may contain type: 'once' / 'daily' / 'event'
    jtype = meta.get('type')
    if jtype == 'once':
        run_at = meta.get('run_at')
        if not run_at:
            raise ValueError('run_at missing for once job')
        dt = datetime.fromisoformat(run_at)
        # If naive datetime, attach configured timezone (SCHEDULER_TZ) so scheduling is deterministic
        if dt.tzinfo is None and TZ is not None:
            dt = dt.replace(tzinfo=TZ)
        scheduler.add_job(_run_and_email, DateTrigger(run_date=dt), args=[meta], id=jid, replace_existing=True)
    elif jtype == 'daily':
        # meta must include hour, minute
        hour = meta.get('hour', 0)
        minute = meta.get('minute', 0)
        # For daily jobs we schedule two tasks:
        # 1) generator job that runs 'advance_minutes' (default 5) before the send time and stores a PDF
        # 2) sender job that runs at the configured hour:minute and emails the stored PDF
        advance = int(meta.get('advance_minutes', 5))
        # compute generator time (hour/minute) adjusted by -advance minutes
        from datetime import timedelta
        gen_minute = minute - advance
        gen_hour = hour
        # adjust if negative
        while gen_minute < 0:
            gen_minute += 60
            gen_hour = (gen_hour - 1) % 24

        gen_id = f"{jid}_gen"
        send_id = jid
        # schedule generator
        if TZ is not None:
            scheduler.add_job(_generate_and_store, CronTrigger(hour=gen_hour, minute=gen_minute, timezone=TZ), args=[meta], id=gen_id, replace_existing=True)
            scheduler.add_job(_send_stored_or_generate, CronTrigger(hour=hour, minute=minute, timezone=TZ), args=[meta], id=send_id, replace_existing=True)
        else:
            scheduler.add_job(_generate_and_store, CronTrigger(hour=gen_hour, minute=gen_minute), args=[meta], id=gen_id, replace_existing=True)
            scheduler.add_job(_send_stored_or_generate, CronTrigger(hour=hour, minute=minute), args=[meta], id=send_id, replace_existing=True)
        # persist the generated job id so delete/restore can handle both
        meta['_gen_job_id'] = gen_id
        meta['_send_job_id'] = send_id
    elif jtype == 'event':
        # poller: run every N minutes and check for new data
        interval_min = meta.get('interval_min', 5)
        scheduler.add_job(_poll_for_event, 'interval', minutes=interval_min, args=[meta], id=jid, replace_existing=True)
    else:
        raise ValueError('unknown job type')


def schedule_job(meta: Dict[str, Any]) -> str:
    jid = meta.get('id') or f"job_{int(time.time())}"
    meta['id'] = jid
    schedule_job_from_meta(jid, meta)
    # persist
    jobs = _load_jobs()
    jobs[jid] = meta
    _persist_jobs(jobs)
    return jid


def _stored_pdf_path_for_meta(meta: Dict[str, Any]) -> str:
    jid = meta.get('id')
    return os.path.join(OUTPUTS_DIR, f"{jid}.pdf")


def _generate_and_store(meta: Dict[str, Any]):
    """Generate the PDF for the meta and store it to disk for later sending."""
    try:
        db = meta.get('db')
        table = meta.get('table')
        start = meta.get('start')
        end = meta.get('end')
        date_col = meta.get('date_column')
        title = meta.get('title', 'Scheduled IoT Report')
        # allow template id in meta; if present, load template and use its overrides
        overrides = meta.get('overrides') or {}
        template_id = meta.get('template_id') or meta.get('template')
        if template_id:
            try:
                tpl = templates_service.get_template(template_id)
                # merge template into overrides but keep meta overrides taking precedence
                merged = {**tpl, **overrides}
                overrides = merged
            except Exception:
                # ignore template load errors and proceed with meta overrides
                pass

        # Prefer pre-fetched data in meta['data'] when provided (useful for testing/UI-driven jobs)
        if isinstance(meta.get('data'), list) and meta.get('data'):
            rows = meta.get('data')
        else:
            rows = fetch_rows_for_analysis(db, table, start, end, date_col, limit=meta.get('limit', 50))

        # Optionally run AI analysis to produce exec_summary/metrics/recommendations
        use_ai = meta.get('use_ai', True)
        ai_overrides = {}
        try:
            if use_ai and rows:
                # import ai_service lazily to avoid heavy imports at module load
                ai_service = importlib.import_module('services.ai_service')
                ai_res = ai_service.analyze_with_ai(rows)
                # ai_service.analyze_with_ai returns {'overrides': {...}} or may return the overrides directly
                if isinstance(ai_res, dict):
                    # support both shapes
                    if 'overrides' in ai_res and isinstance(ai_res.get('overrides'), dict):
                        ai_overrides = ai_res.get('overrides') or {}
                    else:
                        # some code paths may return the overrides directly
                        ai_overrides = ai_res
                else:
                    ai_overrides = {}
        except Exception:
            logger.exception('AI analysis failed for job %s; continuing without AI outputs', meta.get('id'))
        # determine if overrides/template already include non-empty 'sections'
        tpl_sections = None
        if isinstance(overrides, dict) and isinstance(overrides.get('sections'), list) and overrides.get('sections'):
            tpl_sections = overrides.get('sections')

        # - If template/overrides contain non-empty 'sections', append AI outputs as separate sections
        # - Else, merge AI outputs (exec_summary, metrics, recommendations) into top-level overrides
        final_overrides = overrides or {}
        if ai_overrides:
            logger.info('Job %s: AI overrides keys=%s', meta.get('id'), list(ai_overrides.keys()))
            if tpl_sections is not None:
                # append AI textual summary, metrics and recommendations into sections
                try:
                    if ai_overrides.get('exec_summary'):
                        tpl_sections.append({'title': 'Executive Summary', 'type': 'text', 'body': ai_overrides.get('exec_summary')})
                    if ai_overrides.get('metrics'):
                        tpl_sections.append({'title': 'Performance Metrics', 'type': 'metrics', 'metrics': ai_overrides.get('metrics')})
                    if ai_overrides.get('recommendations'):
                        tpl_sections.append({'title': 'Recommendations', 'type': 'recommendations', 'recommendations': ai_overrides.get('recommendations')})
                except Exception:
                    logger.exception('Failed to append AI sections for job %s', meta.get('id'))
                final_overrides['sections'] = tpl_sections
            else:
                # top-level merge; meta overrides take precedence over AI outputs
                merged = {**ai_overrides, **final_overrides}
                final_overrides = merged

        # persist the AI and final overrides into the job meta for debugging/inspection
        try:
            jobs = _load_jobs()
            if meta.get('id') in jobs:
                jobs[meta['id']]['_last_ai_overrides'] = ai_overrides
                jobs[meta['id']]['_last_final_overrides'] = final_overrides
                _persist_jobs(jobs)
        except Exception:
            logger.exception('Failed to persist AI overrides for job %s', meta.get('id'))

        pdf_buf = generate_pdf(rows, title=title, overrides=final_overrides, generated_by=meta.get('created_by', 'scheduler'))
        path = _stored_pdf_path_for_meta(meta)
        with open(path, 'wb') as f:
            f.write(pdf_buf.getvalue())
        # persist the stored path into job meta
        jobs = _load_jobs()
        if meta.get('id') in jobs:
            jobs[meta['id']]['_stored_pdf'] = path
            _persist_jobs(jobs)
    except Exception:
        logger.exception('Failed to generate and store PDF for job %s', meta.get('id'))


def _send_stored_or_generate(meta: Dict[str, Any]):
    """Send stored PDF if available, otherwise generate on-the-fly and email it."""
    try:
        email = meta.get('email')
        if not email:
            logger.warning('No email configured for job %s', meta.get('id'))
            return

        jobs = _load_jobs()
        stored = None
        if meta.get('id') in jobs:
            stored = jobs[meta['id']].get('_stored_pdf')

        if stored and os.path.exists(stored):
            # load bytes and send
            from io import BytesIO
            with open(stored, 'rb') as f:
                buf = BytesIO(f.read())
            send_email_with_attachment(email, buf, subject=meta.get('title', 'Scheduled IoT Report'))
            return

        # fallback: generate now and send
        db = meta.get('db')
        table = meta.get('table')
        start = meta.get('start')
        end = meta.get('end')
        date_col = meta.get('date_column')
        title = meta.get('title', 'Scheduled IoT Report')
        overrides = meta.get('overrides') or {}
        template_id = meta.get('template_id') or meta.get('template')
        if template_id:
            try:
                tpl = templates_service.get_template(template_id)
                merged_tpl = {**tpl, **overrides}
                overrides = merged_tpl
            except Exception:
                logger.exception('Failed to load template %s for job %s', template_id, meta.get('id'))

        # allow meta to include pre-fetched data (useful for testing or UI-driven jobs)
        if isinstance(meta.get('data'), list) and meta.get('data'):
            rows = meta.get('data')
        else:
            rows = fetch_rows_for_analysis(db, table, start, end, date_col, limit=meta.get('limit', 1000))

        # Run AI analysis for fallback generation as well
        try:
            use_ai = meta.get('use_ai', True)
            ai_overrides = {}
            if use_ai and rows:
                ai_service = importlib.import_module('services.ai_service')
                ai_res = ai_service.analyze_with_ai(rows)
                if isinstance(ai_res, dict):
                    ai_over = ai_res.get('overrides') if 'overrides' in ai_res else ai_res
                    if isinstance(ai_over, dict) and ai_over:
                        # merge AI outputs; meta overrides take precedence
                        overrides = {**ai_over, **overrides}
                        ai_overrides = ai_over
                        # persist for debugging
                        try:
                            jobs = _load_jobs()
                            if meta.get('id') in jobs:
                                jobs[meta['id']]['_last_ai_overrides'] = ai_overrides
                                jobs[meta['id']]['_last_final_overrides'] = overrides
                                _persist_jobs(jobs)
                        except Exception:
                            logger.exception('Failed to persist AI overrides for job %s', meta.get('id'))
        except Exception:
            logger.exception('AI analysis failed in sender fallback for job %s; continuing without AI outputs', meta.get('id'))

        pdf_buf = generate_pdf(rows, title=title, overrides=overrides, generated_by=meta.get('created_by', 'scheduler'))
        send_email_with_attachment(email, pdf_buf, subject=meta.get('title', 'Scheduled IoT Report'))
    except Exception:
        logger.exception('Failed to send stored or generated PDF for job %s', meta.get('id'))


def _poll_for_event(meta: Dict[str, Any]):
    # check table for newer timestamp
    db = meta.get('db')
    table = meta.get('table')
    date_col = meta.get('date_column')
    last_seen = meta.get('last_seen')
    try:
        rows = fetch_rows_for_analysis(db, table, limit=1, date_column=date_col)
        if not rows:
            return
        newest = rows[0].get(date_col)
        if newest and (not last_seen or newest != last_seen):
            # update meta and run
            meta['last_seen'] = newest
            try:
                _run_and_email(meta)
                # persist updated last_seen
                jobs = _load_jobs()
                jobs[meta['id']] = meta
                _persist_jobs(jobs)
            except Exception:
                logger.exception('Failed to run and email for event poll')
    except Exception:
        logger.exception('Failed to fetch rows for event poll')
    except Exception:
        logger.exception('event poll failed for %s.%s', db, table)


def _run_and_email(meta: Dict[str, Any]):
    try:
        db = meta.get('db')
        table = meta.get('table')
        start = meta.get('start')
        end = meta.get('end')
        date_col = meta.get('date_column')
        email = meta.get('email')
        title = meta.get('title', 'Scheduled IoT Report')
        overrides = meta.get('overrides')

        # Prefer meta['data'] if provided (for testing); otherwise fetch from DB
        if isinstance(meta.get('data'), list) and meta.get('data'):
            rows = meta.get('data')
        else:
            rows = fetch_rows_for_analysis(db, table, start, end, date_col, limit=meta.get('limit', 10))

        # If no overrides present or use_ai requested, call AI analyzer to produce overrides
        try:
            use_ai = meta.get('use_ai', True)
            if use_ai and rows:
                ai_service = importlib.import_module('services.ai_service')
                ai_res = ai_service.analyze_with_ai(rows)
                if isinstance(ai_res, dict):
                    ai_over = ai_res.get('overrides') if 'overrides' in ai_res else ai_res
                    if isinstance(ai_over, dict) and ai_over:
                        # merge into overrides (meta overrides take precedence)
                        merged = {**ai_over, **(overrides or {})}
                        overrides = merged
                        # persist for debugging
                        try:
                            jobs = _load_jobs()
                            if meta.get('id') in jobs:
                                jobs[meta['id']]['_last_ai_overrides'] = ai_over
                                jobs[meta['id']]['_last_final_overrides'] = overrides
                                _persist_jobs(jobs)
                        except Exception:
                            logger.exception('Failed to persist AI overrides for job %s', meta.get('id'))
        except Exception:
            logger.exception('AI analysis failed in _run_and_email for job %s; continuing without AI outputs', meta.get('id'))

        pdf = generate_pdf(rows, title=title, overrides=overrides, generated_by=meta.get('created_by', 'scheduler'))
        if email:
            send_email_with_attachment(email, pdf)
    except Exception:
        logger.exception('Failed to run scheduled job %s', meta.get('id'))


def list_jobs() -> Dict[str, Any]:
    return _load_jobs()


def delete_job(jid: str) -> bool:
    # Remove both send and generator jobs if present
    jobs = _load_jobs()
    meta = jobs.get(jid)
    if meta:
        gen_id = meta.get('_gen_job_id')
        if gen_id:
            try:
                scheduler.remove_job(gen_id)
            except Exception:
                pass
        # also try to remove the primary job
        try:
            scheduler.remove_job(jid)
        except Exception:
            pass
        # remove stored pdf if exists
        stored = meta.get('_stored_pdf')
        if stored and os.path.exists(stored):
            try:
                os.remove(stored)
            except Exception:
                pass
        # remove from persisted jobs
        del jobs[jid]
        _persist_jobs(jobs)
        return True
    else:
        # fallback: try to remove job id only
        try:
            scheduler.remove_job(jid)
        except Exception:
            pass
        return False
    
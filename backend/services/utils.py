import json
import re
from datetime import datetime

def make_serializable(obj):
    if obj is None:
        return None
    if isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, datetime):
        return obj.isoformat()
    try:
        import pandas as _pd
        if isinstance(obj, _pd.Timestamp):
            return obj.isoformat()
        if getattr(obj, "__class__", None) is getattr(_pd, 'NaT', None).__class__:
            return None
    except Exception:
        pass
    try:
        import numpy as _np
        if isinstance(obj, (_np.integer, _np.floating)):
            return obj.item()
        if isinstance(obj, _np.ndarray):
            return obj.tolist()
    except Exception:
        pass
    if isinstance(obj, dict):
        return {k: make_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [make_serializable(v) for v in obj]
    try:
        return str(obj)
    except Exception:
        return None


def extract_json_from_text(s: str):
    # direct parse
    try:
        return json.loads(s)
    except Exception:
        pass

    # look for triple-fence JSON blocks
    m = re.search(r"```(?:json)?\n(.*?)```", s, re.S)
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
                        next_start = s.find('{', start+1)
                        if next_start == -1:
                            break
                        start = next_start
                        stack = []
    return None


def normalize_llm_output(obj: dict):
    """Normalize diverse LLM outputs into canonical overrides.

    Returns a dict with keys:
      - exec_summary: str
      - alert_summary: str
      - recommendations: list[str]
      - metrics: dict (small, concise set of numeric/summary metrics)

    This function prefers placing quantitative values inside `metrics` and avoids
    promoting full samples or raw columns to top-level keys.
    """
    overrides = {"exec_summary": "", "alert_summary": "", "recommendations": [], "metrics": {}}
    if not isinstance(obj, dict):
        overrides["exec_summary"] = str(obj)
        return overrides

    # canonicalize keys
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
        for nk, (orig, val) in norm_map.items():
            for m in matches:
                if m in nk:
                    return (orig, val)
        return (None, None)

    exec_key, exec_val = pick_key(['exec_summary', 'executive_summary', 'executive', 'summary'])
    alert_key, alert_val = pick_key(['alert_summary', 'alerts', 'alert'])
    metrics_key, metrics_val = pick_key(['metrics', 'performance_metrics', 'performance'])
    rec_key, rec_val = pick_key(['recommendations', 'recommendation', 'recs', 'suggestions'])
    sections_key, sections_val = pick_key(['sections', 'report_sections'])

    if sections_val is not None and isinstance(sections_val, list):
        overrides['sections'] = sections_val

    if exec_val is not None:
        overrides['exec_summary'] = exec_val if isinstance(exec_val, str) else json.dumps(exec_val)
    if alert_val is not None:
        overrides['alert_summary'] = alert_val if isinstance(alert_val, str) else json.dumps(alert_val)

    norm_recs = []
    if rec_val is not None:
        if isinstance(rec_val, list):
            for r in rec_val:
                norm_recs.append(str(r))
        elif isinstance(rec_val, str):
            parts = [ln.strip('-• \t') for ln in re.split(r"[\r\n]+", rec_val) if ln.strip()]
            if len(parts) > 1:
                norm_recs.extend(parts)
            else:
                norm_recs = [rec_val]
        else:
            norm_recs = [json.dumps(rec_val)]
    overrides['recommendations'] = norm_recs

    metrics_obj = {}
    if isinstance(metrics_val, dict):
        metrics_obj = metrics_val
    elif isinstance(metrics_val, str):
        for ln in metrics_val.splitlines():
            if ':' in ln:
                k, v = ln.split(':', 1)
                metrics_obj[k.strip().replace(' ', '_').lower()] = v.strip()
    else:
        for k, v in obj.items():
            if isinstance(v, dict) and ('metric' in k.lower() or 'performance' in k.lower()):
                metrics_obj.update(v)

    # Convert metrics_obj into the compact metrics dict
    if isinstance(metrics_obj, dict):
        for k, v in metrics_obj.items():
            key = str(k)
            # normalize key name
            nk = key.strip().lower().replace(' ', '_').replace('-', '_')
            if isinstance(v, str):
                vs = v.strip().replace(',', '')
                try:
                    if '.' in vs:
                        nv = float(vs)
                    else:
                        nv = int(vs)
                    overrides['metrics'][nk] = nv
                    continue
                except Exception:
                    pass
            # leave non-numeric as-is
            overrides['metrics'][nk] = v

    # capture a small set of canonical top-level numeric keys into metrics
    canonical_keys = {
        'totaldevices', 'activedevices', 'criticalalerts', 'warningalerts',
        'dataaccuracy', 'totalrecords', 'total_records', 'data_accuracy'
    }
    for k, v in obj.items():
        kl = k.lower().replace(' ', '_').replace('-', '_')
        if kl in ('exec_summary', 'executive_summary', 'alert_summary', 'alerts', 'metrics', 'recommendations', 'recs'):
            continue
        if kl in canonical_keys and isinstance(v, (int, float, str)):
            # coerce numeric-like strings
            if isinstance(v, str):
                vs = v.strip().replace(',', '')
                try:
                    if '.' in vs:
                        nv = float(vs)
                    else:
                        nv = int(vs)
                    overrides['metrics'][kl] = nv
                    continue
                except Exception:
                    pass
            overrides['metrics'][kl] = v

    return overrides

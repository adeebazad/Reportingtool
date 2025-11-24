import time
import hashlib
import json
try:
    from openai import OpenAI  # optional: only required when HF_API_TOKEN is present
except Exception:
    OpenAI = None

from .utils import extract_json_from_text, normalize_llm_output
from config import HF_API_TOKEN, HF_MODEL, AI_CACHE_TTL

# simple in-module cache
CACHE = {}


def _sanitize_overrides(overrides: dict):
    """Remove raw/tabular data and normalize keys before returning to UI.

    Ensures the AI output never contains full samples or arrays of records. Mutates and returns the dict.
    """
    if not isinstance(overrides, dict):
        return overrides

    forbidden = {"sample", "data", "rows", "records", "raw", "full_sample", "_sample"}
    for k in list(overrides.keys()):
        kl = k.lower()
        if kl in forbidden:
            del overrides[k]
            continue
        
        # Allow 'sections' to pass through
        if kl == 'sections':
            continue

        v = overrides.get(k)
        if isinstance(v, list) and v and isinstance(v[0], dict):
            # likely a list of records / sample — remove it
            del overrides[k]

    # normalize some possible key variants
    if 'execsummary' in overrides and 'exec_summary' not in overrides:
        overrides['exec_summary'] = overrides.pop('execsummary')
    if 'executive_summary' in overrides and 'exec_summary' not in overrides:
        overrides['exec_summary'] = overrides.pop('executive_summary')

    # Ensure exec_summary does not contain raw columns or sample dumps
    es = overrides.get('exec_summary')
    if isinstance(es, str):
        # remove any 'Columns:' or 'Sample:' blocks
        import re as _re
        es = _re.sub(r"Columns:.*", "", es, flags=_re.S)
        es = _re.sub(r"Sample:.*", "", es, flags=_re.S)
        # remove long JSON-like brackets
        es = _re.sub(r"\[\{.*\}\]", "", es, flags=_re.S)
        # truncate to a reasonable length
        if len(es) > 400:
            es = es.strip()[:380].rsplit('.', 1)[0] + '.'
        overrides['exec_summary'] = es.strip()

    return overrides


def _compute_data_stats(data):
    """Compute basic statistics for numeric columns, excluding IDs and coordinates."""
    if not data:
        return {}
    
    cols = list(data[0].keys())
    stats = {}
    
    # Columns to exclude from statistical analysis
    exclude_suffixes = ('id', '_id', 'code', 'lat', 'lon', 'latitude', 'longitude', 'uuid', 'guid', 'number', 'utc', 'timestamp', 'date', 'time', 'cnt', 'count')
    
    for c in cols:
        # Skip technical columns
        if c.lower().endswith(exclude_suffixes) or c.lower() in exclude_suffixes:
            continue
            
        vals = []
        for r in data:
            v = r.get(c)
            try:
                # Handle potential None/empty values
                if v is None or v == "":
                    continue
                vn = float(v)
                if vn == vn:  # check for nan
                    vals.append(vn)
            except Exception:
                continue
                
        if vals:
            stats[c] = {
                'count': len(vals),
                'mean': sum(vals) / len(vals),
                'min': min(vals),
                'max': max(vals)
            }
    return stats

def _local_fallback_analysis(data):
    """Perform a cheap, deterministic analysis on the data when AI client is unavailable.

    Produces the same keys shape as the LLM-driven path so callers can render a report.
    """
    if not isinstance(data, list) or not data:
        return {"sections": []}

    cols = list(data[0].keys())
    total_records = len(data)

    # compute simple numeric aggregates
    numeric_stats = _compute_data_stats(data)
    
    # Convert to list for sorting
    numeric_cols = [(k, v) for k, v in numeric_stats.items()]

    # pick top 4 by variance (approx using range)
    numeric_cols.sort(key=lambda t: (t[1]['max'] - t[1]['min']), reverse=True)
    top = numeric_cols[:4]

    # concise executive summary (no samples or raw rows)
    exec_parts = [f"Processed {total_records} records across {len(cols)} columns."]
    if top:
        highlights = []
        for c, stats in top:
            m = stats['mean']
            if m < 20:
                highlights.append(f"{c} average is low ({m:.2f})")
            elif m > 80:
                highlights.append(f"{c} average is high ({m:.2f})")
            else:
                highlights.append(f"{c} avg {m:.2f}")
        exec_parts.append("Key observations: " + "; ".join(highlights))

    exec_summary = " ".join(exec_parts)

    recs = []
    for c, stats in top:
        m = stats['mean']
        if m < 20:
            recs.append(f"{c}: low average ({m:.2f}). Check for missing data or sensor under-reporting.")
        elif m > 80:
            recs.append(f"{c}: high average ({m:.2f}). Investigate outliers or calibration issues.")
        else:
            recs.append(f"{c}: average {m:.2f}; monitor trend over time.")

    # canonical small metrics
    canonical = {
        'totalRecords': total_records,
        'numColumns': len(cols)
    }
    for c, stats in top:
        canonical[c] = round(stats['mean'], 2)

    # keep full metrics under a private key for debugging (sanitizer will remove it)
    full_metrics = {c: v for c, v in numeric_cols}

    return {
        "sections": [
            {
                "title": "Executive Summary",
                "type": "text",
                "content": exec_summary
            },
            {
                "title": "Key Metrics",
                "type": "metrics",
                "data": canonical
            },
            {
                "title": "Recommendations",
                "type": "list",
                "items": recs
            }
        ],
        "_full_metrics": full_metrics
    }


def analyze_with_ai(data):
    """Analyze tabular data using the configured HF router model.

    If the HF/OpenAI client or credentials are missing, falls back to a local deterministic analyzer
    so the endpoint remains usable during development.

    Returns a dict: { 'overrides': {...}, 'cached': bool }
    """
    if not data:
        raise ValueError("No data provided")

    # build cache key
    try:
        key_source = json.dumps(data, sort_keys=True)
    except Exception:
        key_source = str(data)
    cache_key = hashlib.sha256(key_source.encode()).hexdigest()
    if cache_key in CACHE and (time.time() - CACHE[cache_key][0]) < AI_CACHE_TTL:
        return {"overrides": CACHE[cache_key][1], "cached": True}

    # If HF token or model missing or OpenAI package not available, use local fallback
    if not HF_API_TOKEN or not HF_MODEL or OpenAI is None:
        print(f"DEBUG: Fallback triggered. HF_TOKEN={bool(HF_API_TOKEN)}, HF_MODEL={bool(HF_MODEL)}, OpenAI={OpenAI is not None}")
        result_json = _local_fallback_analysis(data)
        overrides = normalize_llm_output(result_json)
        # overrides = _sanitize_overrides(overrides) # User requested to remove overrides
        CACHE[cache_key] = (time.time(), overrides)
        return {"overrides": overrides, "cached": False}

    # proceed with real AI call
    print(f"DEBUG: Starting AI analysis with model {HF_MODEL}...")
    client = OpenAI(base_url="https://router.huggingface.co/v1", api_key=HF_API_TOKEN)
    
    # Calculate statistics to provide better context
    stats = _compute_data_stats(data)
    stats_str = json.dumps(stats, indent=2)
    
    summary = f"Columns: {list(data[0].keys())}\nSample: {data[:3]}\nStatistics:\n{stats_str}"
    
    system_prompt = (
        "You are a Senior Data Analyst & Business Intelligence Expert. Your goal is to provide high-value, actionable business insights based on the provided data summary and statistics."
        "The statistics provide distribution details (count, mean, min, max) for numeric columns. IGNORE technical columns like IDs, coordinates, or codes unless they are critical for context."
        "Focus on Key Performance Indicators (KPIs) such as Sales, Revenue, Profit, Quantity, Efficiency, or Performance Scores."
        "Return a JSON object with a single key 'sections', which is a list of report sections."
        "Each section object must have:"
        " - 'title': string (e.g. 'Executive Summary', 'Key Performance Indicators', 'Strategic Decisions & Recommendations')"
        " - 'type': string (one of: 'text', 'metrics', 'list')"
        " - 'content': string (for 'text' type). In the Executive Summary, provide a professional narrative. Do NOT just list stats. Explain WHAT the numbers mean for the business. (e.g. 'Revenue is strong, averaging $X, but high variance suggests inconsistency across regions.')."
        " - 'data': object (key-value pairs for 'metrics' type). Select ONLY the top 3-5 most critical business metrics. IMPORTANT: You MUST use descriptive keys that explain the value (e.g., 'Avg Temperature', 'Max Pressure', 'Total Sales'). Do NOT use raw column names like 'Temperature' or 'Sales'."
        " - 'items': array of strings (for 'list' type). REQUIRED. Provide specific, actionable recommendations based on TRENDS. Format each item as: 'Observation: [Trend/Pattern] -> Action: [Specific Decision]'. Example: 'Observation: High variance in Sales -> Action: Standardize sales training across regions to reduce disparity.'."
        "Do NOT include raw data arrays or mention 'Sample data'."
    )
    user_prompt = f"Data summary: {summary}"

    try:
        response = client.responses.create(
            model=HF_MODEL,
            instructions=system_prompt,
            input=user_prompt,
            temperature=0.2,
            max_output_tokens=1024
        )
        print("DEBUG: AI Request succeeded.", response, HF_MODEL)
    except Exception as e:
        print(f"DEBUG: AI Request FAILED: {e}")
        # # If the configured model is not chat-capable (common misconfiguration with HF model ids),
        # # fall back to the local analyzer instead of failing the whole request.
        # msg = str(e)
        # if 'not a chat model' in msg.lower() or 'not a chat-capable' in msg.lower():
        #     result_json = _local_fallback_analysis(data)
        #     overrides = normalize_llm_output(result_json)
        #     # overrides = _sanitize_overrides(overrides)
        #     CACHE[cache_key] = (time.time(), overrides)
        #     # include a small hint so callers/logs can surface why fallback was used
        #     return {"overrides": overrides, "cached": False, "fallback": "model_not_chat"}
        # # otherwise surface client errors clearly
        # raise RuntimeError(f"AI client request failed: {e}")

    # resp_error = getattr(response, "error", None)
    # resp_status = getattr(response, "status", None)
    # if resp_error:
    #     print(f"DEBUG: AI Response Error: {resp_error}")
    #     msg = getattr(resp_error, "message", str(resp_error))
    #     # If model is not chat-capable, fallback locally instead of failing the request
    #     if 'not a chat model' in msg.lower() or 'not a chat-capable' in msg.lower():
    #         result_json = _local_fallback_analysis(data)
    #         overrides = normalize_llm_output(result_json)
    #         # overrides = _sanitize_overrides(overrides)
    #         CACHE[cache_key] = (time.time(), overrides)
    #         return {"overrides": overrides, "cached": False, "fallback": "model_not_chat"}
    #     raise RuntimeError(f"AI model error: {msg}")
    # if resp_status and resp_status not in ("succeeded", "completed"):
    #     # if status indicates failure, surface it
    #     raise RuntimeError(f"AI response status: {resp_status}")

    text = getattr(response, "output_text", None) or ""
    clean_text = text.strip()
    print("DEBUG: AI Response Text:", clean_text)
    parsed = extract_json_from_text(clean_text)
    if parsed is None:
        result_json = {"exec_summary": clean_text[:800], "metrics": {}, "recommendations": []}
    else:
        result_json = parsed

    overrides = normalize_llm_output(result_json)
    overrides = _sanitize_overrides(overrides)
    CACHE[cache_key] = (time.time(), overrides)
    return {"overrides": overrides, "cached": False}

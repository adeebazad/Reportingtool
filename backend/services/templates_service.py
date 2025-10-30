import os
import json
import uuid
from typing import List, Dict

TEMPLATES_DIR = os.environ.get('TEMPLATES_DIR') or os.path.join(os.path.dirname(__file__), '..', 'templates')
TEMPLATES_DIR = os.path.abspath(TEMPLATES_DIR)
os.makedirs(TEMPLATES_DIR, exist_ok=True)


def _template_path(template_id: str) -> str:
    return os.path.join(TEMPLATES_DIR, f"{template_id}.json")


def list_templates() -> List[Dict]:
    out = []
    for fn in os.listdir(TEMPLATES_DIR):
        if not fn.endswith('.json'):
            continue
        fid = fn[:-5]
        try:
            out.append(get_template(fid))
        except Exception:
            continue
    return out


def get_template(template_id: str) -> Dict:
    p = _template_path(template_id)
    if not os.path.exists(p):
        raise FileNotFoundError("template not found")
    with open(p, 'r', encoding='utf-8') as f:
        return json.load(f)


def create_template(payload: Dict) -> Dict:
    tid = payload.get('id') or str(uuid.uuid4())
    payload['id'] = tid
    p = _template_path(tid)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2)
    return payload


def delete_template(template_id: str) -> bool:
    p = _template_path(template_id)
    if os.path.exists(p):
        os.remove(p)
        return True
    return False

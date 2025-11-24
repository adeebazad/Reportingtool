from flask import Blueprint, request, jsonify

bp = Blueprint('ai', __name__, url_prefix='/api')

@bp.route('/analyze-ai', methods=['POST'])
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

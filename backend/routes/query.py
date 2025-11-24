from flask import Blueprint, request, jsonify
from services import db_service

bp = Blueprint('query', __name__, url_prefix='/api')

@bp.route('/query', methods=['POST'])
def run_query():
    data = request.json or {}
    sql_query = data.get('query')
    # TODO: Add admin check here if this is intended for raw SQL
    try:
        result = db_service.run_query(sql_query)
        return jsonify({'status': 'success', 'data': result})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400

@bp.route('/databases', methods=['GET'])
def list_databases():
    try:
        dbs = db_service.list_databases()
        return jsonify(dbs)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/tables/<dbname>', methods=['GET'])
def list_tables(dbname):
    try:
        tables = db_service.list_tables(dbname)
        return jsonify({'database': dbname, 'tables': tables})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/columns/<dbName>/<tableName>', methods=['GET'])
def get_columns(dbName, tableName):
    try:
        cols = db_service.get_columns(dbName, tableName)
        return jsonify({'columns': cols})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@bp.route('/fetch-table', methods=['GET'])
def fetch_table():
    db_name = request.args.get('db') or request.args.get('db_name')
    table_name = request.args.get('table') or request.args.get('table_name')
    start_date = request.args.get('start_date') or request.args.get('start')
    end_date = request.args.get('end_date') or request.args.get('end')
    date_column = request.args.get('date_column') or request.args.get('dateCol')
    
    # Validation is now handled in db_service, but we can catch it early
    if not db_name or not table_name:
         return jsonify({'status': 'error', 'message': 'Missing db or table name'}), 400

    try:
        rows = db_service.fetch_rows_for_analysis(db_name, table_name, start_date, end_date, date_column, limit=50)
        return jsonify({'status': 'success', 'data': rows})
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

from flask import Blueprint, request, jsonify
from sqlalchemy import create_engine, inspect, text
import logging

bp = Blueprint("connection", __name__, url_prefix="/api/connection")
logger = logging.getLogger(__name__)

def get_engine(uri):
    """Create a SQLAlchemy engine from URI."""
    try:
        # Create engine with pool_recycle to prevent stale connections
        engine = create_engine(uri, pool_recycle=3600)
        return engine
    except Exception as e:
        raise ValueError(f"Invalid URI or connection failed: {str(e)}")

@bp.route("/test", methods=["POST"])
def test_connection():
    """Test if the provided URI can establish a connection."""
    data = request.json
    uri = data.get("uri")
    
    if not uri:
        return jsonify({"status": "error", "message": "URI is required"}), 400

    try:
        engine = get_engine(uri)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return jsonify({"status": "success", "message": "Connection successful!"})
    except Exception as e:
        logger.error(f"Connection test failed: {e}")
        return jsonify({"status": "error", "message": str(e)}), 400

@bp.route("/databases", methods=["POST"])
def list_databases():
    """List available databases (schemas) for the connection."""
    data = request.json
    uri = data.get("uri")
    
    if not uri:
        return jsonify({"status": "error", "message": "URI is required"}), 400

    try:
        engine = get_engine(uri)
        inspector = inspect(engine)
        # For MySQL/PostgreSQL, schema_names usually maps to databases/schemas
        schemas = inspector.get_schema_names()
        return jsonify({"status": "success", "databases": schemas})
    except Exception as e:
        logger.error(f"Failed to list databases: {e}")
        return jsonify({"status": "error", "message": str(e)}), 400

@bp.route("/tables", methods=["POST"])
def list_tables():
    """List tables for a specific database/schema."""
    data = request.json
    uri = data.get("uri")
    database = data.get("database")
    
    if not uri:
        return jsonify({"status": "error", "message": "URI is required"}), 400

    try:
        engine = get_engine(uri)
        inspector = inspect(engine)
        # If database is provided, use it as schema
        tables = inspector.get_table_names(schema=database) if database else inspector.get_table_names()
        return jsonify({"status": "success", "tables": tables})
    except Exception as e:
        logger.error(f"Failed to list tables: {e}")
        return jsonify({"status": "error", "message": str(e)}), 400

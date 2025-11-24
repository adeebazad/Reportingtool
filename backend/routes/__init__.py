"""Routes package for backend."""
from .query import bp as query_bp
from .ai import bp as ai_bp
from .reports import bp as reports_bp
from .schedule import bp as schedule_bp
from .connection import bp as connection_bp

__all__ = ["query_bp", "ai_bp", "reports_bp", "schedule_bp"]

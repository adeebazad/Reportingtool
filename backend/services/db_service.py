from .utils import make_serializable
from config import get_db_connection

import re


def valid_identifier(s):
    """
    Strictly validate database identifiers (table/column names).
    Only allows alphanumeric characters and underscores.
    """
    if not s or not isinstance(s, str):
        return False
    # prevent empty strings or strings starting with numbers if strict SQL mode
    return re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", s) is not None


def run_query(sql, params=None):
    """
    Execute a raw SQL query.
    WARNING: Only use this for admin/debug purposes or with strictly validated inputs.
    """
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        conn.close()


def list_databases():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SHOW DATABASES;")
            dbs = cursor.fetchall()
        return [{"name": d["Database"]} for d in dbs]
    finally:
        conn.close()


def list_tables(dbname):
    if not valid_identifier(dbname):
        raise ValueError("Invalid database name")
        
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Use backticks for safety, though valid_identifier should catch bad input
            cursor.execute(f"SHOW TABLES FROM `{dbname}`;")
            tables = cursor.fetchall()
        
        # The key in the result dict depends on the db name, e.g. "Tables_in_mydb"
        # We can just take the first value of each row
        return [list(t.values())[0] for t in tables]
    finally:
        conn.close()


def get_columns(dbName, tableName):
    if not valid_identifier(dbName) or not valid_identifier(tableName):
        raise ValueError("Invalid database or table name")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SHOW COLUMNS FROM `{dbName}`.`{tableName}`;")
            cols = cursor.fetchall()
        return [col["Field"] for col in cols]
    finally:
        conn.close()


def fetch_rows_for_analysis(db_name, table_name, start_date=None, end_date=None, date_column=None, limit=1000):
    if not valid_identifier(db_name) or not valid_identifier(table_name):
        raise ValueError("Invalid db/table name")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # detect date column if not provided
            def infer_date_col(dbn, tabn):
                # We already validated dbn and tabn
                cursor.execute(f"SHOW COLUMNS FROM `{dbn}`.`{tabn}`;")
                cols = cursor.fetchall()
                candidates = ['timestamp','ts','time','created_at','created','date','datetime']
                for c in cols:
                    name = c.get('Field', '').lower()
                    if name in candidates:
                        return c.get('Field')
                    for cand in candidates:
                        if cand in name:
                            return c.get('Field')
                return None

            params = []
            if (start_date or end_date) and not date_column:
                date_column = infer_date_col(db_name, table_name)

            # Base query - identifiers are safe due to validation
            sql = f"SELECT * FROM `{db_name}`.`{table_name}` WHERE 1=1"

            if date_column:
                if not valid_identifier(date_column):
                     raise ValueError("Invalid date column name")
                
                from datetime import datetime as _dt
                s = None
                e = None
                try:
                    s = _dt.fromisoformat(start_date) if start_date else None
                except Exception:
                    s = None
                try:
                    e = _dt.fromisoformat(end_date) if end_date else None
                except Exception:
                    e = None

                if s:
                    sql += f" AND `{date_column}` >= %s"
                    params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
                if e:
                    sql += f" AND `{date_column}` <= %s"
                    params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
            
            # Limit is an integer, safe to inject if casted, but let's use param or f-string with int cast
            sql += f" LIMIT {int(limit)};"
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
        return rows
    finally:
        conn.close()


def build_dataset_summary(records, max_sample=8):
    if not records:
        return {"columns": [], "sample": [], "numeric_stats": {}}
    cols = list(records[0].keys())
    sample = records[:max_sample]
    numeric_stats = {}
    for c in cols:
        vals = []
        for r in records:
            v = r.get(c)
            try:
                vnum = float(v)
                if not (vnum != vnum):
                    vals.append(vnum)
            except Exception:
                pass
        if vals:
            try:
                numeric_stats[c] = {
                    "count": len(vals),
                    "min": min(vals),
                    "max": max(vals),
                    "mean": sum(vals) / len(vals)
                }
            except Exception:
                pass
    return {"columns": cols, "sample": sample, "numeric_stats": numeric_stats}

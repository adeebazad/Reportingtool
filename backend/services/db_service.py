from .utils import make_serializable
from config import get_db_connection

import re


def valid_identifier(s):
    if not s or not isinstance(s, str):
        return False
    return re.match(r"^[A-Za-z0-9_]+$", s) is not None


def run_query(sql):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql)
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
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"USE `{dbname}`;")
            cursor.execute("SHOW TABLES;")
            tables = cursor.fetchall()
        key_name = f"Tables_in_{dbname}"
        return [t[key_name] for t in tables]
    finally:
        conn.close()


def get_columns(dbName, tableName):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SHOW COLUMNS FROM {dbName}.{tableName};")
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

            if date_column:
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

                sql = f"SELECT * FROM `{db_name}`.`{table_name}` WHERE 1=1"
                if s:
                    sql += " AND `{}` >= %s".format(date_column)
                    params.append(s.strftime('%Y-%m-%d %H:%M:%S'))
                if e:
                    sql += " AND `{}` <= %s".format(date_column)
                    params.append(e.strftime('%Y-%m-%d %H:%M:%S'))
                sql += f" LIMIT {limit};"
                cursor.execute(sql, params)
                rows = cursor.fetchall()
            else:
                sql = f"SELECT * FROM `{db_name}`.`{table_name}` LIMIT {limit};"
                cursor.execute(sql)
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

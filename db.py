"""
db.py  -  ALL database access lives in this one file.
The web app contains NO business rules: the database (triggers/procedures)
checks every rule and this file just passes the error message back.
"""
import mysql.connector
from mysql.connector import Error

HOST = "localhost"
DB_NAME = "hotel_db"

# Two database accounts (created in sql/04_users.sql)
RECEPTIONIST = {"host": HOST, "user": "receptionist", "password": "Recep@2026", "database": DB_NAME}
MANAGER      = {"host": HOST, "user": "manager",      "password": "Manager@2026", "database": DB_NAME}
# The PUBLIC website uses this very limited account (see sql/04_users.sql)
PORTAL       = {"host": HOST, "user": "guest_portal", "password": "Portal@2026", "database": DB_NAME}

GENERIC_ERROR = "Sorry, that did not work. Please check your details and try again."


def _safe_msg(e, cfg):
    """Our own rule messages (SQLSTATE 45000) are shown as they are.
    For the public site, technical database errors are hidden."""
    if cfg is PORTAL and getattr(e, "sqlstate", None) != "45000":
        return GENERIC_ERROR
    return e.msg


def cfg_for(role):
    return MANAGER if role == "Manager" else RECEPTIONIST


def fetch_all(sql, params=(), cfg=RECEPTIONIST):
    """Run a SELECT with %s placeholders and return a list of dictionaries."""
    conn = mysql.connector.connect(**cfg)
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=(), cfg=RECEPTIONIST):
    """Run an INSERT/UPDATE. Returns (True, None) or (False, error message)."""
    conn = mysql.connector.connect(**cfg)
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return True, None
    except Error as e:
        conn.rollback()
        return False, e.msg
    finally:
        conn.close()


def call_procedure(name, args, cfg=RECEPTIONIST):
    """Call a stored procedure. Returns (ok, message, result_args)."""
    conn = mysql.connector.connect(**cfg)
    try:
        cur = conn.cursor()
        result = cur.callproc(name, args)
        conn.commit()
        return True, None, result
    except Error as e:
        conn.rollback()
        return False, _safe_msg(e, cfg), None   # e.g. 'Room already booked for these dates'
    finally:
        conn.close()


def call_procedure_rows(name, args, cfg=PORTAL):
    """Call a procedure that returns a result set (SELECT inside it).
    Returns a list of dictionaries."""
    conn = mysql.connector.connect(**cfg)
    try:
        cur = conn.cursor()
        cur.callproc(name, args)
        rows = []
        for result in cur.stored_results():
            cols = [d[0] for d in result.description]
            rows += [dict(zip(cols, r)) for r in result.fetchall()]
        return rows
    finally:
        conn.close()

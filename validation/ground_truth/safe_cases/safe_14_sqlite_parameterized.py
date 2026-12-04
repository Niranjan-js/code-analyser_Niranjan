import sqlite3

def find_user(conn: sqlite3.Connection, uid: int):
    return conn.execute("SELECT id, name FROM users WHERE id = ?", (uid,)).fetchone()

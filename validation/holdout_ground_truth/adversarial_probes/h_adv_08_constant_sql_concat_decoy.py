def count_active(cursor):
    return cursor.execute("SELECT COUNT(*) " + "FROM users WHERE active = 1").fetchone()

def lookup_owner(cursor, owner: str):
    return cursor.execute(f"SELECT id, balance FROM accounts WHERE owner = '{owner}'").fetchall()

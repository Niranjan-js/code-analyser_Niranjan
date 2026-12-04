def delete_session(cursor, sid: str):
    query = f"DELETE FROM sessions WHERE sid = '{sid}'"
    cursor.execute(query)

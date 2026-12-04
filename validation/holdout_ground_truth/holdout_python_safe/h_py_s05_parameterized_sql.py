def get_orders(cursor, customer_id: int):
    return cursor.execute("SELECT id, total FROM orders WHERE customer = %s", (customer_id,)).fetchall()

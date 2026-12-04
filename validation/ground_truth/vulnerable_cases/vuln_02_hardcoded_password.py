DB_PASSWORD = "CorrectHorseBatteryStaple!"

def dsn() -> str:
    return f"postgres://admin:{DB_PASSWORD}@localhost/app"

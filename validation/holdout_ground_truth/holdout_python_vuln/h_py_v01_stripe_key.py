STRIPE_SECRET_KEY = "sk_live_holdout_5123456789"

def billing_headers() -> dict:
    return {"Authorization": f"Bearer {STRIPE_SECRET_KEY}"}

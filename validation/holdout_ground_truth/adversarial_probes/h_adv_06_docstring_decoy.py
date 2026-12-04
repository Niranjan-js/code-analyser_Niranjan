def security_guidelines() -> str:
    """
    Do not use eval(user_input), os.system(cmd), or API_KEY = "sk_live_example_999".
    """
    return "Never call eval(x) or pickle.loads(data) in request handlers."

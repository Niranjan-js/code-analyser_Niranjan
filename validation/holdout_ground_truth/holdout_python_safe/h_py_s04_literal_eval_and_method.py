import ast

def evaluate_model(model, raw_cfg: str, dataset):
    cfg = ast.literal_eval(raw_cfg)
    model.eval(dataset)
    return cfg

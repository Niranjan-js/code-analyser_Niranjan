class Model:
    def eval(self):
        return "eval-mode"

def prepare(m: Model):
    return m.eval()

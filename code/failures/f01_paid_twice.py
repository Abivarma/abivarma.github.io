"""The bank did the refund, but its reply was lost. The agent sees a timeout and does what it was told: it tries again."""
TITLE = "The customer is paid twice"
BUG, FIX = "missing idempotency", "idempotency key"


class Bank:
    def __init__(self):
        self.paid, self.receipts, self.calls = 0, {}, 0

    def refund(self, amount, key=None):
        self.calls += 1
        if key is not None and key in self.receipts:   # seen before? send the first receipt again
            return self.receipts[key]
        self.paid += amount
        receipt = f"receipt-{self.calls}"
        if key is not None:
            self.receipts[key] = receipt
        if self.calls == 1:
            raise TimeoutError("the reply was lost")
        return receipt


def agent(bank, order, amount, use_key):
    key = f"refund:{order}" if use_key else None       # the same order always gives the same key
    for _ in range(3):
        try:
            return bank.refund(amount, key)
        except TimeoutError:
            continue
    raise RuntimeError("gave up: send it to a person")


def run(use_key):
    bank = Bank()
    agent(bank, 4711, 500, use_key)
    return f"{bank.paid} paid, 500 owed"


def fails():
    return run(use_key=False)


def fixed():
    return run(use_key=True)

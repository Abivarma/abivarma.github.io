"""An old program wakes up and acts 500 times a minute. Who can stop it, and how fast?"""
TITLE = "Nobody can stop the agent"
BUG, FIX = "no kill switch", "kill switch with a rate limit"


class Gate:
    """Every action goes through this door. It is shut when in doubt."""

    def __init__(self, read_flag, per_minute=60):
        self.read_flag, self.per_minute = read_flag, per_minute
        self.times, self.shut = [], None

    def allow(self, now):
        if self.shut:                                  # once shut, it stays shut until a person opens it
            return False
        try:
            if self.read_flag() != "on":
                return False
        except Exception:                              # no flag, no action
            return False
        self.times = [t for t in self.times if now - t < 60]
        if len(self.times) >= self.per_minute:
            self.shut = "too many in one minute"
            return False
        self.times.append(now)
        return True


def runaway(gate=None, minutes=10, per_minute=500):
    done = 0
    for i in range(minutes * per_minute):
        now = i * 60 / per_minute
        if gate is None or gate.allow(now):
            done += 1
    return done


def fails():
    return f"{runaway():,} wrong actions in 10 minutes"


def fixed():
    return f"{runaway(Gate(lambda: 'on')):,} wrong actions, then the door shuts by itself"

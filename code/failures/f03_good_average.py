"""The new version scores 87, the old one 83. It is released. Half of the scanned pages that used to work now fail."""
TITLE = "The average is better, and one group breaks"
BUG, FIX = "hidden by the average", "slice-based evaluation, regression gate"

# group: (pages, correct before, correct now)      made-up numbers
RESULTS = {"typed": (80, 68, 76), "scanned": (10, 8, 4), "tables": (10, 7, 7)}
MAX_DROP = 0.05                                        # give small groups more cases, or this stops you by accident


def look_at_the_total():
    before = sum(b for _, b, _ in RESULTS.values())
    now = sum(n for _, _, n in RESULTS.values())
    return f"{before} -> {now}: " + ("release" if now >= before else "stop")


def look_at_every_group():
    worse = [f"{g} {b * 100 // n}% -> {a * 100 // n}%" for g, (n, b, a) in RESULTS.items() if (b - a) / n > MAX_DROP]
    return "stop, " + ", ".join(worse) if worse else "release"


def fails():
    return look_at_the_total()


def fixed():
    return look_at_every_group()

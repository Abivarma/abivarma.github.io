"""The search found the right document. Why is the answer still wrong?
Run: python rag_cut_test.py     (one file, no packages)

A small, real word search (TF-IDF, cosine) over a made-up company policy.
There is no AI model here on purpose: we only look at what a model would get to read.
"""
import math
import re
from collections import Counter

POLICY = [
    ("Work from home",
     "Employees can work from home three days a week. The manager approves the days "
     "in the team calendar. Please book them before Friday noon. "
     "This does not apply to new joiners in the first six months."),
    ("Travel",
     "Employees book train tickets on the travel page. The manager approves every trip. "
     "Hotel bills need a receipt. Taxi bills need a receipt too."),
    ("Laptop",
     "Every employee gets one laptop. Employees can take the laptop home. "
     "Report a lost laptop on the same day. The team replaces it in two days."),
    ("Leave",
     "Employees get twenty days of leave a year. The manager approves leave in the team calendar. "
     "Ten days can move to the next year. Sick leave needs a note after three days."),
]
QUESTION = "I am new. Can I work from home three days a week?"
MUST_SEE = "first six months"
STOP = set("a an the i am in on of to can it this is me my do does and or not too".split())


def words(text):
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def sentences(text):
    return re.findall(r"[^.]+\.", text)


def cut_by_size(size=2):
    """The usual shortcut: every `size` sentences become one piece."""
    out = []
    for _, text in POLICY:
        s = [x.strip() for x in sentences(text)]
        out += [" ".join(s[i:i + size]) for i in range(0, len(s), size)]
    return out


def cut_with_title(size=2):
    """Same cut, but every piece carries the title of its section."""
    out = []
    for title, text in POLICY:
        s = [x.strip() for x in sentences(text)]
        out += [f"{title}: " + " ".join(s[i:i + size]) for i in range(0, len(s), size)]
    return out


def cut_by_section():
    return [f"{title}: {text}" for title, text in POLICY]


def search(pieces, question, top):
    docs = [Counter(words(p)) for p in pieces]
    n = len(docs)
    df = Counter(w for d in docs for w in d)
    idf = lambda w: math.log((1 + n) / (1 + df[w])) + 1

    def vec(c):
        return {w: k * idf(w) for w, k in c.items()}

    def cos(a, b):
        dot = sum(v * b.get(w, 0) for w, v in a.items())
        size = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
        return dot / size if size else 0.0

    q = vec(Counter(words(question)))
    ranked = sorted(((cos(q, vec(d)), p) for d, p in zip(docs, pieces)), key=lambda x: -x[0])
    return ranked[:top], ranked


def report(name, pieces, top):
    best, ranked = search(pieces, QUESTION, top)
    seen = any(MUST_SEE in p for _, p in best)
    rank = next(i for i, (_, p) in enumerate(ranked, 1) if MUST_SEE in p)
    length = sum(len(p.split()) for _, p in best)
    print(f"{name:<32} top {top}  exception at rank {rank} of {len(ranked)}  "
          f"words read: {length:<4} model sees the exception: {'YES' if seen else 'NO'}")
    return best


def main():
    print("Question:", QUESTION, "\n")
    best = report("1 Cut every 2 sentences", cut_by_size(), 1)
    print("   the model reads:", best[0][1], "\n")
    report("2 Same cut, read more", cut_by_size(), 3)
    report("3 Same cut, title on each piece", cut_with_title(), 1)
    report("4 Same cut, title, read more", cut_with_title(), 3)
    best = report("5 Keep the section together", cut_by_section(), 1)
    print("   the model reads:", best[0][1])


if __name__ == "__main__":
    main()

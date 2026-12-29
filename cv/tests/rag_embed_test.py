"""Part 2 of the test: four search models, chunk overlap, and cutting at the headings.
Put this file next to rag_cut_test.py, then:
    pip install torch transformers
    python rag_embed_test.py        (downloads three small models, about 600 MB)

The policy is made up, the numbers are what the models really return.
On your own documents they will be different: that is why you should test.
"""
import torch
from transformers import AutoModel, AutoTokenizer

import rag_cut_test as base

QUESTION = "I'm new here. Can I work from home three days a week?"
RULE, EXCEPTION = "three days a week", "first six months"
HINT = "Represent this sentence for searching relevant passages: "
MODELS = [("sentence-transformers/all-MiniLM-L6-v2", "mean", ""),
          ("BAAI/bge-small-en-v1.5", "cls", HINT),
          ("BAAI/bge-base-en-v1.5", "cls", HINT)]


def cut(policy, size, overlap):
    """Every `size` sentences are one piece; the last `overlap` sentences are repeated."""
    out = []
    for _, text in policy:
        s, i = [x.strip() for x in base.sentences(text)], 0
        while True:
            out.append(" ".join(s[i:i + size]))
            if i + size >= len(s):
                break
            i += size - overlap
    return out


def word_search(question, pieces):
    found = {piece: score for score, piece in base.search(pieces, question, len(pieces))[1]}
    return [found[p] for p in pieces]


def embedding_search(name, pool, hint):
    tok, model = AutoTokenizer.from_pretrained(name), AutoModel.from_pretrained(name).eval()

    def embed(texts):
        b = tok(texts, padding=True, truncation=True, return_tensors="pt")
        with torch.no_grad():
            h = model(**b).last_hidden_state
        mask = b["attention_mask"][..., None]
        e = h[:, 0] if pool == "cls" else (h * mask).sum(1) / mask.sum(1)
        return torch.nn.functional.normalize(e, dim=1)

    return lambda q, pieces: (embed([hint + q]) @ embed(pieces).T)[0].tolist()


def rank_of_exception(search, pieces):
    score = search(QUESTION, pieces)
    order = sorted(range(len(pieces)), key=lambda i: -score[i])
    return 1 + next(n for n, i in enumerate(order) if EXCEPTION in pieces[i])


def main():
    searches = {"word search": word_search}
    for name, pool, hint in MODELS:
        searches[name.split("/")[-1]] = embedding_search(name, pool, hint)

    # the same policy, but the exception stands right after the rule
    close = [(t, x) if t != "Work from home" else (t, (
        "The manager approves the days in the team calendar. "
        "Employees can work from home three days a week. "
        "This does not apply to new joiners in the first six months. "
        "Please book them before Friday noon.")) for t, x in base.POLICY]

    tests = [("Cut every 2 sentences", cut(base.POLICY, 2, 0)),
             ("Cut every 2 sentences, overlap 1", cut(base.POLICY, 2, 1)),
             ("Exception right after the rule, no overlap", cut(close, 2, 0)),
             ("Exception right after the rule, overlap 1", cut(close, 2, 1)),
             ("Cut at the headings", base.cut_by_section())]
    for title, pieces in tests:
        whole = any(RULE in p and EXCEPTION in p for p in pieces)
        print(f"\n{title}: {len(pieces)} pieces, rule and exception in one piece: {'yes' if whole else 'no'}")
        for name, search in searches.items():
            print(f"   {name:24s} the exception is number {rank_of_exception(search, pieces)} of {len(pieces)}")


if __name__ == "__main__":
    main()

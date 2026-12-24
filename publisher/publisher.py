#!/usr/bin/env python3
"""Publisher: takes the stories in queue/ and puts each one on every connected platform, exactly once.

Why "exactly once" is the hard part: the platform can publish a post and then its reply can get lost.
A program that simply tries again would post the same story twice. So before every try the publisher asks
the platform: is this story already there? Only a clear "no" leads to a new post.
(It is the same bug and the same fix as in story 1: https://abivarma.github.io/stories/the-it-engineers-ai-cant-replace/)

If a platform refuses the full version, a simpler one follows: full -> without picture or player -> short text with the link.
What is out, and where, is written to done.json. A platform without its key is left out and reported as "not connected".

  python3 publisher.py            publish everything that is due
  python3 publisher.py --dry-run  show what would happen, send nothing
  python3 publisher.py --check    try the keys: sign in and read, send nothing
"""
import datetime, http.client, json, os, random, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WAIT = float(os.environ.get("PUBLISHER_WAIT", "4"))      # seconds before the second try, doubled every time
TRIES = 5


class Unsure(Exception):
    """No answer, a broken answer or a server error. The post may exist or not."""


class Busy(Exception):
    """The platform asks us to slow down."""


class Refused(Exception):
    """The platform read the request and said no."""

    def __init__(self, code, text):
        super().__init__(f"{code} {text[:200]}")
        self.code, self.text = code, text


def call(method, url, headers=None, body=None, raw=False):
    h = {"User-Agent": "abivarma-publisher/1.0", "Accept": "application/json", **(headers or {})}
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, h, method=method), timeout=40) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        if e.code == 429:
            raise Busy(e.headers.get("Retry-After") or "")
        if e.code >= 500 or e.code == 408:
            raise Unsure(f"{e.code}")
        raise Refused(e.code, text)
    except (OSError, http.client.HTTPException) as e:      # time-out, connection cut, half an answer
        raise Unsure(type(e).__name__)
    if raw:
        return data
    try:
        return json.loads(data or b"{}")
    except ValueError:
        raise Unsure("answer is not JSON")


class Devto:
    name, needs = "devto", ["DEVTO_API_KEY"]
    base = os.environ.get("DEVTO_URL", "https://dev.to/api")

    def __init__(self, env):
        self.h = {"api-key": env["DEVTO_API_KEY"], "Accept": "application/vnd.forem.api-v1+json"}

    def who(self):
        return "@" + call("GET", f"{self.base}/users/me", self.h).get("username", "?")

    def check(self, s, p):
        if p.get("ai") not in ("no_ai", "some_ai", "fully_autonomous"):
            raise ValueError("DEV asks how much AI was used: 'ai' must be no_ai, some_ai or fully_autonomous")

    def find(self, s, p):
        for page in range(1, 11):
            a = call("GET", f"{self.base}/articles/me/all?per_page=100&page={page}", self.h)
            for x in a:
                if (x.get("canonical_url") or "").rstrip("/") == s["link"].rstrip("/"):
                    return x.get("url") or f"draft {x.get('id')}"
            if len(a) < 100:
                return None

    def post(self, s, p, level):
        text = p["markdown"]
        if level >= 1:      # no player, no cover
            text = "\n".join(f"[Watch the video]({s['video']})" if l.startswith("{% embed") else l for l in text.split("\n"))
        if level >= 2:      # only the beginning and the link
            text = f"{s['summary']}\n\n[Read the full story, with the code and the design]({s['link']})\n\n{p['note']}"
        a = {"title": s["title"], "body_markdown": text, "published": not p.get("draft"), "canonical_url": s["link"],
             "description": s["summary"], "tags": [t for t in p["tags"] if t.isalnum()][:4], "ai_disclosure_level": p["ai"]}
        if level == 0:
            a["main_image"] = s["image"]
        r = call("POST", f"{self.base}/articles", self.h, {"article": a})
        return r.get("url") or f"draft {r.get('id')}"


class Bluesky:
    name, needs = "bluesky", ["BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD"]
    base = os.environ.get("BLUESKY_URL", "https://bsky.social/xrpc")

    def __init__(self, env):
        name = env["BLUESKY_HANDLE"].strip().rstrip("/").split("/")[-1].lstrip("@").lower()      # also takes "@name" or the address of the profile
        self.id = name if "." in name else name + ".bsky.social"
        self.pw, self.s = env["BLUESKY_APP_PASSWORD"].strip(), None

    def who(self):
        self.login()
        return "@" + self.s.get("handle", "?")

    def hint(self):      # what the keys look like, without showing them
        ok = re.fullmatch(r"[a-z0-9]{4}(-[a-z0-9]{4}){3}", self.pw) is not None
        try:
            call("GET", f"{self.base}/com.atproto.identity.resolveHandle?handle={self.id}")
            there = "the name exists on Bluesky"
        except Refused:
            there = "there is NO account with this name on Bluesky"
        except (Unsure, Busy):
            there = "could not look up the name"
        return f"{there}, password {'looks like' if ok else 'does NOT look like'} an app password (xxxx-xxxx-xxxx-xxxx)"

    def check(self, s, p):
        if len(p["text"]) > 300:
            raise ValueError(f"text has {len(p['text'])} characters, Bluesky takes 300")

    def login(self):
        if not self.s:
            self.s = call("POST", f"{self.base}/com.atproto.server.createSession", {}, {"identifier": self.id, "password": self.pw})
        return {"Authorization": "Bearer " + self.s["accessJwt"]}

    def key(self, s):      # one fixed key per story: writing the same key twice still gives one post
        d = datetime.datetime.fromisoformat(s["date"]).replace(tzinfo=datetime.timezone.utc)
        n, out = (int(d.timestamp() * 1e6) << 10) | (int(s["no"]) % 1024), ""
        for _ in range(13):
            out, n = "234567abcdefghijklmnopqrstuvwxyz"[n & 31] + out, n >> 5
        return out

    def url(self, key):
        return f"https://bsky.app/profile/{self.s.get('handle', self.id)}/post/{key}"

    def find(self, s, p):
        h = self.login()
        r = call("GET", f"{self.base}/com.atproto.repo.listRecords?repo={self.s['did']}&collection=app.bsky.feed.post&limit=100", h)
        for x in r.get("records", []):
            if s["link"] in json.dumps(x.get("value", {})):
                return self.url(x["uri"].rsplit("/", 1)[-1])

    def post(self, s, p, level):
        h, text = self.login(), p["text"]
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        rec = {"$type": "app.bsky.feed.post", "text": text, "createdAt": now, "langs": ["en"]}
        if level < 2:
            card = {"uri": s["link"], "title": s["title"], "description": s["summary"]}
            if level == 0:
                pic = call("GET", s["small_image"], raw=True)
                card["thumb"] = call("POST", f"{self.base}/com.atproto.repo.uploadBlob", {**h, "Content-Type": "image/jpeg"}, pic)["blob"]
            rec["embed"] = {"$type": "app.bsky.embed.external", "external": card}
        else:               # plain text with a clickable link
            text = f"{s['title'][:200]}\n\n{s['link']}"
            a = len(text.encode()) - len(s["link"].encode())
            rec.update(text=text, facets=[{"index": {"byteStart": a, "byteEnd": len(text.encode())},
                                           "features": [{"$type": "app.bsky.richtext.facet#link", "uri": s["link"]}]}])
        key = self.key(s)
        call("POST", f"{self.base}/com.atproto.repo.putRecord", h,
             {"repo": self.s["did"], "collection": "app.bsky.feed.post", "rkey": key, "record": rec})
        return self.url(key)


ALL = [Devto, Bluesky]


def deliver(site, s, p):
    """-> ("done", link, note) or ("failed", None, reason)"""
    level, last = 0, ""
    for n in range(TRIES):
        if n:
            time.sleep(min(WAIT * 2 ** (n - 1), 120) * random.uniform(0.8, 1.2))
        try:
            link = site.find(s, p)
            if link:
                return "done", link, "was already there" if n == 0 else "the reply was lost, but the post is there"
            link = site.post(s, p, level)
            return "done", link, ["full version", "simple version without picture", "short text with the link"][level]
        except Busy as e:
            last = "asked to wait"
            if str(e).isdigit():
                time.sleep(min(int(str(e)), 120) if WAIT >= 1 else 0)
        except Unsure as e:
            last = f"no clear answer ({e})"
        except Refused as e:
            last = f"refused: {e}"
            if e.code in (401, 403):
                return "failed", None, "the key is wrong or has expired"
            if level == 2:
                break
            level += 1
    return "failed", None, last


def keys(env):
    """Try every key once. Prints names of accounts, never a key."""
    rows = []
    for P in ALL:
        gone = [k for k in P.needs if not env.get(k)]
        try:
            rows.append((P.name, "not connected, missing: " + ", ".join(gone) if gone else "signed in as " + P(env).who()))
        except Refused as e:
            why = re.search(r'"error":\s*"(\w+)"', e.text)
            rows.append((P.name, f"the platform refused the key ({e.code} {why[1] if why else ''}); " + (P(env).hint() if hasattr(P, "hint") else "")))
        except (Unsure, Busy) as e:
            rows.append((P.name, f"no clear answer ({e})"))
    return rows


def due(p, now):
    return datetime.datetime.fromisoformat(p["after"]) <= now


def run(queue, memory, env, dry=False, now=None):
    now, rows, bad = now or datetime.datetime.now(datetime.timezone.utc), [], 0
    for f in sorted(os.listdir(queue)):
        if not f.endswith(".json"):
            continue
        with open(os.path.join(queue, f), encoding="utf-8") as h:
            s = json.load(h)
        got = memory.setdefault(str(s["no"]), {})
        for P in ALL:
            p = s["platforms"].get(P.name)
            if not p or got.get(P.name, {}).get("state") == "done":
                continue
            if not all(env.get(k) for k in P.needs):
                rows.append((s["no"], P.name, "not connected", "missing: " + ", ".join(k for k in P.needs if not env.get(k))))
                continue
            if not due(p, now):
                rows.append((s["no"], P.name, "planned", p["after"]))
                continue
            try:
                site = P(env)
                site.check(s, p)
                state, link, note = ("dry run", None, "would post now") if dry else deliver(site, s, p)
            except Exception as e:      # one broken platform must not stop the others
                state, link, note = "failed", None, f"{type(e).__name__}: {e}"
            rows.append((s["no"], P.name, state, link or note))
            if not dry:
                got[P.name] = {"state": state, "link": link, "note": note, "time": now.isoformat(timespec="seconds")}
            bad += state == "failed"
    return rows, bad


if __name__ == "__main__":
    if "--check" in sys.argv:
        for name, text in keys(os.environ):
            print(f"{name}: {text}")
        sys.exit(0)
    mf = os.path.join(HERE, "done.json")
    memory = json.load(open(mf)) if os.path.exists(mf) else {}
    dry = "--dry-run" in sys.argv
    rows, bad = run(os.path.join(HERE, "queue"), memory, os.environ, dry)
    if not dry:
        json.dump(memory, open(mf, "w"), indent=1, ensure_ascii=False)
    out = "| Story | Platform | Result | Details |\n|---|---|---|---|\n" + "\n".join(f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows)
    print(out if rows else "Nothing to do.")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write((out if rows else "Nothing to do.") + "\n")
    sys.exit(1 if bad else 0)

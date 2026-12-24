"""Tests with two false platforms that behave as badly as real ones: they lose replies, break, refuse pictures.
Run: python3 -m unittest -v test_publisher   (no key and no internet needed)"""
import datetime, json, os, re, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ["PUBLISHER_WAIT"] = "0"
FAULT, ARTICLES, RECORDS, SEEN = [], [], {}, []      # FAULT = list of (part of the address, what happens), used one by one


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def answer(self, code, data=None, head=None):
        b = json.dumps(data if data is not None else {}).encode()
        self.send_response(code)
        for k, v in (head or {}).items(): self.send_header(k, v)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def fault(self):
        m = self.command + " " + self.path
        for i, (part, what) in enumerate(FAULT):
            if part in m:
                FAULT.pop(i); return what

    def handle_all(self):
        n = int(self.headers.get("Content-Length") or 0); raw = self.rfile.read(n); f = self.fault(); SEEN.append(self.command + " " + self.path.split("?")[0])
        if isinstance(f, int): return self.answer(f, {"error": "fault"}, {"Retry-After": "1"} if f == 429 else None)
        if self.path.startswith("/pic"): self.send_response(200); self.end_headers(); self.wfile.write(b"JPEG" * 10); return
        if self.path.startswith("/dev/articles/me/all"): return self.answer(200, ARTICLES if "page=1" in self.path else [])
        if self.path == "/dev/articles":
            a = json.loads(raw)["article"]; a.update(id=len(ARTICLES) + 1, url=f"https://dev.to/abivarma/{len(ARTICLES) + 1}"); ARTICLES.append(a)
            if f == "lost": return self.connection.close()          # published, and the reply never arrives
            if f == "half":                                         # published, and the reply breaks off in the middle
                self.send_response(201); self.send_header("Content-Length", "500"); self.end_headers(); self.wfile.write(b'{"id": 1'); self.wfile.flush(); return self.connection.shutdown(2)
            return self.answer(201, a)
        if self.path == "/dev/users/me": return self.answer(200, {"username": "abivarma"})
        if "createSession" in self.path: return self.answer(200, {"accessJwt": "t", "did": "did:plc:x", "handle": "abivarma.bsky.social"})
        if "uploadBlob" in self.path: return self.answer(200, {"blob": {"$type": "blob", "ref": {"$link": "b"}, "mimeType": "image/jpeg", "size": n}})
        if "listRecords" in self.path: return self.answer(200, {"records": [{"uri": f"at://x/app.bsky.feed.post/{k}", "value": v} for k, v in RECORDS.items()]})
        if "putRecord" in self.path:
            b = json.loads(raw)
            if f == "no card" and "embed" in b["record"]: return self.answer(400, {"error": "InvalidRequest"})
            RECORDS[b["rkey"]] = b["record"]
            if f == "lost": return self.connection.close()
            return self.answer(200, {"uri": "at://x/app.bsky.feed.post/" + b["rkey"]})
        self.answer(404)
    do_GET = do_POST = handle_all


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=SRV.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{SRV.server_port}"; os.environ.update(DEVTO_URL=U + "/dev", BLUESKY_URL=U + "/xrpc")
import publisher as P      # noqa: E402  (after the addresses are set)

KEYS = {"DEVTO_API_KEY": "k", "BLUESKY_HANDLE": "abivarma.bsky.social", "BLUESKY_APP_PASSWORD": "p"}
NOW = datetime.datetime(2026, 12, 24, 15, 0, tzinfo=datetime.timezone.utc)
STORY = {"no": 1, "date": "2026-12-23", "title": "Paid twice", "summary": "₹500 becomes ₹1,000.", "link": "https://abivarma.github.io/stories/a/", "video": "https://youtu.be/x", "image": U + "/pic.jpg", "small_image": U + "/pic.jpg",
         "platforms": {"devto": {"after": "2026-12-24T12:00:00+00:00", "ai": "some_ai", "tags": ["ai", "no-good", "agents"], "markdown": "Text\n{% embed https://youtu.be/x %}\nMore", "note": "Made with AI help."},
                       "bluesky": {"after": "2026-12-24T12:00:00+00:00", "text": "The refund of ₹500 was paid twice."}}}


class Once(unittest.TestCase):
    def setUp(self):
        FAULT.clear(); ARTICLES.clear(); RECORDS.clear(); SEEN.clear(); self.mem = {}
        self.q = f"/tmp/q{os.getpid()}"; os.makedirs(self.q, exist_ok=True); self.write(STORY)

    def write(self, s):
        with open(self.q + "/01.json", "w") as h: json.dump(s, h)
    def go(self, env=KEYS, **k): return P.run(self.q, self.mem, env, now=NOW, **k)
    def state(self, p): return self.mem["1"][p]

    def test_normal(self):
        rows, bad = self.go(); self.assertEqual((bad, len(ARTICLES), len(RECORDS)), (0, 1, 1))
        a = ARTICLES[0]; self.assertEqual((a["tags"], a["ai_disclosure_level"], a["canonical_url"]), (["ai", "agents"], "some_ai", STORY["link"]))

    def test_second_run_sends_nothing(self):
        self.go(); SEEN.clear(); self.go(); self.assertEqual(SEEN, [])

    def test_memory_lost(self):
        self.go(); self.mem = {}; self.go(); self.assertEqual((len(ARTICLES), len(RECORDS)), (1, 1)); self.assertEqual(self.state("devto")["note"], "was already there")

    def test_devto_reply_lost(self):
        FAULT.append(("POST /dev/articles", "lost")); self.go(); self.assertEqual(len(ARTICLES), 1); self.assertIn("reply was lost", self.state("devto")["note"])

    def test_devto_reply_breaks_off(self):
        FAULT.append(("POST /dev/articles", "half")); self.go(); self.assertEqual(len(ARTICLES), 1); self.assertEqual(self.state("devto")["state"], "done")

    def test_bluesky_reply_lost(self):
        FAULT.append(("putRecord", "lost")); self.go(); self.assertEqual(len(RECORDS), 1); self.assertEqual(self.state("bluesky")["state"], "done")

    def test_server_errors_then_fine(self):
        FAULT.extend([("POST /dev/articles", 500), ("POST /dev/articles", 503), ("me/all", 502)]); self.go(); self.assertEqual((len(ARTICLES), self.state("devto")["state"]), (1, "done"))

    def test_slow_down(self):
        FAULT.append(("POST /dev/articles", 429)); self.go(); self.assertEqual(len(ARTICLES), 1)

    def test_full_version_refused(self):
        FAULT.append(("POST /dev/articles", 422)); self.go(); a = ARTICLES[0]; self.assertNotIn("embed", a["body_markdown"]); self.assertIn("[Watch the video](https://youtu.be/x)", a["body_markdown"]); self.assertNotIn("main_image", a)

    def test_short_version(self):
        FAULT.extend([("POST /dev/articles", 422)] * 2); self.go(); self.assertIn("Read the full story", ARTICLES[0]["body_markdown"]); self.assertIn("Made with AI help.", ARTICLES[0]["body_markdown"])

    def test_refused_three_times(self):
        FAULT.extend([("POST /dev/articles", 422)] * 3); rows, bad = self.go(); self.assertEqual((bad, self.state("devto")["state"], self.state("bluesky")["state"]), (1, "failed", "done"))

    def test_wrong_key_does_not_stop_the_other(self):
        FAULT.append(("me/all", 401)); rows, bad = self.go(); self.assertEqual((bad, self.state("devto")["note"], len(RECORDS)), (1, "the key is wrong or has expired", 1))

    def test_picture_refused(self):
        FAULT.append(("uploadBlob", 400)); self.go(); r = list(RECORDS.values())[0]; self.assertIn("embed", r); self.assertNotIn("thumb", r["embed"]["external"])

    def test_card_refused_link_is_clickable(self):
        FAULT.extend([("uploadBlob", 400), ("putRecord", "no card")]); self.go(); r = list(RECORDS.values())[0]; i = r["facets"][0]["index"]
        self.assertEqual(r["text"].encode()[i["byteStart"]:i["byteEnd"]].decode(), STORY["link"])

    def test_key_is_fixed_and_valid(self):
        b = P.Bluesky(KEYS); self.assertEqual(b.key(STORY), b.key(dict(STORY))); self.assertRegex(b.key(STORY), r"^[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}$"); self.assertNotEqual(b.key(STORY), b.key({**STORY, "no": 2}))

    def test_name_in_every_form(self):
        for n in ("abivarma", "@abivarma.bsky.social ", "https://bsky.app/profile/abivarma.bsky.social/", "Abivarma.bsky.social"): self.assertEqual(P.Bluesky({**KEYS, "BLUESKY_HANDLE": n}).id, "abivarma.bsky.social")

    def test_ai_label_is_required(self):
        s = json.loads(json.dumps(STORY)); del s["platforms"]["devto"]["ai"]; self.write(s); rows, bad = self.go(); self.assertEqual((bad, len(ARTICLES)), (1, 0))

    def test_not_due_and_not_connected(self):
        s = json.loads(json.dumps(STORY)); s["platforms"]["devto"]["after"] = "2026-12-25T12:00:00+00:00"; self.write(s); rows, bad = self.go({"DEVTO_API_KEY": "k"})
        self.assertEqual([r[2] for r in rows], ["planned", "not connected"]); self.assertEqual((bad, len(ARTICLES), len(RECORDS)), (0, 0, 0))

    def test_check_of_the_keys(self):
        self.assertEqual(P.keys(KEYS), [("devto", "signed in as @abivarma"), ("bluesky", "signed in as @abivarma.bsky.social")])
        FAULT.append(("createSession", 401)); self.assertEqual(P.keys({"BLUESKY_HANDLE": "a", "BLUESKY_APP_PASSWORD": "wrong"}), [("devto", "not connected, missing: DEVTO_API_KEY"), ("bluesky", "the platform refused the key (401 fault); there is NO account with this name on Bluesky, password does NOT look like an app password (xxxx-xxxx-xxxx-xxxx)")])
        self.assertEqual((len(ARTICLES), len(RECORDS)), (0, 0))

    def test_dry_run_sends_nothing(self):
        self.go(dry=True); self.assertEqual((len(ARTICLES), len(RECORDS), self.mem["1"]), (0, 0, {}))


if __name__ == "__main__":
    unittest.main()

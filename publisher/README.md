# The publisher

One approved story goes in. It comes out on every connected platform, once.

- `queue/NN.json` is a story that is ready to go: title, link, pictures, and one text for each platform.
- `publisher.py` posts it. Before every try it asks the platform if the story is already there, because a lost reply looks the same as a failed post.
- If a platform refuses the full version, it sends a simpler one: without the picture or the player, then a short text with the link.
- `done.json` is the memory: what is out, where, and the link.
- `test_publisher.py` runs before every real run, against two false platforms that lose replies, break and refuse things.

The keys are GitHub Actions secrets: `DEVTO_API_KEY`, `BLUESKY_HANDLE`, `BLUESKY_APP_PASSWORD`. A platform without its key is left out.
A new platform is one more small class with `find` and `post`.

## Checking the keys
Every push to this folder runs `publisher.py --check` first: it signs in on each platform and sends nothing. Last check after a new key: 25 December 2026.

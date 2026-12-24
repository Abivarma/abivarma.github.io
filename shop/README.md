# abivarma.com/kit

- `f/` and `manifest.json`: what the page consists of. A Cloudflare Worker (`abivarma-shop`) looks here every five minutes and brings what is new into its own store.
- Files ending in `.bin` are the paid files. They are locked (RSA-OAEP and AES-GCM). Only the Worker has the key.
- `source/`: the Worker, the pages, the builder and the tests. `python3 build.py <repository>` writes `f/` and `manifest.json`.

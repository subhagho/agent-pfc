<!-- insrc:artifact ISSUE-e82383a5aef06ae7 -->

# Download model files in ranged chunks so a large file gets through a buffering proxy

## Reproduction

On a machine whose HTTPS traffic goes through a TLS-intercepting proxy, build a LocalModelStore with HttpxFetcher and call ensure() for the default Gemma file (google/gemma-4-E2B-it-qat-q4_0-gguf, 3,349,516,256 bytes). Observed: the call fails with 'the host did not answer in time' after the 30 s default timeout, and again after a 300 s timeout; a streamed GET made directly with httpx.Client.stream also raised ReadTimeout after 30 s before any status line arrived. Expected: the file is downloaded and accepted. Control observations on the same machine and URL: a GET with 'Range: bytes=0-1048575' answered 206 in 1.2 s; the whole file then downloaded in 84 s as 64 MB ranged requests and its SHA-256 equalled the pin; the 639,150,592-byte Qwen3 file downloaded in one unranged GET in 16.8 s.

## Root cause

HttpxFetcher.fetch asks for the whole file in one unranged GET and waits for the response to begin, with the timeout applying to each read. For the 3.3 GB file the host never began to answer through this proxy within 300 s, while ranged requests for the same URL answered at once, so a single response of that size does not get through, and the fetcher has no other way to ask. The cause is inferred from these observations: it is probably that the proxy holds back a response while it reads the whole body, which a 0.64 GB body survives and a 3.3 GB one does not; it was not confirmed on the proxy. The code gap is certain: fetch has one request shape, no ranged request, and no way to resume a transfer that stops partway.

## Fix intent

HttpxFetcher.fetch will download the file as a series of ranged requests of a fixed chunk size, appending each to the destination, and will resume from the last byte written when one chunk times out or the connection drops, with a bounded number of retries per chunk. It will check each answer's Content-Range against the position asked for and the total size stated by the first answer, and stop when exactly that many bytes were written. When the host ignores the range and answers 200, it will write the whole body as it does today. It stays HTTPS-only, sends no credentials or cookies, and does not trust the bytes: the store still hashes the file. The stale comment at the top of manifest.toml, which says the files have not been downloaded and hashed to confirm the pins, will say that both have been, with no pin changed. The ModelFetcher protocol and the store contract stay as they are.

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/models/httpx_fetcher.py:29-56` — "client.stream("GET", url, headers={"Accept-Encoding": "identity"})"
- **[[c2]]** `code` `src/agent_pfc/core/models/httpx_fetcher.py:78-86` — "if status != 200: raise _failed(f"the host answered with status {status}")"
- **[[c3]]** `code` `src/agent_pfc/core/models/manifest.toml:3-5` — "The files themselves have not been downloaded and hashed to confirm them."
- **[[c4]]** `analyze-bundle` `insrc_analyze_step 2026-12-10: HttpxFetcher has no caller in src; only tests/test_models_fetcher.py and tests/live/check_models.py construct it; LocalModelStore takes any ModelFetcher (src/agent_pfc/core/models/store.py, src/agent_pfc/core/common/models.py)`

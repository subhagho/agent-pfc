# httpx dependency record (s7 t5)

httpx was added with uv's `--system-certs` flag, because uv stops with a certificate error on this machine without it. This is the output of that command run again on 2026-12-02 from the repository root; the first run is the one that changed pyproject.toml and uv.lock (commit 2fb50b7).

```
$ uv --version
uv 0.11.26 (396ef7ce4 2026-06-30 aarch64-apple-darwin)
$ uv add --system-certs "httpx>=0.28"
Resolved 16 packages in 16ms
Checked 10 packages in 3ms
$ grep -n httpx pyproject.toml
11:    "httpx>=0.28",
$ grep -n -A1 "^name = \"httpx\"" uv.lock
84:name = "httpx"
85-version = "0.29.0"
```

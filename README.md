# agent-pfc

Python 3.12 project.

## Setup

```bash
uv sync
uv run pytest
```

If `uv` stops with a certificate error, as it does on some machines, add
`--system-certs` so that it uses the certificates of the system. The memory
client's dependency, httpx, was added that way: `uv add --system-certs httpx`.

## Model settings

Settings are read from `~/.agent-pfc/config.toml`. A missing file or table gives
the defaults shown here: both models run locally.

```toml
[models.inference]
mode = "local"              # or "external"
provider = "huggingface"    # for a local model, where it is downloaded from
model = "google/gemma-4-E2B-it-qat-q4_0-gguf"
file = "gemma-4-E2B_q4_0-it.gguf"   # local models only
send_history = false        # allows history to go to an external model

[models.embedding]
mode = "local"
provider = "huggingface"
model = "Qwen/Qwen3-Embedding-0.6B-GGUF"
file = "Qwen3-Embedding-0.6B-Q8_0.gguf"
```

- A table that chooses a model needs `mode`, `provider` and `model`, and `file`
  if local. An external model has no `file`. `send_history` may be set alone.
- For a local model, `model` and `file` are relative paths without `:`, and
  `provider` is a single name.
- `send_history` is accepted only under `models.inference`. It stays in effect
  when the mode or provider changes.
- Settings from before this format, `models.extraction` and `source`, are refused.
- Nothing downloads or calls a model yet, and there is no setting for the key of
  an external provider.

## Retrieval settings

```toml
[retrieval]
candidates = 20     # what the store gives for each query phrase
max_results = 5     # what a query returns for each phrase
```

- `candidates` is how many matches the store gives for each phrase of a query,
  before the memory server merges them. It is an internal limit.
- `max_results` is how many entries a query returns for each phrase. It is the
  limit the agent sees.
- Both are whole numbers of one or more, and `candidates` is not below
  `max_results`. Raising `max_results` above 20 needs a higher `candidates`.
- `min_score` is a score threshold, off by default.

## Client settings

```toml
[client]
connect_timeout_seconds = 2.0     # how long to wait to reach the memory server
request_timeout_seconds = 30.0    # how long to wait for the whole request
```

- Both are numbers of seconds above 0 and at most 3600, and both may be left out.
- The connection is part of the request, so a `connect_timeout_seconds` above
  `request_timeout_seconds` is held to the request limit.
- A request that outlasts `request_timeout_seconds` fails with `request_failed`;
  a server that cannot be reached within `connect_timeout_seconds` fails with
  `server_unreachable`, after the client has tried again a few times.

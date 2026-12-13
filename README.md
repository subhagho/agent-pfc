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
# threads = 6               # local models only; left out, half the cores
gpu_layers = -1             # local models only; -1 is all layers, 0 none

[models.embedding]
mode = "local"
provider = "huggingface"
model = "Qwen/Qwen3-Embedding-0.6B-GGUF"
file = "Qwen3-Embedding-0.6B-Q8_0.gguf"
# threads = 6
gpu_layers = -1
```

- A table that chooses a model needs `mode`, `provider` and `model`, and `file`
  if local. An external model has no `file`. `send_history` may be set alone.
- For a local model, `model` and `file` are relative paths without `:`, and
  `provider` is a single name.
- `send_history` is accepted only under `models.inference`. It stays in effect
  when the mode or provider changes.
- `threads` and `gpu_layers` say what a local model computes with. They are set
  for each model alone, with or without choosing a model. `threads` is 1 or more.
  `gpu_layers` is how many of the model's layers run on the GPU: -1, the default,
  is all of them and 0 is none. A llama.cpp built without GPU support ignores it.
- `threads` may not be above the number of cores of the machine: the model is
  then not loaded. Neither setting may be above 2147483647.
- On the CPU, more `threads` than the default can be much slower, even within the
  cores of the machine. With `gpu_layers = 0`, a 12-core Mac took about five
  times as long to embed a text with 12 threads as with 6.
- If a model cannot be loaded because the GPU cannot hold it, set its
  `gpu_layers` to a smaller number, or to 0 to run it on the CPU. Some GPU
  drivers end the process instead of reporting the error.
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

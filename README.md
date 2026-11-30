# agent-pfc

Python 3.12 project.

## Setup

```bash
uv sync
uv run pytest
```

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

# The query prefix for Qwen3 Embedding

What the embedder puts before a query for the default embedding model,
`huggingface/Qwen/Qwen3-Embedding-0.6B-GGUF` (`Qwen3-Embedding-0.6B-Q8_0.gguf`),
and what was checked with it.

## The prefix

Written as a JSON string, so that the line break and the last space are exact:

```text
"Instruct: Given a short description of a coding situation, retrieve the stored instructions and facts that apply to it\nQuery: "
```

`encode_query` adds it to each query phrase. `encode` adds nothing, so stored
texts are embedded as they are. The fingerprint's `text_convention` names it, so
vectors made with another prefix are not mixed with these.

The end of a text needs nothing from the embedder: llama.cpp's tokenizer appends
`<|endoftext|>` (token 151643), and the model pools on that last token.

## What was run

On 2026-12-12, on an Apple M3 Pro (12 cores), macOS 27.0, llama_cpp 0.3.38, with
the pinned file and a context of 2048 tokens:

    python tests/live/check_models.py HOME_FOLDER all

once with the default settings (every layer on the GPU) and once with
`gpu_layers = 0` for both models. All checks passed both times.

The stored texts, in column order:

1. Test files are named test_<module>.py and live in the tests folder.
2. The memory server listens on port 7737 on the local machine.
3. Always run mypy before committing a change.
4. Dogs are usually friendly with children.

The queries, in row order. Text 1, 2 and 3 answer them in turn:

1. How should I name a new test file?
2. Which port does the server use?
3. What must I check before I commit?

## Similarities measured

Cosine similarity. "Lead" is the right text's figure less the best of the others.

On the GPU:

| Query | With the prefix | Lead | Without it | Lead |
|---|---|---|---|---|
| 1 | **0.617** 0.253 0.301 0.092 | 0.316 | **0.607** 0.351 0.370 0.166 | 0.237 |
| 2 | 0.164 **0.699** 0.167 0.179 | 0.520 | 0.233 **0.678** 0.234 0.220 | 0.444 |
| 3 | 0.196 0.186 **0.499** 0.122 | 0.303 | 0.239 0.249 **0.471** 0.203 | 0.222 |

On the CPU:

| Query | With the prefix | Lead | Without it | Lead |
|---|---|---|---|---|
| 1 | **0.616** 0.252 0.301 0.092 | 0.315 | **0.605** 0.353 0.375 0.170 | 0.230 |
| 2 | 0.168 **0.693** 0.168 0.180 | 0.513 | 0.235 **0.674** 0.233 0.222 | 0.439 |
| 3 | 0.197 0.191 **0.494** 0.126 | 0.297 | 0.238 0.247 **0.468** 0.203 | 0.221 |

For each query the right text was nearest, with and without the prefix, and the
prefix widened its lead.

## The space after `Query:`

The model card gives both forms: its Python helper writes `Query:` with no space
after it, and its server example writes it with one. Both were measured on the
GPU with the same texts:

| Query | With the space | Lead | Without the space | Lead |
|---|---|---|---|---|
| 1 | **0.617** 0.253 0.301 0.092 | 0.316 | **0.607** 0.260 0.298 0.098 | 0.309 |
| 2 | 0.164 **0.699** 0.167 0.179 | 0.520 | 0.162 **0.700** 0.165 0.181 | 0.519 |
| 3 | 0.196 0.186 **0.499** 0.122 | 0.303 | 0.183 0.185 **0.468** 0.124 | 0.283 |

The space is kept: on these texts it did no worse on any query. The difference is
too small, on too few texts, to say more.

## Not checked

- Retrieval quality on real stored entries: three queries and four short texts
  show that the prefix works, not how well retrieval does.
- Other wordings of the instruction.
- Queries or texts in languages other than English.
- A value for `retrieval.min_score`.
- Other model files or quantizations, other machines and GPUs, Linux and Windows.

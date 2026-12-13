<!-- insrc:artifact ISSUE-e4e9999c963fc362 -->

# Refuse thread and GPU layer settings that stall or wrap a local model

## Reproduction

In the model settings of a local model, set `gpu_layers = 0` and a large `threads`, then embed one short text. Measured once each on a 12-core Mac with a small embedding model: 6 threads (the default) took 0.22 s, 12 took 1.02 s, 13 took 1.84 s, 16 took 5.71 s, 24 took 7.70 s, 64 took 25.0 s, and 600 had not finished after 90 s. Expected: a setting that would leave the model looking stuck is refused with a clear message.

Values too large for llama.cpp wrap around without any error: `threads = 4294967296` reaches it as 0 and `threads = 4294967302` as 6; `gpu_layers = 4294967296` reaches it as 0, so a model meant to run on the GPU silently runs on the CPU. Expected: such a value is refused.

Not measured on Linux, Windows or a machine with hyper-threading.

## Root cause

The compute settings check only the lower bound: `threads` must be 1 or more and `gpu_layers` -1 or more (`src/agent_pfc/core/common/settings.py:49-64`). The values are then passed to llama.cpp unchanged, together with no comparison against the machine's core count, which is used only when `threads` is left out (`src/agent_pfc/core/runtime/compute.py:16-30`). From the wrapped values and the timings, llama.cpp appears to keep these numbers in 32 bits and to lose its time waiting between threads when there are more than the machine can run well; its source was not read.

## Fix intent

Refuse, never silently change, a value that cannot work, reporting it as invalid input that names the setting and the limit:

- `threads` above the number of cores the machine reports is refused when the model is loaded.
- `threads` or `gpu_layers` above 2147483647, the largest number llama.cpp can hold, is refused when the settings are read. This also covers a machine that does not report its core count.

Defaults do not change. The README states the limits and keeps the advice that more threads than the default can be much slower, because 12 threads on 12 cores was still about five times slower than 6 in the measurement above.

This narrows one acceptance check of the approved module 3 plan, "a set value is passed as it is": that now holds only for values within the limits.

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/common/settings.py:49-64`
- **[[c2]]** `code` `src/agent_pfc/core/runtime/compute.py:16-30`
- **[[c3]]** `code` `src/agent_pfc/core/runtime/llama_embedder.py:110`
- **[[c4]]** `code` `src/agent_pfc/core/runtime/llama_inference.py:103`
- **[[c5]]** `doc` `README.md:50-52`
- **[[c6]]** `prior-artifact` `.insrc/artifacts/PLAN-de057c1fc695d768-s1.json` — "a set value is passed as it is"

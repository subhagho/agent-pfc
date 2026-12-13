<!-- insrc:artifact ISSUE-de057c1fc695d768 -->

# Fix the module 3 defects found by the critical review

## Reproduction

Found by a read-only review of module 3 on 2026-12-10, from the code, the installed llama_cpp 0.3.38 signature and mutation checks. (1) Build either model on a loaded machine: Llama(...) is called without n_threads, and n_gpu_layers keeps its default of 0, so a Metal or CUDA build does not offload. (2) Start the embedder: the store hashes the whole model file in ensure, then LlamaEmbedder.load hashes it again for the fingerprint, two full reads of about 3 GB for the inference model; a file replaced between the check and Llama(...) is loaded unchecked. (3) Give the inference model a text close to its limit with a chat template longer than the fixed 64-token allowance: create_chat_completion raises ValueError, which is reported as backend_failed 'gave no answer' rather than invalid_input. (4) Call require_loadable_context: the Llama(vocab_only=True) probe is dropped without being closed. (5) Change the signature of Llama.embed or Llama.tokenize in a new llama_cpp release: no test fails, because the tests use fakes and a stand-in module, and the embedder fake splits text by words. (6) Run tests/live/check_models.py on Windows: it imports resource, which does not exist there. (7) The Qwen3 query and document prefix wording was checked on three questions only, and the record of what was checked is in the build summary, not in the repository.

## Root cause

(1) LlamaEmbedder.load and LlamaInferenceModel.load pass only the model path, context and batch sizes to Llama. (2) The store verifies the pin on every ensure and the embedder computes its fingerprint digest by reading the file again; the digest is not tied to the bytes Llama opens. (3) llama_inference estimates the budget as instruction tokens plus text tokens plus a fixed allowance, and wraps every error of the call as backend_failed. (4) context.require_loadable_context creates the probe model and relies on garbage collection. (5) The test doubles are written by hand and nothing compares their signatures with the library. (6) The live script imports resource at module level. (7) The prefix check was not saved anywhere in the repository.

## Fix intent

Add settings for the thread count and the number of layers offloaded to the GPU, with defaults and documentation, and pass them to Llama. Read and verify the model file once per start and make the fingerprint digest the verified one, closing the gap between the check and the load. Make the inference input budget match what the chat template really produces, or report a context overflow as invalid_input. Close the probe model. Add a test that compares the signatures the fakes assume with the installed llama_cpp when it is present. Make the live script run on every platform and say in its docstring how to run it. Record in the repository what was checked for the Qwen3 prefixes. Out of scope: external models (M1 and M15 are not supported yet), and Windows and Linux runtime verification.

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/runtime/llama_embedder.py:91-103`
- **[[c2]]** `code` `src/agent_pfc/core/runtime/llama_inference.py:83-117`
- **[[c3]]** `code` `src/agent_pfc/core/runtime/context.py:46`
- **[[c4]]** `code` `src/agent_pfc/core/models/store.py:36`
- **[[c5]]** `code` `tests/live/check_models.py`
- **[[c6]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design`

"""What llama.cpp is told to compute with, from the settings of one model."""

from agent_pfc.core.common.settings import ComputeSettings


def llama_options(compute: ComputeSettings, cores: int | None) -> dict[str, int]:
    """The thread and GPU layer arguments of llama.cpp's Llama.

    Without a thread setting, half of `cores` and at least one; `cores` is None
    when the machine does not say. llama.cpp would otherwise take all of them for
    batches. The same count is used to read a prompt and to write an answer.
    """
    threads = compute.threads
    if threads is None:
        threads = max(1, (cores or 1) // 2)
    return {
        "n_threads": threads,
        "n_threads_batch": threads,
        "n_gpu_layers": compute.gpu_layers,
    }

"""What llama.cpp is told to compute with, from the settings of one model."""

from typing import TypedDict

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ComputeSettings


class LlamaOptions(TypedDict):
    """Arguments of llama.cpp's Llama, each typed so that `**` can be checked."""

    n_threads: int
    n_threads_batch: int
    n_gpu_layers: int


def llama_options(
    model_name: str, compute: ComputeSettings, cores: int | None
) -> LlamaOptions:
    """The thread and GPU layer arguments of llama.cpp's Llama.

    Without a thread setting, half of `cores` and at least one; `cores` is None
    when the machine does not say. llama.cpp would otherwise take all of them for
    batches. The same count is used to read a prompt and to write an answer.

    Raises an invalid_input Failure naming the model when its thread setting is
    above `cores`: threads that wait on each other can stall it.
    """
    threads = compute.threads
    if threads is None:
        threads = max(1, (cores or 1) // 2)
    elif cores is not None and threads > cores:
        raise Failure(
            FailureKind.INVALID_INPUT,
            f"{model_name}: threads must be at most {cores}, "
            "the cores of this machine",
        )
    return {
        "n_threads": threads,
        "n_threads_batch": threads,
        "n_gpu_layers": compute.gpu_layers,
    }

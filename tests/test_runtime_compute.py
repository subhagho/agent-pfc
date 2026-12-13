"""The llama.cpp arguments made from compute settings."""

import pytest

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import ComputeSettings
from agent_pfc.core.runtime.compute import llama_options


@pytest.mark.parametrize(
    ("compute", "cores", "threads", "layers"),
    [
        (ComputeSettings(), 12, 6, -1),
        (ComputeSettings(), 7, 3, -1),
        (ComputeSettings(), 2, 1, -1),
        (ComputeSettings(), 1, 1, -1),
        (ComputeSettings(), None, 1, -1),
        (ComputeSettings(threads=4), 4, 4, -1),
        (ComputeSettings(threads=64), None, 64, -1),
        (ComputeSettings(gpu_layers=0), 8, 4, 0),
        (ComputeSettings(threads=2, gpu_layers=17), None, 2, 17),
    ],
)
def test_the_llama_cpp_options_for_threads_and_gpu_layers(
    compute: ComputeSettings, cores: int | None, threads: int, layers: int
) -> None:
    assert llama_options("a/model", compute, cores) == {
        "n_threads": threads,
        "n_threads_batch": threads,
        "n_gpu_layers": layers,
    }


@pytest.mark.parametrize(("threads", "cores"), [(5, 4), (600, 12), (2, 1)])
def test_more_threads_than_cores_are_refused(threads: int, cores: int) -> None:
    with pytest.raises(Failure) as raised:
        llama_options("a/model", ComputeSettings(threads=threads), cores)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message == (
        f"a/model: threads must be at most {cores}, the cores of this machine"
    )

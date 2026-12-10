"""The failures the model runtime raises, which name the model and nothing else."""

from agent_pfc.core.common.failures import Failure, FailureKind


def backend_failed(model_name: str, what: str) -> Failure:
    """A backend_failed Failure naming the model, never a path, text or answer."""
    return Failure(FailureKind.BACKEND_FAILED, f"{model_name} {what}")

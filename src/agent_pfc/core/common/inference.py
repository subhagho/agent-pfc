"""The inference model contract: what the parser asks of any model.

An implementation, local or external, names no provider here; the product it
reaches stays inside it. A query never goes through this contract.
"""

from collections.abc import Mapping
from typing import Protocol


class InferenceModel(Protocol):
    """Answers an instruction about a text as one JSON object.

    Errors:
      - invalid_input Failure when the instructions or the text is blank, or
        there is more input than the model accepts.
      - backend_failed Failure when the model cannot be reached or run, or gives
        no answer that parses as an object.

    Postconditions:
      - `model_name` is provider/model.
      - An implementation asks its model to follow `answer_shape`; the caller
        still checks the answer before using it.
      - A failure is raised, never answered by another model.
      - No failure message repeats the instructions or the text.
    """

    @property
    def model_name(self) -> str: ...

    def complete(
        self, instructions: str, text: str, answer_shape: Mapping[str, object]
    ) -> Mapping[str, object]:
        """The answer as a parsed JSON object.

        `answer_shape` is a JSON Schema of an object, describing the answer.
        """
        ...

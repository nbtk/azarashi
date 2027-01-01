from typing import Any, Generic, TypeVar

from .context import Frame, Message
from ...definitions.qzss.l1s import content_of
from ...reports import Report
from ...exceptions import AzarashiNotImplementedError


_Context = TypeVar('_Context', bound=Frame)


class ContextDecoder(Generic[_Context]):
    """Decode a typed context; expose the source sentence for exception diagnostics."""

    def __init__(self, context: _Context) -> None:
        self.context = context

    def decode(self) -> Report:
        raise AzarashiNotImplementedError('Decoder Not Implemented')

    @property
    def sentence(self) -> str | bytes:
        return self.context.sentence

    @property
    def nmea(self) -> str:
        return self.context.nmea if isinstance(self.context, Message) else ''

    def extract_field(self, position: int, size: int) -> int:
        """size bits from a position in the message, counted from 0."""
        message = self.context.message
        return int.from_bytes(message, 'big') >> (8 * len(message) - position - size) & (1 << size) - 1

    @property
    def raw(self) -> bytes:
        return content_of(self.context.message)

    def get_params(self) -> dict[str, Any]:
        # only the fields that the decoder has set
        return {**self.context.params(),
                **{key: value for key, value in self.__dict__.items() if key != 'context'}}

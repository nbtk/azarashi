"""What the decoder of every input format begins with."""
from datetime import UTC, datetime

from ..exceptions import AzarashiInvalidMessageError


class InputDecoder:
    """Mutable input parsing state with one normalized reception timestamp."""

    message: bytes

    def __init__(self, sentence: str | bytes, *, timestamp: datetime | None = None) -> None:
        self.sentence = bytes(sentence) if isinstance(sentence, bytearray) else sentence  # the caller can reuse a bytearray
        self.timestamp = (datetime.now(UTC) if timestamp is None else timestamp).astimezone(UTC)

    def check_length(self, expected: int, unit: str, *, shorter: str = '') -> None:
        """Refuse a sentence of another length. shorter is what to say of a shorter one that is right too."""
        length = len(self.sentence)
        if length < expected:
            raise AzarashiInvalidMessageError(
                f'Too Short Sentence: expected {expected} {unit}{shorter}, but got {length}', self)
        if length > expected:
            raise AzarashiInvalidMessageError(f'Too Long Sentence: expected {expected} {unit}, but got {length}', self)

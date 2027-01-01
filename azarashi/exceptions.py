def escaped(sentence: bytes) -> str:
    return "b'" + ''.join(rf'\x{byte:02X}' for byte in sentence) + "'"


def _printable(sentence: str) -> str:
    """A sentence as received can have any character, and one that a terminal obeys must not reach it."""
    return ''.join(c if c.isprintable() else c.encode('unicode_escape').decode() for c in sentence)


class AzarashiException(Exception):
    """The parent of every exception that azarashi raises.

    A reading loop catches AzarashiReadOn, AzarashiReopenStream and AzarashiStopReading, which say what
    to do next. .message is the reason, and .instance the object that raised it.
    """

    def __init__(self, message: str, instance: object = None) -> None:
        self.message = message
        self.instance = instance
        super().__init__(self.message)

    def __str__(self) -> str:
        sentence = getattr(self.instance, 'nmea', None) or getattr(self.instance, 'sentence', None)
        if not sentence:  # an empty one would leave a dangling arrow
            return _printable(self.message)
        elif type(sentence) is bytes:
            sentence = escaped(sentence)
        return f'{_printable(self.message)} -> {_printable(str(sentence))}'


class AzarashiReadOn(AzarashiException):
    """There is no report this time. Read again to go on to the next message."""


class AzarashiDecodeError(AzarashiReadOn, ValueError):
    """A message could not be decoded."""


class AzarashiInvalidMessageError(AzarashiDecodeError):
    """The message is not valid, or azarashi does not support its kind or its version."""


class AzarashiNotImplementedError(AzarashiDecodeError):
    """azarashi has no decoder for the message yet. The present version does not raise it."""


class AzarashiTimeoutError(AzarashiReadOn):
    """The time ran out before the whole message came, on a stream with a timeout.

    What has come is kept, and the next decode_stream() goes on from it.
    """


class AzarashiReopenStream(AzarashiException, OSError):
    """The stream can no longer be used. Close it and open it again.

    What unique remembers is kept when the same object is opened again, as a pySerial port can be.
    """


class AzarashiDisconnectedError(AzarashiReopenStream):
    """The device or the other end of the connection is gone."""


class AzarashiStreamClosedError(AzarashiReopenStream):
    """The stream is closed."""


class AzarashiStopReading(AzarashiException, EOFError):
    """There is nothing more to read."""


class AzarashiNoMoreData(AzarashiStopReading):
    """The data has ended, as at the end of a file."""


class AzarashiFixTheCall(AzarashiException):
    """The call is wrong. Correct the program."""


class AzarashiUnsupportedFormatError(AzarashiFixTheCall, ValueError):
    """The function does not support the format, or message_types, or timestamp, that was given."""


class AzarashiArgumentTypeError(AzarashiFixTheCall, TypeError):
    """An argument has the wrong type."""

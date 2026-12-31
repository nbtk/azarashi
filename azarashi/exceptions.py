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
            return self.message
        elif type(sentence) is bytes:
            sentence = "b'" + ''.join(r'\x%02X' % c for c in sentence) + "'"
        elif type(sentence) is not str:
            sentence = str(sentence)
        return f'{self.message} -> {sentence}'


class AzarashiReadOn(AzarashiException):
    """There is no report this time. Read again to go on to the next message."""


class AzarashiDecodeError(AzarashiReadOn, ValueError):
    """A message could not be decoded."""


class AzarashiInvalidMessageError(AzarashiDecodeError):
    """The message is not valid: a length, a checksum or a CRC is wrong, or it is not a DCR, DCX or EWSS message.

    A code that is not in its table does not raise this. The report names it as undefined.
    """


class AzarashiNotImplementedError(AzarashiDecodeError):
    """azarashi has no decoder for the message."""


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
    """The stream was closed while it was being read."""


class AzarashiStopReading(AzarashiException, EOFError):
    """There is nothing more to read."""


class AzarashiNoMoreData(AzarashiStopReading):
    """The data has ended, as at the end of a file."""


class AzarashiFixTheCall(AzarashiException):
    """The call is wrong. Correct the program."""


class AzarashiUnsupportedFormatError(AzarashiFixTheCall, ValueError):
    """The function does not support the format, or messages, or timestamp, that was given."""


class AzarashiArgumentTypeError(AzarashiFixTheCall, TypeError):
    """An argument has the wrong type."""

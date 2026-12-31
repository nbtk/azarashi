import re
from collections.abc import Callable
from typing import Any

from .data_time import data_clocks
from .state import ReaderStore
from .state import never
from .state import read_line
from ..definitions.galileo.ewss import MESSAGE_CODE
from ..definitions.nmea import GARLM_HEADER
from ..definitions.nmea import QZQSM_HEADER

#: where a sentence begins on a line. It may follow noise, and a lost newline puts several on one line: each is handed
#: out, so a cut one loses no other
_BEGINNING = re.compile(f'(?={re.escape(QZQSM_HEADER)}|{re.escape(GARLM_HEADER)})')
_QZQSM = re.compile(re.escape(QZQSM_HEADER))
_EWSS = re.compile(f'{re.escape(GARLM_HEADER)},[^,]*,[^,]*,{MESSAGE_CODE:X},')  # the other codes are of SAR

_pending_sentences: ReaderStore[list[str]] = ReaderStore(list)  # the sentences of a line not handed out yet


def nmea_qzss_dcr_message_extractor(reader: Callable[..., str | bytes],
                                    reader_args: tuple[Any, ...] | None = None,
                                    ewss: bool = False,
                                    is_due: Callable[[], bool] = never) -> str | None:
    """The next sentence that carries a DCR or DCX message, or with ewss a Galileo EWSS message too.

    It is None when is_due is true after another line.
    """
    if reader_args is None:
        reader_args = ()
    pending = _pending_sentences.get(reader)
    clock = data_clocks.get(reader)
    while not pending:
        msg = read_line(reader, reader_args)
        line = msg if isinstance(msg, (bytes, bytearray)) else msg.encode(errors='replace')
        clock.read(line)
        if isinstance(msg, (bytes, bytearray)):
            msg = msg.decode(errors='replace')  # line noise must not stop the stream; the checksum rejects it
        pending.extend(part for part in _BEGINNING.split(msg) if _QZQSM.match(part) or ewss and _EWSS.match(part))
        if not pending and is_due():
            return None
    return pending.pop(0)


def reset_pending_sentences(reader: Callable[..., Any]) -> None:
    _pending_sentences.discard(reader)

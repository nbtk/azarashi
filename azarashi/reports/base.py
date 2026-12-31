"""What every report carries, whatever the message said."""
from collections.abc import Hashable
from copy import deepcopy
from datetime import datetime, UTC
from typing import TYPE_CHECKING, Any, TypedDict, cast, overload

if TYPE_CHECKING:
    from ..json.model import JsonValue
    from . import Report


@overload
def as_utc(value: datetime) -> datetime: ...
@overload
def as_utc(value: None) -> None: ...
def as_utc(value: datetime | None) -> datetime | None:
    """A time as a report keeps it: in UTC, and one without a time zone taken as local time."""
    return None if value is None else value.astimezone(UTC)


class Coordinates(TypedDict):
    """Latitude and longitude as transmitted: 0 is north or east, 1 south or west."""
    lat_ns: int
    lat_d: int
    lat_m: int
    lat_s: int
    lon_ew: int
    lon_d: int
    lon_m: int
    lon_s: int


class DayHourMinute(TypedDict):
    """A time as transmitted, before it is checked and completed to a datetime."""
    day: int
    hour: int
    minute: int



class Base:
    def __init__(self,
                 sentence: str | bytes,
                 raw: bytes | None = None,
                 timestamp: datetime | None = None,
                 **kwargs: Any) -> None:
        self.sentence = sentence
        if raw is None:
            raw = b''
        self.raw = raw
        if timestamp is None:
            timestamp = datetime.now(UTC)
        self.timestamp = as_utc(timestamp)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Base) or type(self) is not type(other):
            return False
        return self.raw == other.raw

    def __hash__(self) -> int:
        return hash(self.raw)

    def _news(self) -> tuple[Hashable, ...]:
        """What the report tells, by which decode_stream() knows with unique whether it was told before."""
        return (self.raw,)

    def _get_part_of(self) -> Hashable | None:
        """What tells the announcement that the report has one page of, or None when it is an announcement by itself."""
        return None

    def _is_whole(self) -> bool:
        """Whether no page of the announcement is missing."""
        return True

    def __str__(self) -> str:
        return str(self.__dict__)

    @overload
    def get_text(self) -> str: ...
    @overload
    def get_text(self, language: str, *languages: str) -> str | None: ...
    def get_text(self, language: str | None = None, *languages: str) -> str | None:
        """The report as text in the first of the languages it has, or in its own without one.

        A language is a code such as 'ja' or 'en'. The text is None when it has none of them.
        """
        texts = self._texts()
        if language is None:
            return next(iter(texts.values()))
        return next((texts[wanted] for wanted in (language, *languages) if wanted in texts), None)

    def get_texts(self) -> dict[str, str]:
        """The report as text in every language it has, by language code, the language it is written in first."""
        return dict(self._texts())

    def _texts(self) -> dict[str, str]:
        """The report as text by language, the language it is written in first."""
        raise NotImplementedError

    def get_params(self) -> dict[str, Any]:
        return deepcopy(self.__dict__)


class MessagePartial(Base):
    def __init__(self,
                 message: bytes,
                 nmea: str,
                 message_header: str | bytes | None = None,
                 satellite_id: int | None = None,
                 satellite_prn: int | None = None,
                 satellite_svid: int | None = None,
                 sentence: str | bytes | None = None,
                 **kwargs: Any) -> None:
        if sentence is None:
            sentence = message
        super().__init__(sentence, **kwargs)
        self.message = message
        self.nmea = nmea
        self.message_header = message_header
        self.satellite_id = satellite_id
        self.satellite_prn = satellite_prn
        self.satellite_svid = satellite_svid
        self.raw = self._content()

    def _content(self) -> bytes:
        """The message without what differs from one satellite or copy to another: what == compares."""
        # DCX from the CAMF on, without the preamble, the message type and the designation mask
        start = 3 if self.message[1] >> 2 == 44 else 1
        return self.message[start:27] + bytes((self.message[27] & 0xF0,))

class MessageBase(MessagePartial):
    preamble: str | None  # None but for the L1S messages of QZSS, whose reports have a str

    def __init__(self,
                 preamble: str | None,
                 message_type: str,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.preamble = preamble
        self.message_type = message_type

    def to_json_dict(self) -> dict[str, 'JsonValue']:
        """The JSON v2 record of the report, a new dict at each call."""
        from ..json import record  # the JSON model reads the report classes, so it is imported when first used
        return record(cast('Report', self))

    def to_ndjson(self) -> str:
        """The JSON v2 record of the report as one compact line, with a trailing newline."""
        from ..json import ndjson
        return ndjson(cast('Report', self))

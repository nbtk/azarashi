"""The reports of a JMA-DC Report message (MT43)."""
import importlib
import threading
from collections.abc import Hashable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, ClassVar, TypeAlias, cast

from .base import Coordinates, DayHourMinute, MessageBase, as_utc
from ..definitions.qzss.dcr.day_hour_minute import activity_time_undefined
from ..definitions.qzss.dcr.day_hour_minute import activity_time_undefined_en
from ..definitions.qzss.dcr.day_hour_minute import occurrence_time_of_earthquake_undefined
from ..definitions.qzss.dcr.day_hour_minute import occurrence_time_of_earthquake_undefined_en
from ..definitions.qzss.dcr.latitude_and_longitude import is_position
from ..definitions.qzss.dcr.latitude_and_longitude import latitude_and_longitude_code
from ..definitions.qzss.dcr.latitude_and_longitude import latitude_and_longitude_undefined_en
from ..definitions.qzss.dcr.page_number_and_total_page import page_number_and_total_page_undefined
from ..definitions.qzss.dcr.page_number_and_total_page import page_numbers
from ..definitions.qzss.dcr.page_number_and_total_page import total_pages
from ..definitions.qzss.dcr.day_hour_minute import typhoon_reference_time_undefined
from ..definitions.qzss.dcr.day_hour_minute import typhoon_reference_time_undefined_en
from ..exceptions import AzarashiInvalidMessageError

#: the months as JMA's English writes them in a date, e.g. 21 Aug.
_MONTHS_EN = ('Jan.', 'Feb.', 'Mar.', 'Apr.', 'May', 'Jun.', 'Jul.', 'Aug.', 'Sep.', 'Oct.', 'Nov.', 'Dec.')


def _en(table: str, code: int) -> str:
    """The English of a code in the DCR table of that name."""
    tables = importlib.import_module(f'..definitions.qzss.dcr.{table}', __package__)
    return cast(str, getattr(tables, table + '_en')[code])


def _day_hour_minute_code(raw: DayHourMinute) -> int:
    """A time field of 16 bits (day 5, hour 5 and minute 6) as one number."""
    return raw['day'] << 11 | raw['hour'] << 6 | raw['minute']


class Base(MessageBase):
    preamble: str  # pyright: ignore[reportIncompatibleVariableOverride]

    def __init__(self,
                 version: int,
                 report_classification: str,
                 report_classification_en: str,
                 report_classification_no: int,
                 disaster_category: str,
                 disaster_category_en: str,
                 disaster_category_no: int,
                 report_time: datetime,
                 information_type: str,
                 information_type_en: str,
                 information_type_no: int,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.version = version
        self.report_classification = report_classification
        self.report_classification_en = report_classification_en
        self.report_classification_no = report_classification_no
        self.disaster_category = disaster_category
        self.disaster_category_en = disaster_category_en
        self.disaster_category_no = disaster_category_no
        self.report_time = as_utc(report_time)
        self.information_type = information_type
        self.information_type_en = information_type_en
        self.information_type_no = information_type_no

    def get_header(self) -> str:
        header = f'防災気象情報({self.disaster_category})' + \
                 f'({self.information_type})' + \
                 f'({self.report_classification})'
        if self.report_classification_no == 7:
            header += '\n*** これは訓練です ***'
        elif self.information_type_no == 2:
            header += '\n*** 取り消しされました ***'
        return header

    def get_header_en(self) -> str:
        header = f'JMA-DC Report ({self.disaster_category_en})' + \
                 f' ({self.information_type_en})' + \
                 f' ({self.report_classification_en})'
        if self.report_classification_no == 7:
            header += '\n*** TRAINING/TEST ***'
        elif self.information_type_no == 2:
            header += '\n*** CANCELLATION ***'
        return header

    @staticmethod
    def _join_paragraphs(*paragraphs: list[str]) -> str:
        """The paragraphs with a blank line between them, leaving out empty lines and the paragraphs left empty."""
        texts = ['\n'.join(line for line in paragraph if line) for paragraph in paragraphs]
        return '\n\n'.join(text for text in texts if text)

    def _texts(self) -> dict[str, str]:
        en = self._text_en()
        return {'ja': str(self)} if en is None else {'ja': str(self), 'en': en}

    def _text_en(self) -> str | None:
        """The report in English, or None when azarashi has no English for it."""
        return None

    def get_report_time_str_en(self) -> str:
        return self.convert_dt_to_str_en(self.report_time)

    def get_report_time_str(self, time_diff: int = 9) -> str:
        at = self.report_time + timedelta(hours=time_diff)
        return f'{at.month}月{at.day}日{at.hour}時{at.minute}分'

    def get_report_time_str_iso(self) -> str:
        return self.report_time.strftime('--%m-%dT%H:%MZ')

    @staticmethod
    def convert_dt_to_str(dt: datetime, time_diff: int = 9) -> str:
        dt += timedelta(hours=time_diff)
        return f'{dt.day}日{dt.hour}時{dt.minute}分'

    @classmethod
    def _convert_time_to_str(cls, dt: datetime | None, raw: DayHourMinute, undefined: str) -> str:
        return cls.convert_dt_to_str(dt) if dt is not None else undefined % _day_hour_minute_code(raw)

    @staticmethod
    def convert_dt_to_str_en(dt: datetime) -> str:
        """The time in JST, as JMA's English writes it: 09:04 JST, 21 Aug."""
        lt = dt + timedelta(hours=9)
        return f'{lt.hour:02d}:{lt.minute:02d} JST, {lt.day} {_MONTHS_EN[lt.month - 1]}'

    @classmethod
    def _convert_time_to_str_en(cls, dt: datetime | None, raw: DayHourMinute, undefined: str) -> str:
        return cls.convert_dt_to_str_en(dt) if dt is not None else undefined % _day_hour_minute_code(raw)

    @staticmethod
    def convert_dt_to_str_iso(dt: datetime) -> str:
        return dt.strftime('---%dT%H:%MZ')

    def convert_dt_to_ambiguous_time_str(self, td: datetime, du: int, time_diff: int = 9) -> str:
        lt = td + timedelta(hours=time_diff)
        try:
            return [f'{lt.month}月{lt.day}日{lt.hour}時{lt.minute}分',  # No ambiguity
                    f'{lt.month}月{lt.day}日{lt.hour}時{lt.minute}分頃',
                    # Approximate time(equivalent to Approximate time (minute))
                    f'{lt.month}月{lt.day}日{lt.hour}時{lt.minute}分頃',  # Approximate time(second)
                    f'{lt.month}月{lt.day}日{lt.hour}時{lt.minute}分頃',  # Approximate time(minute)
                    f'{lt.month}月{lt.day}日{lt.hour}時頃',  # Approximate time(hour)
                    f'{td.month}月{td.day}日頃',  # Approximate time(day): only the UTC day is valid, so it stays in UTC
                    f'{lt.month}月頃',  # Approximate time(month)
                    f'{lt.year}年頃',  # Approximate time(year)
                    ][du]
        except IndexError as err:
            raise AzarashiInvalidMessageError(
                f'Undefined JMA Ambiguity of Activity Time: {du}',
                self) from err

    def convert_dt_to_ambiguous_time_str_en(self, td: datetime, du: int) -> str:
        lt = td + timedelta(hours=9)
        month = _MONTHS_EN[lt.month - 1]
        try:
            return [f'{lt.hour:02d}:{lt.minute:02d} JST, {lt.day} {month}',  # No ambiguity
                    f'around {lt.hour:02d}:{lt.minute:02d} JST, {lt.day} {month}',
                    f'around {lt.hour:02d}:{lt.minute:02d} JST, {lt.day} {month}',
                    f'around {lt.hour:02d}:{lt.minute:02d} JST, {lt.day} {month}',
                    f'around {lt.hour:02d}:00 JST, {lt.day} {month}',
                    f'around {td.day} {_MONTHS_EN[td.month - 1]}',  # only the UTC day is valid, so it stays in UTC
                    f'around {month}',
                    f'around {lt.year}',
                    ][du]
        except IndexError as err:
            raise AzarashiInvalidMessageError(
                f'Undefined JMA Ambiguity of Activity Time: {du}',
                self) from err

    @staticmethod
    def convert_lat_lon_to_str_en(coordinates: Coordinates) -> str:
        """The position as JMA's English writes it: N 26°36´00˝, E 127°36´00˝."""
        if not is_position(coordinates):
            return latitude_and_longitude_undefined_en % latitude_and_longitude_code(coordinates)
        return f'{"N" if coordinates["lat_ns"] == 0 else "S"} ' + \
            f'{coordinates["lat_d"]}°{coordinates["lat_m"]:02d}´{coordinates["lat_s"]:02d}˝, ' + \
            f'{"E" if coordinates["lon_ew"] == 0 else "W"} ' + \
            f'{coordinates["lon_d"]}°{coordinates["lon_m"]:02d}´{coordinates["lon_s"]:02d}˝'

    @staticmethod
    def convert_lat_lon_to_str(coordinates: Coordinates) -> str:
        return f'{"北緯" if coordinates["lat_ns"] == 0 else "南緯"}' + \
            f'{coordinates["lat_d"]}度' + \
            f'{coordinates["lat_m"]}分' + \
            f'{coordinates["lat_s"]}秒 ' + \
            f'{"東経" if coordinates["lon_ew"] == 0 else "西経"}' + \
            f'{coordinates["lon_d"]}度' + \
            f'{coordinates["lon_m"]}分' + \
            f'{coordinates["lon_s"]}秒'


class EarthquakeEarlyWarning(Base):
    def __init__(self,
                 long_period_ground_motion_lower_limit: str | None,
                 long_period_ground_motion_lower_limit_raw: int,
                 long_period_ground_motion_upper_limit: str | None,
                 long_period_ground_motion_upper_limit_raw: int,
                 notifications_on_disaster_prevention: list[str],
                 notifications_on_disaster_prevention_raw: list[int],
                 occurrence_time_of_earthquake: datetime | None,
                 occurrence_time_of_earthquake_raw: DayHourMinute,
                 depth_of_hypocenter: str,
                 depth_of_hypocenter_raw: int,
                 magnitude: str,
                 magnitude_raw: int,
                 assumptive: bool,
                 seismic_epicenter: str,
                 seismic_epicenter_raw: int,
                 seismic_intensity_lower_limit: str,
                 seismic_intensity_lower_limit_raw: int,
                 seismic_intensity_upper_limit: str,
                 seismic_intensity_upper_limit_raw: int,
                 eew_forecast_regions: list[str],
                 eew_forecast_regions_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.long_period_ground_motion_lower_limit = long_period_ground_motion_lower_limit
        self.long_period_ground_motion_lower_limit_raw = long_period_ground_motion_lower_limit_raw
        self.long_period_ground_motion_upper_limit = long_period_ground_motion_upper_limit
        self.long_period_ground_motion_upper_limit_raw = long_period_ground_motion_upper_limit_raw
        self.notifications_on_disaster_prevention = notifications_on_disaster_prevention
        self.notifications_on_disaster_prevention_raw = notifications_on_disaster_prevention_raw
        self.occurrence_time_of_earthquake = as_utc(occurrence_time_of_earthquake)
        self.occurrence_time_of_earthquake_raw = occurrence_time_of_earthquake_raw
        self.depth_of_hypocenter = depth_of_hypocenter
        self.depth_of_hypocenter_raw = depth_of_hypocenter_raw
        self.magnitude = magnitude
        self.magnitude_raw = magnitude_raw
        self.assumptive = assumptive
        self.seismic_epicenter = seismic_epicenter
        self.seismic_epicenter_raw = seismic_epicenter_raw
        self.seismic_intensity_lower_limit = seismic_intensity_lower_limit
        self.seismic_intensity_lower_limit_raw = seismic_intensity_lower_limit_raw
        self.seismic_intensity_upper_limit = seismic_intensity_upper_limit
        self.seismic_intensity_upper_limit_raw = seismic_intensity_upper_limit_raw
        self.eew_forecast_regions = eew_forecast_regions
        self.eew_forecast_regions_raw = eew_forecast_regions_raw

    def __str__(self) -> str:
        occurred = self._convert_time_to_str(self.occurrence_time_of_earthquake, self.occurrence_time_of_earthquake_raw,
                                             occurrence_time_of_earthquake_undefined)
        if self.assumptive is True:
            assumptive_str = '(仮定震源要素)'
        else:
            assumptive_str = ''

        details = [f'震央地名: {self.seismic_epicenter}',
                   f'地震発生時刻: {occurred}',
                   f'深さ: {self.depth_of_hypocenter}{assumptive_str}',
                   f'マグニチュード: {self.magnitude}{assumptive_str}',
                   f'震度(下限): {self.seismic_intensity_lower_limit}',
                   f'震度(上限): {self.seismic_intensity_upper_limit}']
        if self.long_period_ground_motion_lower_limit is not None:
            details.append(f'長周期地震動階級(下限): {self.long_period_ground_motion_lower_limit}')
        if self.long_period_ground_motion_upper_limit is not None:
            details.append(f'長周期地震動階級(上限): {self.long_period_ground_motion_upper_limit}')
        details.append('、'.join(self.eew_forecast_regions))
        return self._join_paragraphs([self.get_header(), '緊急地震速報', *self.notifications_on_disaster_prevention],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     details)

    def _text_en(self) -> str:
        occurred = self._convert_time_to_str_en(self.occurrence_time_of_earthquake,
                                                self.occurrence_time_of_earthquake_raw,
                                                occurrence_time_of_earthquake_undefined_en)
        if self.assumptive is True:
            assumptive_str = ' (assumptive hypocenter)'
        else:
            assumptive_str = ''

        heading = [self.get_header_en(), 'Earthquake Early Warning (EEW)',
                   *(_en('notification_on_disaster_prevention', co) for co in self.notifications_on_disaster_prevention_raw)]
        details = [f'Place name of epicenter: {_en("epicenter_and_hypocenter", self.seismic_epicenter_raw)}',
                   f'Occurrence time of earthquake: {occurred}',
                   f'Depth: {_en("depth_of_hypocenter", self.depth_of_hypocenter_raw)}{assumptive_str}',
                   f'Magnitude: {_en("eew_magnitude", self.magnitude_raw)}{assumptive_str}',
                   'Seismic intensity lower limit: ' +
                   f'{_en("seismic_intensity_lower_limit", self.seismic_intensity_lower_limit_raw)}',
                   'Seismic intensity upper limit: ' +
                   f'{_en("seismic_intensity_upper_limit", self.seismic_intensity_upper_limit_raw)}']
        if self.long_period_ground_motion_lower_limit is not None:
            details.append('Maximum expected Long-Period Ground Motion lower limit: ' +
                           f'{_en("long_period_ground_motion_lower_limit", self.long_period_ground_motion_lower_limit_raw)}')
        if self.long_period_ground_motion_upper_limit is not None:
            details.append('Maximum expected Long-Period Ground Motion upper limit: ' +
                           f'{_en("long_period_ground_motion_upper_limit", self.long_period_ground_motion_upper_limit_raw)}')
        details.append(', '.join(_en('eew_forecast_region', region) for region in self.eew_forecast_regions_raw))
        return self._join_paragraphs(heading, [f'Report time: {self.get_report_time_str_en()}'], details)


class Hypocenter(Base):
    def __init__(self,
                 notifications_on_disaster_prevention: list[str],
                 notifications_on_disaster_prevention_raw: list[int],
                 occurrence_time_of_earthquake: datetime | None,
                 occurrence_time_of_earthquake_raw: DayHourMinute,
                 depth_of_hypocenter: str,
                 depth_of_hypocenter_raw: int,
                 magnitude: str,
                 magnitude_raw: int,
                 seismic_epicenter: str,
                 seismic_epicenter_raw: int,
                 coordinates_of_hypocenter: str,
                 coordinates_of_hypocenter_raw: Coordinates,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.notifications_on_disaster_prevention = notifications_on_disaster_prevention
        self.notifications_on_disaster_prevention_raw = notifications_on_disaster_prevention_raw
        self.occurrence_time_of_earthquake = as_utc(occurrence_time_of_earthquake)
        self.occurrence_time_of_earthquake_raw = occurrence_time_of_earthquake_raw
        self.depth_of_hypocenter = depth_of_hypocenter
        self.depth_of_hypocenter_raw = depth_of_hypocenter_raw
        self.magnitude = magnitude
        self.magnitude_raw = magnitude_raw
        self.seismic_epicenter = seismic_epicenter
        self.seismic_epicenter_raw = seismic_epicenter_raw
        self.coordinates_of_hypocenter = coordinates_of_hypocenter
        self.coordinates_of_hypocenter_raw = coordinates_of_hypocenter_raw

    def __str__(self) -> str:
        occurred = self._convert_time_to_str(self.occurrence_time_of_earthquake, self.occurrence_time_of_earthquake_raw,
                                             occurrence_time_of_earthquake_undefined)
        return self._join_paragraphs([self.get_header(), f'{occurred}ころ、地震がありました。',
                                      *self.notifications_on_disaster_prevention],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     [f'震央地名: {self.seismic_epicenter}',
                                      f'緯度・経度: {self.coordinates_of_hypocenter}',
                                      f'深さ: {self.depth_of_hypocenter}',
                                      f'マグニチュード: {self.magnitude}'])

    def _text_en(self) -> str:
        occurred = self._convert_time_to_str_en(self.occurrence_time_of_earthquake,
                                                self.occurrence_time_of_earthquake_raw,
                                                occurrence_time_of_earthquake_undefined_en)
        heading = [self.get_header_en(), f'Occurred at {occurred}',
                   *(_en('notification_on_disaster_prevention', co) for co in self.notifications_on_disaster_prevention_raw)]
        details = [f'Place name of epicenter: {_en("epicenter_and_hypocenter", self.seismic_epicenter_raw)}',
                   f'Latitude and longitude: {self.convert_lat_lon_to_str_en(self.coordinates_of_hypocenter_raw)}',
                   f'Depth: {_en("depth_of_hypocenter", self.depth_of_hypocenter_raw)}',
                   f'Magnitude: {_en("hypocenter_magnitude", self.magnitude_raw)}']
        return self._join_paragraphs(heading, [f'Report time: {self.get_report_time_str_en()}'], details)


class SeismicIntensity(Base):
    def __init__(self,
                 occurrence_time_of_earthquake: datetime | None,
                 occurrence_time_of_earthquake_raw: DayHourMinute,
                 seismic_intensities: list[str],
                 seismic_intensities_raw: list[int],
                 prefectures: list[str],
                 prefectures_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.occurrence_time_of_earthquake = as_utc(occurrence_time_of_earthquake)
        self.occurrence_time_of_earthquake_raw = occurrence_time_of_earthquake_raw
        self.seismic_intensities = seismic_intensities
        self.seismic_intensities_raw = seismic_intensities_raw
        self.prefectures = prefectures
        self.prefectures_raw = prefectures_raw

    def __str__(self) -> str:
        occurred = self._convert_time_to_str(self.occurrence_time_of_earthquake, self.occurrence_time_of_earthquake_raw,
                                             occurrence_time_of_earthquake_undefined)
        intensities = [[f'震度: {intensity}', prefecture]
                       for intensity, prefecture in zip(self.seismic_intensities, self.prefectures, strict=True)]
        return self._join_paragraphs([self.get_header(), f'{occurred}ころ、地震による強い揺れを感じました。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     *intensities)

    def _text_en(self) -> str:
        occurred = self._convert_time_to_str_en(self.occurrence_time_of_earthquake,
                                                self.occurrence_time_of_earthquake_raw,
                                                occurrence_time_of_earthquake_undefined_en)
        intensities = [[f'Seismic intensity: {_en("seismic_intensity", intensity)}', _en('prefecture', prefecture)]
                       for intensity, prefecture in zip(self.seismic_intensities_raw, self.prefectures_raw, strict=True)]
        return self._join_paragraphs([self.get_header_en()],
                                     [f'Report time: {self.get_report_time_str_en()}'],
                                     [f'Occurrence time of earthquake: {occurred}'],
                                     *intensities)


#: The pages of an announcement are gathered in the class, for every stream and thread of the process, on purpose:
#: receivers read side by side make up for the pages that one of them misses. A report renders its text outside
#: the lock that decoding holds, so both ends take this one.
_assembly_lock = threading.RLock()  # a signal handler can render a report while its thread decodes
#: announcements whose pages are kept, those that a page came for last. One is broadcast again and again for a
#: while, and a receiver can lag behind another, so the one before the newest can still be incomplete.
_ANNOUNCEMENTS_KEPT = 8

#: what tells an announcement from the others: the report time, the classification, the information type,
#: the serial code and the total page. Each page gives all of it.
_Announcement: TypeAlias = tuple[datetime, int, int, int, int]


class NankaiTroughEarthquake(Base):
    __slots__ = ('_pages',)  # not among the fields that get_params() gives

    #: the text of each page received, by page number, of each announcement; the one a page came for last is at the end
    _announcements: ClassVar[dict[_Announcement, dict[int, bytes]]] = {}

    def __init__(self,
                 information_serial_code: str,
                 information_serial_code_raw: int,
                 text_information: bytes,
                 page_number: int,
                 total_page: int,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.information_serial_code = information_serial_code
        self.information_serial_code_raw = information_serial_code_raw
        self.text_information = text_information
        self.page_number = page_number
        self.total_page = total_page

        #: the pages of this announcement, which its reports share: one that comes later is there too
        self._pages: dict[int, bytes] = {}
        if not self._has_page_position():
            return  # a page that cannot be placed must not break the announcement being assembled
        with _assembly_lock:
            kept = self._announcements
            pages = kept.pop(self._get_announcement(), {})
            if pages.get(page_number, text_information) != text_information:
                pages = {}  # another text, whose pages must not be put with those of the first
            pages[page_number] = text_information
            self._pages = kept[self._get_announcement()] = pages
            if len(kept) > _ANNOUNCEMENTS_KEPT:
                del kept[next(iter(kept))]

    @property
    def completed(self) -> bool:
        """Whether every page of this announcement has been received."""
        return self._has_page_position() and len(self._pages) == self.total_page

    def _news(self) -> tuple[Hashable, ...]:
        # a page received before is news once more when another stream has completed the text since. Another text
        # can come under the same announcement, and is news too
        return (self.raw, (self._get_announcement(), self.extract_text_information())) if self.completed else (self.raw,)

    def __getstate__(self) -> tuple[dict[str, Any], dict[int, bytes]]:
        with _assembly_lock:  # another thread may add a page while they are copied
            return self.__dict__, dict(self._pages)

    def __setstate__(self, state: tuple[dict[str, Any], dict[int, bytes]] | dict[str, Any]) -> None:
        # a report pickled by v0.17.1 or before has its fields alone, and so the text of its own page
        fields, pages = state if isinstance(state, tuple) else (state, {})
        self.__dict__.update(fields)
        self._pages = pages or ({self.page_number: self.text_information} if self._has_page_position() else {})

    def _has_page_position(self) -> bool:
        """Whether the page number and the total page place this page in the text."""
        return (self.page_number in page_numbers and self.total_page in total_pages
                and self.page_number <= self.total_page)

    def _get_announcement(self) -> _Announcement:
        return (self.report_time,
                self.report_classification_no,
                self.information_type_no,
                self.information_serial_code_raw,
                self.total_page)

    def extract_text_information(self) -> str:
        if not self._has_page_position():
            return page_number_and_total_page_undefined % (self.page_number << 6 | self.total_page)
        with _assembly_lock:  # another thread may add a page while they are read
            text = b''.join(self._pages[page] for page in sorted(self._pages))
            received = len(self._pages)
        if received < self.total_page:
            return f'受信中 ({self.page_number}) [{received}/{self.total_page}]'
        return text.replace(b'\x00', b'').decode('utf-8', errors='ignore')  # a Te of 0 is no character

    def __str__(self) -> str:
        return self._join_paragraphs([self.get_header(), '南海トラフ地震に関連する情報が発表されました。'],
                                     [f'発表時刻: {self.get_report_time_str()}',
                                      f'地震関連情報: {self.information_serial_code}',
                                      self.extract_text_information()])


@dataclass
class TsunamiForecast:
    """One region's forecast, copied from a Tsunami report at access time."""

    region: str
    region_code: int
    height: str
    height_code: int
    arrival_time: datetime | None
    arrival_time_raw: DayHourMinute
    arrival_time_type: str


class Tsunami(Base):
    def __init__(self,
                 notifications_on_disaster_prevention: list[str],
                 notifications_on_disaster_prevention_raw: list[int],
                 tsunami_warning_code: str,
                 tsunami_warning_code_raw: int,
                 expected_tsunami_arrival_times: list[datetime | None],
                 expected_tsunami_arrival_times_raw: list[DayHourMinute],
                 expected_tsunami_arrival_time_types: list[str],
                 tsunami_heights: list[str],
                 tsunami_heights_raw: list[int],
                 tsunami_forecast_regions: list[str],
                 tsunami_forecast_regions_raw: list[int],
                 expected_tsunami_arrival_time_types_en: list[str],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.notifications_on_disaster_prevention = notifications_on_disaster_prevention
        self.notifications_on_disaster_prevention_raw = notifications_on_disaster_prevention_raw
        self.tsunami_warning_code = tsunami_warning_code
        self.tsunami_warning_code_raw = tsunami_warning_code_raw
        self.expected_tsunami_arrival_times = [as_utc(t) for t in expected_tsunami_arrival_times]
        self.expected_tsunami_arrival_times_raw = expected_tsunami_arrival_times_raw
        self.expected_tsunami_arrival_time_types = expected_tsunami_arrival_time_types
        self.expected_tsunami_arrival_time_types_en = expected_tsunami_arrival_time_types_en
        self.tsunami_heights = tsunami_heights
        self.tsunami_heights_raw = tsunami_heights_raw
        self.tsunami_forecast_regions = tsunami_forecast_regions
        self.tsunami_forecast_regions_raw = tsunami_forecast_regions_raw

    @property
    def forecasts(self) -> tuple[TsunamiForecast, ...]:
        """A detached snapshot; inconsistent source-list lengths raise ValueError."""
        return tuple(
            TsunamiForecast(region, region_code, height, height_code, arrival, raw.copy(), kind)
            for region, region_code, height, height_code, arrival, raw, kind in zip(
                self.tsunami_forecast_regions, self.tsunami_forecast_regions_raw,
                self.tsunami_heights, self.tsunami_heights_raw,
                self.expected_tsunami_arrival_times, self.expected_tsunami_arrival_times_raw,
                self.expected_tsunami_arrival_time_types, strict=True)
        )

    def __str__(self) -> str:
        forecasts: list[list[str]] = []
        for i in range(len(self.expected_tsunami_arrival_times)):
            arrival_time = self.expected_tsunami_arrival_times[i]
            if arrival_time is None:
                ta = self.expected_tsunami_arrival_time_types[i]
            else:
                ta = self.convert_dt_to_str(arrival_time)
            forecasts.append([f'津波到達予想時刻: {ta}',
                              f'津波の高さ: {self.tsunami_heights[i]}',
                              self.tsunami_forecast_regions[i]])
        return self._join_paragraphs([self.get_header(), f'{self.tsunami_warning_code}を発表しました。',
                                      *self.notifications_on_disaster_prevention],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     *forecasts)

    def _text_en(self) -> str:
        heading = [self.get_header_en(),
                   f'Warning code: {_en("tsunami_warning_code", self.tsunami_warning_code_raw)}',
                   *(_en('notification_on_disaster_prevention', co) for co in self.notifications_on_disaster_prevention_raw)]
        forecasts: list[list[str]] = []
        for arrival_time, arrival_type, height, region in zip(
                self.expected_tsunami_arrival_times, self.expected_tsunami_arrival_time_types_en,
                self.tsunami_heights_raw, self.tsunami_forecast_regions_raw, strict=True):
            ta = arrival_type if arrival_time is None else self.convert_dt_to_str_en(arrival_time)
            forecasts.append([f'Estimated initial tsunami arrival time: {ta}',
                              f'Estimated maximum tsunami height: {_en("tsunami_height", height)}',
                              _en('tsunami_forecast_region', region)])
        return self._join_paragraphs(heading, [f'Report time: {self.get_report_time_str_en()}'], *forecasts)


class NorthwestPacificTsunami(Base):
    def __init__(self,
                 tsunamigenic_potential_en: str,
                 tsunamigenic_potential_raw: int,
                 expected_tsunami_arrival_times: list[datetime | None],
                 expected_tsunami_arrival_times_raw: list[DayHourMinute],
                 expected_tsunami_arrival_time_types_en: list[str],
                 tsunami_heights_en: list[str],
                 tsunami_heights_raw: list[int],
                 coastal_regions_en: list[str],
                 coastal_regions_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.tsunamigenic_potential_en = tsunamigenic_potential_en
        self.tsunamigenic_potential_raw = tsunamigenic_potential_raw
        self.expected_tsunami_arrival_times = [as_utc(t) for t in expected_tsunami_arrival_times]
        self.expected_tsunami_arrival_times_raw = expected_tsunami_arrival_times_raw
        self.expected_tsunami_arrival_time_types_en = expected_tsunami_arrival_time_types_en
        self.tsunami_heights_en = tsunami_heights_en
        self.tsunami_heights_raw = tsunami_heights_raw
        self.coastal_regions_en = coastal_regions_en
        self.coastal_regions_raw = coastal_regions_raw

    def __str__(self) -> str:
        forecasts: list[list[str]] = []
        for i in range(len(self.expected_tsunami_arrival_times)):
            arrival_time = self.expected_tsunami_arrival_times[i]
            if arrival_time is None:
                ta = self.expected_tsunami_arrival_time_types_en[i]
            else:
                ta = self.convert_dt_to_str_iso(arrival_time)
            forecasts.append([f'Expected Tsunami Arrival Time: {ta}',
                              f'Tsunami Height: {self.tsunami_heights_en[i]}',
                              f'Coastal Region: {self.coastal_regions_en[i]}'])
        return self._join_paragraphs([self.get_header_en(), f'{self.tsunamigenic_potential_en}.'],
                                     [f'Time of Issue: {self.get_report_time_str_iso()}'],
                                     *forecasts)

    def _texts(self) -> dict[str, str]:
        return {'en': str(self)}  # the report is written in English


class Volcano(Base):
    def __init__(self,
                 ambiguity_of_activity_time_no: int,
                 activity_time: datetime | None,
                 activity_time_raw: DayHourMinute,
                 volcanic_warning_code: str,
                 volcanic_warning_code_raw: int,
                 volcano_name: str,
                 volcano_name_raw: int,
                 local_governments: list[str],
                 local_governments_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.ambiguity_of_activity_time_no = ambiguity_of_activity_time_no
        self.activity_time = as_utc(activity_time)
        self.activity_time_raw = activity_time_raw
        self.volcanic_warning_code = volcanic_warning_code
        self.volcanic_warning_code_raw = volcanic_warning_code_raw
        self.volcano_name = volcano_name
        self.volcano_name_raw = volcano_name_raw
        self.local_governments = local_governments
        self.local_governments_raw = local_governments_raw

    def __str__(self) -> str:
        details = [f'火山名: {self.volcano_name}']
        du = self.ambiguity_of_activity_time_no
        if du < 6:  # an approximate month or year leaves no part of the activity time to show
            if self.activity_time is not None:
                activity_time = self.convert_dt_to_ambiguous_time_str(self.activity_time, du)
            else:
                activity_time = activity_time_undefined % _day_hour_minute_code(self.activity_time_raw)
            details.append(f'日時: {activity_time}')
        details.append(f'現象: {self.volcanic_warning_code}')
        return self._join_paragraphs([self.get_header(), '火山に関連する情報をお知らせします。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     details,
                                     ['、'.join(self.local_governments)])

    def _text_en(self) -> str:
        details = [f'Volcano: {_en("volcano_name", self.volcano_name_raw)}']
        du = self.ambiguity_of_activity_time_no
        if du < 6:  # an approximate month or year leaves no part of the activity time to show
            if self.activity_time is not None:
                activity_time = self.convert_dt_to_ambiguous_time_str_en(self.activity_time, du)
            else:
                activity_time = activity_time_undefined_en % _day_hour_minute_code(self.activity_time_raw)
            details.append(f'Activity time: {activity_time}')
        details.append(f'Warning code: {_en("volcanic_warning_code", self.volcanic_warning_code_raw)}')
        return self._join_paragraphs([self.get_header_en()],
                                     [f'Report time: {self.get_report_time_str_en()}'],
                                     details,
                                     [', '.join(_en('local_government', region) for region in self.local_governments_raw)])


class AshFall(Base):
    def __init__(self,
                 activity_time: datetime | None,
                 activity_time_raw: DayHourMinute,
                 ash_fall_warning_type: str,
                 ash_fall_warning_type_raw: int,
                 volcano_name: str,
                 volcano_name_raw: int,
                 expected_ash_fall_times: list[str],
                 expected_ash_fall_times_raw: list[int],
                 ash_fall_warning_codes: list[str],
                 ash_fall_warning_codes_raw: list[int],
                 local_governments: list[str],
                 local_governments_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.activity_time = as_utc(activity_time)
        self.activity_time_raw = activity_time_raw
        self.ash_fall_warning_type = ash_fall_warning_type
        self.ash_fall_warning_type_raw = ash_fall_warning_type_raw
        self.volcano_name = volcano_name
        self.volcano_name_raw = volcano_name_raw
        self.expected_ash_fall_times = expected_ash_fall_times
        self.expected_ash_fall_times_raw = expected_ash_fall_times_raw
        self.ash_fall_warning_codes = ash_fall_warning_codes
        self.ash_fall_warning_codes_raw = ash_fall_warning_codes_raw
        self.local_governments = local_governments
        self.local_governments_raw = local_governments_raw

    def __str__(self) -> str:
        activity_time = self._convert_time_to_str(self.activity_time, self.activity_time_raw,
                                                  activity_time_undefined)
        forecasts = [[f'基点時刻からの時間: {time}', f'現象: {code}', region]
                     for time, code, region in zip(self.expected_ash_fall_times, self.ash_fall_warning_codes,
                                                   self.local_governments, strict=True)]
        return self._join_paragraphs([self.get_header(), '降灰に関連する情報をお知らせします。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     [self.ash_fall_warning_type,
                                      f'火山名: {self.volcano_name}',
                                      f'日時: {activity_time}'],
                                     *forecasts)

    def _text_en(self) -> str:
        activity_time = self._convert_time_to_str_en(self.activity_time, self.activity_time_raw,
                                                     activity_time_undefined_en)
        forecasts = [[f'Expected ash fall time: {_en("expected_ash_fall_time", time)}',
                      f'Warning code: {_en("ash_fall_warning_code", code)}',
                      _en('local_government', region)]
                     for time, code, region in zip(self.expected_ash_fall_times_raw, self.ash_fall_warning_codes_raw,
                                                   self.local_governments_raw, strict=True)]
        return self._join_paragraphs([self.get_header_en()],
                                     [f'Report time: {self.get_report_time_str_en()}'],
                                     [_en('ash_fall_warning_type', self.ash_fall_warning_type_raw),
                                      f'Volcano: {_en("volcano_name", self.volcano_name_raw)}',
                                      f'Activity time: {activity_time}'],
                                     *forecasts)


class Weather(Base):
    def __init__(self,
                 weather_warning_state: str,
                 weather_warning_state_raw: int,
                 weather_related_disaster_sub_categories: list[str],
                 weather_related_disaster_sub_categories_raw: list[int],
                 weather_forecast_regions: list[str],
                 weather_forecast_regions_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.weather_warning_state = weather_warning_state
        self.weather_warning_state_raw = weather_warning_state_raw
        self.weather_related_disaster_sub_categories = weather_related_disaster_sub_categories
        self.weather_related_disaster_sub_categories_raw = weather_related_disaster_sub_categories_raw
        self.weather_forecast_regions = weather_forecast_regions
        self.weather_forecast_regions_raw = weather_forecast_regions_raw

    def __str__(self) -> str:
        warnings = [[f'警報等情報要素: {sub_category}({self.weather_warning_state})', region]
                    for sub_category, region in zip(self.weather_related_disaster_sub_categories,
                                                    self.weather_forecast_regions, strict=True)]
        return self._join_paragraphs([self.get_header(), '気象に関連する情報をお知らせします。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     *warnings)

    def _text_en(self) -> str:
        state = _en('weather_warning_state', self.weather_warning_state_raw)
        warnings = [['Disaster sub-category: ' +
                     f'{_en("weather_related_disaster_sub_category", sub_category)} ({state})',
                     _en('weather_forecast_region', region)]
                    for sub_category, region in zip(self.weather_related_disaster_sub_categories_raw,
                                                    self.weather_forecast_regions_raw, strict=True)]
        return self._join_paragraphs([self.get_header_en()],
                                     [f'Report time: {self.get_report_time_str_en()}'],
                                     *warnings)


class Flood(Base):
    def __init__(self,
                 flood_warning_levels: list[str],
                 flood_warning_levels_raw: list[int],
                 flood_forecast_regions: list[str],
                 flood_forecast_regions_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.flood_warning_levels = flood_warning_levels
        self.flood_warning_levels_raw = flood_warning_levels_raw
        self.flood_forecast_regions = flood_forecast_regions
        self.flood_forecast_regions_raw = flood_forecast_regions_raw

    def __str__(self) -> str:
        levels = [[f'警報レベル: {level}', region]
                  for level, region in zip(self.flood_warning_levels, self.flood_forecast_regions, strict=True)]
        return self._join_paragraphs([self.get_header(), '河川の氾濫に関連する情報をお知らせします。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     *levels)

    def _text_en(self) -> str:
        levels = [[f'Warning level: {_en("flood_warning_level", level)}', _en('flood_forecast_region', region)]
                  for level, region in zip(self.flood_warning_levels_raw, self.flood_forecast_regions_raw, strict=True)]
        return self._join_paragraphs([self.get_header_en()],
                                     [f'Report time: {self.get_report_time_str_en()}'],
                                     *levels)


class Marine(Base):
    def __init__(self,
                 marine_warning_codes: list[str],
                 marine_warning_codes_raw: list[int],
                 marine_forecast_regions: list[str],
                 marine_forecast_regions_raw: list[int],
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.marine_warning_codes = marine_warning_codes
        self.marine_warning_codes_raw = marine_warning_codes_raw
        self.marine_forecast_regions = marine_forecast_regions
        self.marine_forecast_regions_raw = marine_forecast_regions_raw

    def __str__(self) -> str:
        warnings = [[f'警報等情報要素: {code}', region]
                    for code, region in zip(self.marine_warning_codes, self.marine_forecast_regions, strict=True)]
        return self._join_paragraphs([self.get_header(), '海上警報が発表されました。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     *warnings)

    def _text_en(self) -> str:
        warnings = [[f'Warning code: {_en("marine_warning_code", code)}', _en('marine_forecast_region', region)]
                    for code, region in zip(self.marine_warning_codes_raw, self.marine_forecast_regions_raw, strict=True)]
        return self._join_paragraphs([self.get_header_en()],
                                     [f'Report time: {self.get_report_time_str_en()}'],
                                     *warnings)


class Typhoon(Base):
    def __init__(self,
                 reference_time: datetime | None,
                 reference_time_raw: DayHourMinute,
                 reference_time_type: str,
                 reference_time_type_raw: int,
                 elapsed_time_from_reference_time: str,
                 elapsed_time_from_reference_time_raw: int,
                 typhoon_number: str,
                 typhoon_number_raw: int,
                 typhoon_scale_category: str,
                 typhoon_scale_category_raw: int,
                 typhoon_intensity_category: str,
                 typhoon_intensity_category_raw: int,
                 coordinates_of_typhoon: str,
                 coordinates_of_typhoon_raw: Coordinates,
                 central_pressure: str,
                 central_pressure_raw: int,
                 maximum_wind_speed: str,
                 maximum_wind_speed_raw: int,
                 maximum_gust_wind_speed: str,
                 maximum_gust_wind_speed_raw: int,
                 **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.reference_time = as_utc(reference_time)
        self.reference_time_raw = reference_time_raw
        self.reference_time_type = reference_time_type
        self.reference_time_type_raw = reference_time_type_raw
        # the time elapsed from the analysis
        self.elapsed_time_from_reference_time = elapsed_time_from_reference_time
        self.elapsed_time_from_reference_time_raw = elapsed_time_from_reference_time_raw
        self.typhoon_number = typhoon_number
        self.typhoon_number_raw = typhoon_number_raw
        self.typhoon_scale_category = typhoon_scale_category
        self.typhoon_scale_category_raw = typhoon_scale_category_raw
        self.typhoon_intensity_category = typhoon_intensity_category
        self.typhoon_intensity_category_raw = typhoon_intensity_category_raw
        self.coordinates_of_typhoon = coordinates_of_typhoon
        self.coordinates_of_typhoon_raw = coordinates_of_typhoon_raw
        self.central_pressure = central_pressure
        self.central_pressure_raw = central_pressure_raw
        self.maximum_wind_speed = maximum_wind_speed
        self.maximum_wind_speed_raw = maximum_wind_speed_raw
        self.maximum_gust_wind_speed = maximum_gust_wind_speed
        self.maximum_gust_wind_speed_raw = maximum_gust_wind_speed_raw

    def __str__(self) -> str:
        reference_time = self._convert_time_to_str(self.reference_time, self.reference_time_raw,
                                                   typhoon_reference_time_undefined)
        return self._join_paragraphs([self.get_header(), '台風解析・予報情報が発表されました。'],
                                     [f'発表時刻: {self.get_report_time_str()}'],
                                     [f'台風番号: {self.typhoon_number}',
                                      f'基点時刻: {reference_time}',
                                      f'基点時刻分類: {self.reference_time_type}',
                                      f'情報の基点時刻(実況)からの経過時間: {self.elapsed_time_from_reference_time}',
                                      f'大きさ: {self.typhoon_scale_category}',
                                      f'強さ: {self.typhoon_intensity_category}',
                                      f'緯度・経度: {self.coordinates_of_typhoon}',
                                      f'中心気圧: {self.central_pressure}',
                                      f'最大風速: {self.maximum_wind_speed}',
                                      f'最大瞬間風速: {self.maximum_gust_wind_speed}'])

    def _text_en(self) -> str:
        reference_time = self._convert_time_to_str_en(self.reference_time, self.reference_time_raw,
                                                      typhoon_reference_time_undefined_en)
        return self._join_paragraphs(
            [self.get_header_en()],
            [f'Report time: {self.get_report_time_str_en()}'],
            [f'Typhoon number: {_en("typhoon_number", self.typhoon_number_raw)}',
             f'Reference time: {reference_time}',
             f'Type of reference time: {_en("typhoon_reference_time_type", self.reference_time_type_raw)}',
             'Elapsed time: ' +
             f'{_en("typhoon_elapsed_time_from_reference_time", self.elapsed_time_from_reference_time_raw)}',
             f'Scale: {_en("typhoon_scale_category", self.typhoon_scale_category_raw)}',
             f'Intensity: {_en("typhoon_intensity_category", self.typhoon_intensity_category_raw)}',
             f'Latitude and longitude: {self.convert_lat_lon_to_str_en(self.coordinates_of_typhoon_raw)}',
             f'Central pressure: {_en("typhoon_central_pressure", self.central_pressure_raw)}',
             f'Maximum wind speed: {_en("typhoon_maximum_wind_speed", self.maximum_wind_speed_raw)}',
             'Maximum wind gust speed: ' +
             f'{_en("typhoon_maximum_gust_wind_speed", self.maximum_gust_wind_speed_raw)}'])

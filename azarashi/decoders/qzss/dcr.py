from calendar import isleap
from calendar import monthrange
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from ...definitions.qzss.dcr.ash_fall_warning_code import ash_fall_warning_code
from ...definitions.qzss.dcr.ash_fall_warning_type import ash_fall_warning_type
from ...definitions.qzss.dcr.coastal_region import coastal_region_en
from ...definitions.qzss.dcr.day_hour_minute import day_hour_minute_code
from ...definitions.qzss.dcr.day_hour_minute import days
from ...definitions.qzss.dcr.day_hour_minute import expected_tsunami_arrival_time_kind
from ...definitions.qzss.dcr.day_hour_minute import expected_tsunami_arrival_time_undefined_en
from ...definitions.qzss.dcr.day_hour_minute import has_arrived
from ...definitions.qzss.dcr.day_hour_minute import hours
from ...definitions.qzss.dcr.day_hour_minute import minutes
from ...definitions.qzss.dcr.depth_of_hypocenter import depth_of_hypocenter
from ...definitions.qzss.dcr.disaster_category import disaster_category
from ...definitions.qzss.dcr.disaster_category import disaster_category_en
from ...definitions.qzss.dcr.eew_forecast_region import eew_forecast_region
from ...definitions.qzss.dcr.eew_magnitude import eew_magnitude
from ...definitions.qzss.dcr.epicenter_and_hypocenter import epicenter_and_hypocenter
from ...definitions.qzss.dcr.expected_ash_fall_time import expected_ash_fall_time
from ...definitions.qzss.dcr.flood_forecast_region import flood_forecast_region
from ...definitions.qzss.dcr.flood_warning_level import flood_warning_level
from ...definitions.qzss.dcr.hypocenter_magnitude import hypocenter_magnitude
from ...definitions.qzss.dcr.information_serial_code import information_serial_code
from ...definitions.qzss.dcr.information_type import information_type
from ...definitions.qzss.dcr.information_type import information_type_en
from ...definitions.qzss.dcr.latitude_and_longitude import is_position
from ...definitions.qzss.dcr.latitude_and_longitude import latitude_and_longitude_code
from ...definitions.qzss.dcr.latitude_and_longitude import latitude_and_longitude_undefined
from ...definitions.qzss.dcr.local_government import local_government
from ...definitions.qzss.dcr.long_period_ground_motion_lower_limit import long_period_ground_motion_lower_limit
from ...definitions.qzss.dcr.long_period_ground_motion_upper_limit import long_period_ground_motion_upper_limit
from ...definitions.qzss.dcr.marine_forecast_region import marine_forecast_region
from ...definitions.qzss.dcr.marine_warning_code import marine_warning_code
from ...definitions.qzss.dcr.northwest_pacific_tsunami_height import northwest_pacific_tsunami_height_en
from ...definitions.qzss.dcr.notification_on_disaster_prevention import notification_on_disaster_prevention
from ...definitions.qzss.dcr.prefecture import prefecture
from ...definitions.qzss.dcr.report_classification import report_classification
from ...definitions.qzss.dcr.report_classification import report_classification_en
from ...definitions.qzss.dcr.seismic_intensity import seismic_intensity
from ...definitions.qzss.dcr.seismic_intensity_lower_limit import seismic_intensity_lower_limit
from ...definitions.qzss.dcr.seismic_intensity_upper_limit import seismic_intensity_upper_limit
from ...definitions.qzss.dcr.tsunami_forecast_region import tsunami_forecast_region
from ...definitions.qzss.dcr.tsunami_height import tsunami_height
from ...definitions.qzss.dcr.tsunami_warning_code import tsunami_warning_code
from ...definitions.qzss.dcr.tsunamigenic_potential import tsunamigenic_potential_en
from ...definitions.qzss.dcr.typhoon_central_pressure import typhoon_central_pressure
from ...definitions.qzss.dcr.typhoon_elapsed_time_from_reference_time import typhoon_elapsed_time_from_reference_time
from ...definitions.qzss.dcr.typhoon_intensity_category import typhoon_intensity_category
from ...definitions.qzss.dcr.typhoon_maximum_gust_wind_speed import typhoon_maximum_gust_wind_speed
from ...definitions.qzss.dcr.typhoon_maximum_wind_speed import typhoon_maximum_wind_speed
from ...definitions.qzss.dcr.typhoon_number import typhoon_number
from ...definitions.qzss.dcr.typhoon_reference_time_type import typhoon_reference_time_type
from ...definitions.qzss.dcr.typhoon_scale_category import typhoon_scale_category
from ...definitions.qzss.dcr.volcanic_warning_code import volcanic_warning_code
from ...definitions.qzss.dcr.volcano_name import volcano_name
from ...definitions.qzss.dcr.weather_forecast_region import weather_forecast_region
from ...definitions.qzss.dcr.weather_related_disaster_sub_category import weather_related_disaster_sub_category
from ...definitions.qzss.dcr.weather_warning_state import weather_warning_state
from ...exceptions import AzarashiInvalidMessageError
from ...reports import Report
from ...reports import dcr
from ...reports.base import Coordinates
from ...reports.base import DayHourMinute
from .base import ContextDecoder
from .context import Jma, Message


def _shift_month(year: int, month: int, months: int) -> tuple[int, int]:
    years, index = divmod(month - 1 + months, 12)
    return year + years, index + 1


class Decoder(ContextDecoder[Message]):
    def decode(self) -> Report:
        self.version = self.extract_field(214, 6)
        if self.version != 1:
            raise AzarashiInvalidMessageError(
                f'Unsupported JMA-DC Report Version: {self.version}',
                self)

        rc = self.extract_field(14, 3)
        dc = self.extract_field(17, 4)
        try:
            category, category_en = disaster_category[dc], disaster_category_en[dc]
        except KeyError as err:
            raise AzarashiInvalidMessageError(
                f'Undefined Disaster Category: {dc}',
                self) from err
        report_time = self._extract_report_time()
        it = self.extract_field(41, 2)

        next_decoder = _DECODERS.get(dc)
        if next_decoder is None:
            raise AzarashiInvalidMessageError(
                f'Unsupported Disaster Category: {category}',
                self)

        return next_decoder(Jma(
            **self.context.params(),
            version=self.version,
            report_classification=report_classification[rc],
            report_classification_en=report_classification_en[rc],
            report_classification_no=rc,
            disaster_category=category,
            disaster_category_en=category_en,
            disaster_category_no=dc,
            report_time=report_time,
            information_type=information_type[it],
            information_type_en=information_type_en[it],
            information_type_no=it,
        )).decode()

    def _extract_report_time(self) -> datetime:
        """The report time, with the year that puts its month within six months of the reception."""
        month = self.extract_field(21, 4)
        day = self.extract_field(25, 5)
        hour = self.extract_field(30, 5)
        minute = self.extract_field(35, 6)
        for value, valid, unit in ((month, range(1, 13), 'month'), (day, days, 'day'),
                                   (hour, hours, 'hour'), (minute, minutes, 'minute')):
            if value not in valid:
                raise AzarashiInvalidMessageError(
                    f'Invalid Report Time: {value} as {unit}',
                    self)

        received = self.context.timestamp
        year = received.year
        if month - received.month > 6:
            year -= 1
        elif received.month - month > 6:
            year += 1

        if month == 2 and day == 29 and not isleap(year):  # take the leap day closest to the reception time
            earlier = next(y for y in range(year - 1, year - 9, -1) if isleap(y))
            later = next(y for y in range(year + 1, year + 9) if isleap(y))
            year = min(earlier, later, key=lambda y: abs(datetime(y, 2, 29, hour, minute, tzinfo=UTC) - received))
        if day > monthrange(year, month)[1]:
            raise AzarashiInvalidMessageError(
                f'Invalid Report Time: {day} as day of month {month}',
                self)
        return datetime(year, month, day, hour, minute, tzinfo=UTC)


class Common(ContextDecoder[Jma]):
    def extract_entries(self, start: int, size: int, count: int) -> list[int]:
        """The positions of the entries of a list that are not empty, which is all bits 0."""
        positions = [start + i * size for i in range(count)]
        return [position for position in positions if self.extract_field(position, size) != 0]

    def extract_day_hour_min_raw(self, position: int) -> DayHourMinute:
        return {'day': self.extract_field(position, 5),
                'hour': self.extract_field(position + 5, 5),
                'minute': self.extract_field(position + 10, 6)}

    def extract_day_hour_min_field(self, position: int) -> tuple[datetime | None, DayHourMinute]:
        raw = self.extract_day_hour_min_raw(position)
        day, hour, minute = raw['day'], raw['hour'], raw['minute']
        if day not in days or hour not in hours or minute not in minutes:
            return None, raw

        reported = self.context.report_time
        year, month = reported.year, reported.month
        if day - reported.day > 15:
            year, month = _shift_month(year, month, -1)
        elif reported.day - day > 15:
            year, month = _shift_month(year, month, 1)
        if day > monthrange(year, month)[1]:  # e.g. the 31st taken as a day of February
            return None, raw

        return datetime(year, month, day, hour, minute, tzinfo=UTC), raw

    def extract_notification_on_disaster_prevention_fields(self, position: int) -> tuple[list[str], list[int]]:
        codes = [self.extract_field(entry, 9) for entry in self.extract_entries(position, 9, 3)]
        return [notification_on_disaster_prevention[co] for co in codes], codes

    def extract_lat_lon_field(self, position: int) -> tuple[str, Coordinates]:
        coordinates: Coordinates = {
            'lat_ns': self.extract_field(position, 1),
            'lat_d': self.extract_field(position + 1, 7),
            'lat_m': self.extract_field(position + 8, 6),
            'lat_s': self.extract_field(position + 14, 6),
            'lon_ew': self.extract_field(position + 20, 1),
            'lon_d': self.extract_field(position + 21, 8),
            'lon_m': self.extract_field(position + 29, 6),
            'lon_s': self.extract_field(position + 35, 6),
        }
        if is_position(coordinates):
            return dcr.Base.convert_lat_lon_to_str(coordinates), coordinates
        return latitude_and_longitude_undefined % latitude_and_longitude_code(coordinates), coordinates

    def extract_expected_tsunami_arrival_time_raw(self, position: int) -> DayHourMinute:
        return {'day': self.extract_field(position, 1),
                'hour': self.extract_field(position + 1, 5),
                'minute': self.extract_field(position + 6, 6)}

    def complete_expected_tsunami_arrival_time(self, raw: DayHourMinute) -> datetime | None:
        """The arrival time, or None when the hour and minute are not a time."""
        if raw['hour'] not in hours or raw['minute'] not in minutes:
            return None
        day = self.context.report_time + timedelta(days=raw['day'])
        return day.replace(hour=raw['hour'], minute=raw['minute'])


class EarthquakeEarlyWarning(Common):
    def decode(self) -> dcr.EarthquakeEarlyWarning:
        lgll = self.extract_field(47, 3)
        lgul = self.extract_field(50, 3)
        notifications, notifications_raw = self.extract_notification_on_disaster_prevention_fields(53)
        occurrence_time, occurrence_time_raw = self.extract_day_hour_min_field(80)
        de = self.extract_field(96, 9)
        ma = self.extract_field(105, 7)
        ep = self.extract_field(112, 10)
        ll = self.extract_field(122, 4)
        ul = self.extract_field(126, 4)
        regions = [i + 1 for i in range(80) if self.extract_field(130 + i, 1) == 1]

        return dcr.EarthquakeEarlyWarning(
            **self.context.params(),
            # 0 is no data: a code with a name, but no class for the report to show
            long_period_ground_motion_lower_limit=None if lgll == 0 else long_period_ground_motion_lower_limit[lgll],
            long_period_ground_motion_lower_limit_raw=lgll,
            long_period_ground_motion_upper_limit=None if lgul == 0 else long_period_ground_motion_upper_limit[lgul],
            long_period_ground_motion_upper_limit_raw=lgul,
            notifications_on_disaster_prevention=notifications,
            notifications_on_disaster_prevention_raw=notifications_raw,
            occurrence_time_of_earthquake=occurrence_time,
            occurrence_time_of_earthquake_raw=occurrence_time_raw,
            depth_of_hypocenter=depth_of_hypocenter[de],
            depth_of_hypocenter_raw=de,
            magnitude=eew_magnitude[ma],
            magnitude_raw=ma,
            assumptive=de == 10 and ma == 10,  # 10 km and M1.0, the fixed values of an assumed hypocenter
            seismic_epicenter=epicenter_and_hypocenter[ep],
            seismic_epicenter_raw=ep,
            seismic_intensity_lower_limit=seismic_intensity_lower_limit[ll],
            seismic_intensity_lower_limit_raw=ll,
            seismic_intensity_upper_limit=seismic_intensity_upper_limit[ul],
            seismic_intensity_upper_limit_raw=ul,
            eew_forecast_regions=[eew_forecast_region[region] for region in regions],
            eew_forecast_regions_raw=regions,
        )


class Hypocenter(Common):
    def decode(self) -> dcr.Hypocenter:
        notifications, notifications_raw = self.extract_notification_on_disaster_prevention_fields(53)
        occurrence_time, occurrence_time_raw = self.extract_day_hour_min_field(80)
        de = self.extract_field(96, 9)
        ma = self.extract_field(105, 7)
        ep = self.extract_field(112, 10)
        coordinates, coordinates_raw = self.extract_lat_lon_field(122)

        return dcr.Hypocenter(
            **self.context.params(),
            notifications_on_disaster_prevention=notifications,
            notifications_on_disaster_prevention_raw=notifications_raw,
            occurrence_time_of_earthquake=occurrence_time,
            occurrence_time_of_earthquake_raw=occurrence_time_raw,
            depth_of_hypocenter=depth_of_hypocenter[de],
            depth_of_hypocenter_raw=de,
            magnitude=hypocenter_magnitude[ma],
            magnitude_raw=ma,
            seismic_epicenter=epicenter_and_hypocenter[ep],
            seismic_epicenter_raw=ep,
            coordinates_of_hypocenter=coordinates,
            coordinates_of_hypocenter_raw=coordinates_raw,
        )


class SeismicIntensity(Common):
    def decode(self) -> dcr.SeismicIntensity:
        occurrence_time, occurrence_time_raw = self.extract_day_hour_min_field(53)
        entries = self.extract_entries(69, 9, 16)
        intensities = [self.extract_field(entry, 3) for entry in entries]
        prefectures = [self.extract_field(entry + 3, 6) for entry in entries]

        return dcr.SeismicIntensity(
            **self.context.params(),
            occurrence_time_of_earthquake=occurrence_time,
            occurrence_time_of_earthquake_raw=occurrence_time_raw,
            seismic_intensities=[seismic_intensity[es] for es in intensities],
            seismic_intensities_raw=intensities,
            prefectures=[prefecture[pl] for pl in prefectures],
            prefectures_raw=prefectures,
        )


class NankaiTroughEarthquake(Common):
    def decode(self) -> dcr.NankaiTroughEarthquake:
        ie = self.extract_field(53, 4)
        return dcr.NankaiTroughEarthquake(
            **self.context.params(),
            information_serial_code=information_serial_code[ie],
            information_serial_code_raw=ie,
            text_information=self.extract_field(57, 144).to_bytes(18, 'big'),
            page_number=self.extract_field(201, 6),
            total_page=self.extract_field(207, 6),
        )


class Tsunami(Common):
    def decode(self) -> dcr.Tsunami:
        notifications, notifications_raw = self.extract_notification_on_disaster_prevention_fields(53)
        dw = self.extract_field(80, 4)
        entries = self.extract_entries(84, 26, 5)
        arrivals_raw = [self.extract_expected_tsunami_arrival_time_raw(entry) for entry in entries]
        arrivals = [self.complete_expected_tsunami_arrival_time(raw) for raw in arrivals_raw]
        kinds = [expected_tsunami_arrival_time_kind(raw, arrival is not None)
                 for raw, arrival in zip(arrivals_raw, arrivals, strict=True)]
        heights = [self.extract_field(entry + 12, 4) for entry in entries]
        regions = [self.extract_field(entry + 16, 10) for entry in entries]

        return dcr.Tsunami(
            **self.context.params(),
            notifications_on_disaster_prevention=notifications,
            notifications_on_disaster_prevention_raw=notifications_raw,
            tsunami_warning_code=tsunami_warning_code[dw],
            tsunami_warning_code_raw=dw,
            expected_tsunami_arrival_times=arrivals,
            expected_tsunami_arrival_times_raw=arrivals_raw,
            expected_tsunami_arrival_time_types=[ja for ja, _ in kinds],
            expected_tsunami_arrival_time_types_en=[en for _, en in kinds],
            tsunami_heights=[tsunami_height[th] for th in heights],
            tsunami_heights_raw=heights,
            tsunami_forecast_regions=[tsunami_forecast_region[pl] for pl in regions],
            tsunami_forecast_regions_raw=regions,
        )


class NorthwestPacificTsunami(Common):
    def decode(self) -> dcr.NorthwestPacificTsunami:
        tp = self.extract_field(53, 3)
        entries = self.extract_entries(56, 28, 5)
        arrivals_raw = [self.extract_expected_tsunami_arrival_time_raw(entry) for entry in entries]
        arrivals = [self.complete_expected_tsunami_arrival_time(raw) for raw in arrivals_raw]
        heights = [self.extract_field(entry + 12, 9) for entry in entries]
        regions = [self.extract_field(entry + 21, 7) for entry in entries]

        return dcr.NorthwestPacificTsunami(
            **self.context.params(),
            tsunamigenic_potential_en=tsunamigenic_potential_en[tp],
            tsunamigenic_potential_raw=tp,
            expected_tsunami_arrival_times=arrivals,
            expected_tsunami_arrival_times_raw=arrivals_raw,
            expected_tsunami_arrival_time_types_en=[
                self._arrival_time_type(raw, arrival) for raw, arrival in zip(arrivals_raw, arrivals, strict=True)],
            tsunami_heights_en=[northwest_pacific_tsunami_height_en[th] for th in heights],
            tsunami_heights_raw=heights,
            coastal_regions_en=[coastal_region_en[pl] for pl in regions],
            coastal_regions_raw=regions,
        )

    def _arrival_time_type(self, raw: DayHourMinute, arrival: datetime | None) -> str:
        if arrival is not None:
            return 'Expected Tsunami Arrival Time'
        if has_arrived(raw):  # or the arrival time is unknown
            return 'Arrived or Unknown'
        return expected_tsunami_arrival_time_undefined_en % day_hour_minute_code(raw)


class Volcano(Common):
    def decode(self) -> dcr.Volcano:
        du = self.extract_field(50, 3)
        activity_time_raw = self.extract_day_hour_min_raw(53)
        dw = self.extract_field(69, 7)
        vo = self.extract_field(76, 12)
        governments = [self.extract_field(entry, 23) for entry in self.extract_entries(88, 23, 5)]

        return dcr.Volcano(
            **self.context.params(),
            ambiguity_of_activity_time_no=du,
            activity_time=self._complete_activity_time(activity_time_raw, du),
            activity_time_raw=activity_time_raw,
            volcanic_warning_code=volcanic_warning_code[dw],
            volcanic_warning_code_raw=dw,
            volcano_name=volcano_name[vo],
            volcano_name_raw=vo,
            local_governments=[local_government[lg] for lg in governments],
            local_governments_raw=governments,
        )

    def _complete_activity_time(self, raw: DayHourMinute, ambiguity: int) -> datetime | None:
        """Observed activity time (UTC) with the parts that the ambiguity marks as not valid set to 0.

        None when the ambiguity marks no part as valid, or when the valid parts are not a time.
        """
        if ambiguity >= 6:  # approximate month or year: day, hour and minute are not valid
            return None
        day = raw['day']
        hour = raw['hour'] if ambiguity <= 4 else 0  # approximate day: hour and minute are not valid
        minute = raw['minute'] if ambiguity <= 3 else 0  # approximate hour: minute is not valid
        if day not in days or hour not in hours or minute not in minutes:
            return None

        # the activity was observed before the report: take the last such day up to that of the report. The hour and
        # minute do not count, as one that is a little ahead would put the activity a month back
        year, month = self.context.report_time.year, self.context.report_time.month
        if day > self.context.report_time.day:
            year, month = _shift_month(year, month, -1)
        while day > monthrange(year, month)[1]:
            year, month = _shift_month(year, month, -1)

        return datetime(year, month, day, hour, minute, tzinfo=UTC)


class AshFall(Common):
    def decode(self) -> dcr.AshFall:
        activity_time, activity_time_raw = self.extract_day_hour_min_field(53)
        dw1 = self.extract_field(69, 2)
        vo = self.extract_field(71, 12)
        entries = self.extract_entries(83, 29, 4)
        times = [self.extract_field(entry, 3) for entry in entries]
        warnings = [self.extract_field(entry + 3, 3) for entry in entries]
        governments = [self.extract_field(entry + 6, 23) for entry in entries]

        return dcr.AshFall(
            **self.context.params(),
            activity_time=activity_time,
            activity_time_raw=activity_time_raw,
            ash_fall_warning_type=ash_fall_warning_type[dw1],
            ash_fall_warning_type_raw=dw1,
            volcano_name=volcano_name[vo],
            volcano_name_raw=vo,
            expected_ash_fall_times=[expected_ash_fall_time[ho] for ho in times],
            expected_ash_fall_times_raw=times,
            ash_fall_warning_codes=[ash_fall_warning_code[dw2] for dw2 in warnings],
            ash_fall_warning_codes_raw=warnings,
            local_governments=[local_government[lg] for lg in governments],
            local_governments_raw=governments,
        )


class Weather(Common):
    def decode(self) -> dcr.Weather:
        ar = self.extract_field(53, 3)
        entries = self.extract_entries(56, 24, 6)
        sub_categories = [self.extract_field(entry, 5) for entry in entries]
        regions = [self.extract_field(entry + 5, 19) for entry in entries]

        return dcr.Weather(
            **self.context.params(),
            weather_warning_state=weather_warning_state[ar],
            weather_warning_state_raw=ar,
            weather_related_disaster_sub_categories=[weather_related_disaster_sub_category[ww] for ww in sub_categories],
            weather_related_disaster_sub_categories_raw=sub_categories,
            weather_forecast_regions=[weather_forecast_region[pl] for pl in regions],
            weather_forecast_regions_raw=regions,
        )


class Flood(Common):
    def decode(self) -> dcr.Flood:
        entries = self.extract_entries(53, 44, 3)
        levels = [self.extract_field(entry, 4) for entry in entries]
        regions = [self.extract_field(entry + 4, 40) for entry in entries]

        return dcr.Flood(
            **self.context.params(),
            flood_warning_levels=[flood_warning_level[lv] for lv in levels],
            flood_warning_levels_raw=levels,
            flood_forecast_regions=[flood_forecast_region[pl] for pl in regions],
            flood_forecast_regions_raw=regions,
        )


class Marine(Common):
    def decode(self) -> dcr.Marine:
        entries = self.extract_entries(53, 19, 8)
        warnings = [self.extract_field(entry, 5) for entry in entries]
        regions = [self.extract_field(entry + 5, 14) for entry in entries]

        return dcr.Marine(
            **self.context.params(),
            marine_warning_codes=[marine_warning_code[dw] for dw in warnings],
            marine_warning_codes_raw=warnings,
            marine_forecast_regions=[marine_forecast_region[pl] for pl in regions],
            marine_forecast_regions_raw=regions,
        )


class Typhoon(Common):
    def decode(self) -> dcr.Typhoon:
        reference_time, reference_time_raw = self.extract_day_hour_min_field(53)
        dt = self.extract_field(69, 3)
        du = self.extract_field(80, 7)
        tn = self.extract_field(87, 7)
        sr = self.extract_field(94, 4)
        lc = self.extract_field(98, 4)
        coordinates, coordinates_raw = self.extract_lat_lon_field(102)
        pr = self.extract_field(143, 11)
        w1 = self.extract_field(154, 7)
        w2 = self.extract_field(161, 7)

        return dcr.Typhoon(
            **self.context.params(),
            reference_time=reference_time,
            reference_time_raw=reference_time_raw,
            reference_time_type=typhoon_reference_time_type[dt],
            reference_time_type_raw=dt,
            elapsed_time_from_reference_time=typhoon_elapsed_time_from_reference_time[du],
            elapsed_time_from_reference_time_raw=du,
            typhoon_number=typhoon_number[tn],
            typhoon_number_raw=tn,
            typhoon_scale_category=typhoon_scale_category[sr],
            typhoon_scale_category_raw=sr,
            typhoon_intensity_category=typhoon_intensity_category[lc],
            typhoon_intensity_category_raw=lc,
            coordinates_of_typhoon=coordinates,
            coordinates_of_typhoon_raw=coordinates_raw,
            central_pressure=typhoon_central_pressure[pr],
            central_pressure_raw=pr,
            maximum_wind_speed=typhoon_maximum_wind_speed[w1],
            maximum_wind_speed_raw=w1,
            maximum_gust_wind_speed=typhoon_maximum_gust_wind_speed[w2],
            maximum_gust_wind_speed_raw=w2,
        )


_DECODERS: dict[int, type[Common]] = {
    1: EarthquakeEarlyWarning,
    2: Hypocenter,
    3: SeismicIntensity,
    4: NankaiTroughEarthquake,
    5: Tsunami,
    6: NorthwestPacificTsunami,
    8: Volcano,
    9: AshFall,
    10: Weather,
    11: Flood,
    12: Typhoon,
    14: Marine,
}

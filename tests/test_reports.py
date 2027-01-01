"""Behaviour shared by every report: equality, hashing, parameters and the fallbacks of the base classes."""
import datetime

import pytest

import azarashi
from azarashi import reports
from azarashi.reports.base import Base
from azarashi.reports.base import MessagePartial
from qzqsm import with_fields
from samples import EEW
from samples import L_ALERT
from test_dcx import J_ALERT
from test_declared_types import REPORTS


def test_reports_of_the_same_message_are_equal():
    a = azarashi.decode(EEW)
    b = azarashi.decode(with_fields(EEW.replace(',55,', ',58,'), [(0, 8, 0x53)]))  # another satellite and preamble
    assert (a == b, hash(a) == hash(b), a != b) == (True, True, False)


def test_reports_of_other_messages_are_not_equal():
    a = azarashi.decode(EEW)
    assert a != azarashi.decode(with_fields(EEW, [(35, 6, 11)]))  # another report minute
    assert a != azarashi.decode(L_ALERT)
    assert a != a.raw and a != str(a) and a is not None


def test_the_raw_message_leaves_out_what_differs_between_satellites():
    dcr = azarashi.decode(EEW)
    assert dcr.raw == dcr.message[1:27] + bytes((dcr.message[27] & 0xF0,))  # without the preamble and the CRC
    dcx = azarashi.decode(L_ALERT)
    assert dcx.raw == dcx.message[3:27] + bytes((dcx.message[27] & 0xF0,))  # from the CAMF, without the designation mask


def test_get_params_is_a_copy():
    report = azarashi.decode(EEW)
    params = report.get_params()
    params['eew_forecast_regions'].append('どこか')
    params['magnitude'] = '9.9'
    assert report.magnitude == '7.2' and 'どこか' not in report.eew_forecast_regions


def test_get_params_leaves_out_absent_dcx_fields_and_copies_camf():
    report = azarashi.decode(L_ALERT)
    params = report.get_params()
    assert report.a11_international_library is None
    assert 'a11_international_library' not in params
    params['camf'].a2 = 0
    assert report.camf.a2 == 111


def test_base_report():
    report = Base('sentence', raw=b'raw')
    assert str(report) == str(report.__dict__)
    assert (report.sentence, report.raw) == ('sentence', b'raw')
    assert report.timestamp.utcoffset().total_seconds() == 0
    assert Base('sentence').raw == b''


def test_message_is_the_sentence_when_there_is_none():
    message = azarashi.decode(EEW).message
    report = MessagePartial(message=message, nmea=EEW)
    assert report.sentence is message


def test_dcx_camf_fields():
    report = azarashi.decode(L_ALERT)
    assert report.camf.get_params() == report.camf.__dict__
    assert report.camf.get_params() is not report.camf.__dict__  # a copy, as a report's get_params() gives
    assert str(report.camf) == str(report.camf.__dict__)
    assert repr(report.camf).startswith('CAMF(sdmt=')  # an address would say nothing and never repeat
    assert report.camf.a2 == 111


# Public construction/mutation/subclassing contracts, independent of decoder internals.
def _construction_samples():
    from qzqsm import jma, sentence
    return [jma(dc, []) for dc in (1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 14)] + [
        sentence([(8, 6, 44)]), L_ALERT,
    ]


@pytest.mark.parametrize('sentence', _construction_samples())
def test_reports_can_be_constructed_from_their_declared_fields(sentence, monkeypatch):
    from datetime import UTC, datetime
    from azarashi.reports.dcr import NankaiTroughEarthquake

    monkeypatch.setattr(NankaiTroughEarthquake, '_announcements', {})
    original = azarashi.decode(sentence, timestamp=datetime(2026, 9, 21, tzinfo=UTC))
    supplied = original.get_params()
    restored = type(original)(**supplied)
    assert restored == original and hash(restored) == hash(original)
    assert str(restored) == str(original)
    left, right = original.get_params(), restored.get_params()
    if 'camf' in left:
        left['camf'], right['camf'] = vars(left['camf']), vars(right['camf'])
    assert left == right


def test_report_mutation_does_not_redecode_related_fields():
    report = azarashi.decode(EEW)
    raw, message, nmea, magnitude_code = report.raw, report.message, report.nmea, report.magnitude_raw
    report.magnitude = '9.9'
    report.eew_forecast_regions.append('利用者の追記')
    report.application_note = {'tags': ['reviewed']}
    snapshot = report.get_params()
    assert snapshot['magnitude'] == '9.9'
    assert snapshot['eew_forecast_regions'][-1] == '利用者の追記'
    snapshot['application_note']['tags'].append('copied')
    assert report.application_note == {'tags': ['reviewed']}
    assert (report.raw, report.message, report.nmea, report.magnitude_raw) == (raw, message, nmea, magnitude_code)


def test_report_subclasses_keep_methods_and_concrete_type_equality():
    from azarashi.reports.dcr import EarthquakeEarlyWarning

    class AnnotatedWarning(EarthquakeEarlyWarning):
        def summary(self):
            return f'M{self.magnitude}'

    original = azarashi.decode(EEW)
    first = AnnotatedWarning(**original.get_params())
    second = AnnotatedWarning(**original.get_params())
    assert first.summary() == 'M7.2'
    assert str(first) == str(original)
    assert first == second and hash(first) == hash(second)
    assert first != original and original != first


@pytest.fixture
def local_time_is_tokyo(monkeypatch):
    """Pin the local time zone, which a time without one is read in."""
    import time
    if not hasattr(time, 'tzset'):
        pytest.skip('the time zone of a process cannot be set on Windows')
    monkeypatch.setenv('TZ', 'Asia/Tokyo')
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


TIMES = [  # every time a report takes, and the report type that takes it
    ('EarthquakeEarlyWarning', 'timestamp'),
    ('EarthquakeEarlyWarning', 'report_time'),
    ('EarthquakeEarlyWarning', 'occurrence_time_of_earthquake'),
    ('Hypocenter', 'occurrence_time_of_earthquake'),
    ('SeismicIntensity', 'occurrence_time_of_earthquake'),
    ('Volcano', 'activity_time'),
    ('AshFall', 'activity_time'),
    ('Typhoon', 'reference_time'),
    ('Tsunami', 'expected_tsunami_arrival_times'),
    ('NorthwestPacificTsunami', 'expected_tsunami_arrival_times'),
    ('LAlert', 'a6a7_hazard_onset_datetime'),
]


@pytest.mark.parametrize('name, field', TIMES)
def test_a_time_without_a_time_zone_is_local_time_kept_in_utc(local_time_is_tokyo, name, field):
    # the rule timestamp has always had, so that every time a report holds is in UTC
    params = next(r for r in REPORTS if type(r).__name__ == name).get_params()
    nine_in_tokyo = datetime.datetime(2026, 3, 1, 9, 0)
    listed = field.endswith('_times')  # a list running beside the regions: change its first time only
    params[field] = [nine_in_tokyo, *params[field][1:]] if listed else nine_in_tokyo
    report = getattr(reports.dcr if hasattr(reports.dcr, name) else reports.dcx, name)(**params)
    kept = getattr(report, field)[0] if listed else getattr(report, field)
    assert kept == datetime.datetime(2026, 3, 1, 0, 0, tzinfo=datetime.UTC) and kept.tzinfo is datetime.UTC
    assert report.to_json_dict()  # the time the JSON conversion refused before


def test_a_time_left_out_stays_left_out():
    from azarashi.reports.base import as_utc
    assert as_utc(None) is None


def test_a_time_in_another_zone_is_kept_in_utc():
    params = next(r for r in REPORTS if type(r).__name__ == 'Volcano').get_params()
    params['activity_time'] = datetime.datetime(2026, 3, 1, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
    kept = reports.dcr.Volcano(**params).activity_time
    assert kept == datetime.datetime(2026, 3, 1, 0, 0, tzinfo=datetime.UTC) and kept.tzinfo is datetime.UTC


# ---- is_test and action

def test_every_report_says_whether_it_is_a_test_and_what_it_does_as_its_json_does():
    seen = set()
    for report in REPORTS:
        record = report.to_json_dict()
        assert (report.is_test, report.action) == (record['is_test'], record.get('action'))
        seen.add(report.action)
        params = report.get_params()
        assert (params['is_test'], params['action']) == (report.is_test, report.action)
    assert seen >= {'issue', 'all_clear', 'test', None}


@pytest.mark.parametrize('fields, is_test, action', [
    ([(24, 2, 1), (40, 7, 95), (70, 10, 122)], False, 'issue'),
    ([(24, 2, 2), (40, 7, 95), (70, 10, 122)], False, 'update'),
    ([(24, 2, 3), (40, 7, 95), (70, 10, 122)], False, 'all_clear'),
    ([(24, 2, 1), (40, 7, 95), (70, 10, 129)], False, 'all_clear'),  # it cancels the call for evacuation
    ([(24, 2, 1), (40, 7, 95), (70, 10, 126)], True, 'test'),  # the instruction says that it is a test
    ([(24, 2, 1)], True, 'test'),  # the hazard does
    ([(24, 2, 0), (40, 7, 95), (70, 10, 129)], True, 'test'),
])
def test_what_a_j_alert_does_is_told_by_more_than_its_type(fields, is_test, action):
    report = azarashi.decode(with_fields(J_ALERT, fields))
    assert type(report) is azarashi.reports.dcx.JAlert
    assert (report.is_test, report.action) == (is_test, action)


@pytest.mark.parametrize('classification, information_type, is_test, action', [
    (1, 0, False, 'issue'), (1, 1, False, 'correction'), (1, 2, False, 'cancellation'), (1, 3, False, 'unrecognized'),
    (7, 0, True, 'issue'), (7, 2, True, 'cancellation')])
def test_what_a_dcr_report_does(classification, information_type, is_test, action):
    report = azarashi.decode(with_fields(EEW, [(14, 3, classification), (41, 2, information_type)]))
    assert (report.is_test, report.action) == (is_test, action)


@pytest.mark.parametrize('name, field, codes, action', [
    ('NorthwestPacificTsunami', 'tsunamigenic_potential_raw', 0, 'all_clear'),
    ('NorthwestPacificTsunami', 'tsunamigenic_potential_raw', 1, 'issue'),
    ('Flood', 'flood_warning_levels_raw', [1, 1], 'all_clear'),
    ('Flood', 'flood_warning_levels_raw', [1, 2], 'issue'),
    ('Flood', 'flood_warning_levels_raw', [], 'issue'),
    ('Marine', 'marine_warning_codes_raw', [0, 0], 'all_clear'),
    ('Marine', 'marine_warning_codes_raw', [0, 20], 'issue'),
    ('Marine', 'marine_warning_codes_raw', [], 'issue'),
])
def test_a_report_that_says_only_that_there_is_no_warning_is_an_all_clear(name, field, codes, action):
    report = next(r for r in REPORTS if type(r).__name__ == name)
    made = type(report)(**report.get_params() | {'information_type_no': 0, field: codes})
    assert made.action == action

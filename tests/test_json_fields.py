"""All the fields of a report as JSON, which --verbose writes."""
import datetime
import json

import pytest

import azarashi
from azarashi.json.fields import fields_as_json
from samples import EEW
from samples import L_ALERT
from test_declared_types import REPORTS


@pytest.mark.parametrize('report', REPORTS, ids=lambda report: type(report).__name__)
def test_every_field_is_there_in_its_order(report):
    params, fields = report.get_params(), json.loads(fields_as_json(report))
    assert list(fields) == list(params)
    for name, value in params.items():
        if value is None or isinstance(value, (str, int, float)):
            assert fields[name] == value
        elif isinstance(value, bytes):
            assert bytes.fromhex(fields[name]) == value
        elif isinstance(value, datetime.datetime):
            assert fields[name].endswith('Z') and datetime.datetime.fromisoformat(fields[name]) == value


def test_the_codes_of_a_dcx_warning_are_an_object():
    report = azarashi.decode(L_ALERT)
    assert json.loads(fields_as_json(report))['camf'] == report.camf.get_params()


def test_whole_numbers_have_no_fraction_part():
    report = azarashi.decode(L_ALERT)
    report.a16_ellipse_azimuth = 45.0
    assert '"a16_ellipse_azimuth": 45,' in fields_as_json(report)


@pytest.mark.parametrize('value, expected', [
    (datetime.datetime(2026, 9, 1, 12, tzinfo=datetime.UTC), '2026-09-01T12:00:00Z'),
    (datetime.datetime(2026, 9, 1, 12, 0, 0, 250000, datetime.UTC), '2026-09-01T12:00:00.25Z'),
    (datetime.datetime(2026, 9, 1, 12), '2026-09-01T12:00:00'),
    ((1.5, b'\x0f', {1: None}), [1.5, '0F', {'1': None}]),
    (1 + 2j, '(1+2j)'),  # what JSON has no form for is there as text
])
def test_attributes_that_a_program_has_added(value, expected):
    report = azarashi.decode(EEW)
    report.note = value
    assert json.loads(fields_as_json(report))['note'] == expected

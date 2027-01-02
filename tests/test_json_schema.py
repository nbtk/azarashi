"""Validate JSON output and saved examples against the bundled wire contract and code tables."""
import copy
import datetime
import json
import re
from pathlib import Path

import pytest

from azarashi import decode, json_code_tables, json_schema
from azarashi.decoders import nmea
from azarashi.definitions.camf.is_test import JAPANESE_TESTS
from azarashi.definitions.camf.action import RELEASES
from azarashi.json.hazard_types import CAMF_HAZARD_TYPES, DCR_EVENT_TYPES
from azarashi.json.model import DCR_TYPES, TYPE_NAMES
from azarashi.json.quantities import PROFILES
from azarashi.json.tables import DCX, DETAIL_TABLES, DETAILS, TABLES
from azarashi.json.tables import code_tables as built_code_tables
from azarashi.json.values import moved
from azarashi.json.values import position as json_position
import ewss
from examples.generate import code_tables_text, fixtures
from qzqsm import jma, nmea_checksum, with_fields
from strict_schema import strict
from test_dcr import EEW, NWP, TSUNAMI, _with_arrival_time
from test_dcx_fields import B4_FIELDS, ELLIPSE, JAPAN, _decode, dcx
from test_declared_types import REPORTS, _declared
from test_english import VOLCANO
from test_golden import LOGS, TESTS

# skip this file alone, rather than stopping the whole suite at collection
jsonschema = pytest.importorskip('jsonschema', reason="pip install 'jsonschema[format]'")
Draft202012Validator, FormatChecker = jsonschema.Draft202012Validator, jsonschema.FormatChecker

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'docs/json'
PUBLISHED = json_schema()
SCHEMA = strict(PUBLISHED)  # azarashi's own output: nothing it has not defined
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
CODE_TABLES = json_code_tables()['tables']


def record(name):
    return next(r for r in REPORTS if type(r).__name__ == name).to_json_dict()


def _put(row, path, value):
    """Set the value at a path that the record has up to its last step."""
    for step in path[:-1]:
        row = row[step]
    row[path[-1]] = value


# ---------------------------------------------------------------- the schema and the saved files

def test_schema_is_valid_and_reproducible():
    Draft202012Validator.check_schema(PUBLISHED)
    Draft202012Validator.check_schema(SCHEMA)
    assert json_schema() == PUBLISHED


def test_the_bundled_schema_is_the_one_the_conversion_tables_build():
    from examples.schema import schema_text
    assert (ROOT / 'azarashi/json/schemas/report-v3.schema.json').read_text(encoding='utf-8') == schema_text()


def test_the_published_schema_takes_keys_and_report_types_added_later():
    published = Draft202012Validator(PUBLISHED, format_checker=FormatChecker())
    row = record('Tsunami')
    for path in [('added_later',), ('event', 'added_later'), ('areas', 0, 'added_later'),
                 ('areas', 0, 'wave_height', 'added_later')]:
        changed = copy.deepcopy(row)
        _put(changed, path, 1)
        assert published.is_valid(changed), path
        assert not VALIDATOR.is_valid(changed), path
    for name, path, value in [
            ('LAlert', ('event', 'type'), 'meteor_shower'),
            ('LAlert', ('instructions',), [{'code': '200', 'en': 'Wear a helmet.'}]),
            ('Tsunami', ('areas', 0, 'code'), '999')]:
        changed = record(name)
        _put(changed, path, value)
        assert published.is_valid(changed), path
    later = {**record('NullMsg'), 'type': 'galileo.ews.alert', 'message_id': 'galileo.ews:00', 'anything': 1}
    later['reception'] = record('EmergencyWarning')['reception']
    assert published.is_valid(later)
    assert not VALIDATOR.is_valid(later)
    assert not published.is_valid({**later, 'type': 'Not A Type'})


def test_the_published_schema_closes_no_object():
    text = json.dumps(PUBLISHED)
    assert 'additionalProperties' not in text and 'unevaluatedProperties' not in text


def test_every_definition_of_the_schema_is_used():
    text = json.dumps(PUBLISHED)
    assert [name for name in PUBLISHED['$defs'] if f'"#/$defs/{name}"' not in text] == []


@pytest.mark.parametrize('report', REPORTS)
def test_real_and_crafted_reports_conform(report):
    VALIDATOR.validate(report.to_json_dict())


def _numbers(part):
    if isinstance(part, dict | list):
        return [number for each in (part.values() if isinstance(part, dict) else part) for number in _numbers(each)]
    return [part] if isinstance(part, int | float) and not isinstance(part, bool) else []


def test_a_whole_number_has_no_fraction_part():
    found = [number for report in REPORTS for number in _numbers(report.to_json_dict())]
    assert [number for number in found if isinstance(number, float) and number.is_integer()] == []
    assert any(isinstance(number, float) for number in found)
    lines = ''.join(report.to_ndjson() for report in REPORTS)
    assert re.findall(r'":-?\d+\.0+[,}]', lines) == []


def test_saved_examples_are_complete_reproducible_and_cover_all_types():
    rows = [json.loads(line) for line in (FOLDER / 'report-v3.examples.ndjson').read_text(encoding='utf-8').splitlines()]
    assert rows == json.loads((FOLDER / 'report-v3.examples.pretty.json').read_text(encoding='utf-8'))
    assert rows == [r.to_json_dict() for r in fixtures()]
    assert {r['type'] for r in rows} == set(TYPE_NAMES.values())
    for row in rows:
        VALIDATOR.validate(row)


def _nulls(node):
    if isinstance(node, dict):
        return sum(map(_nulls, node.values()))
    return sum(map(_nulls, node)) if isinstance(node, list) else node is None


def test_no_value_is_null():
    for report in REPORTS:
        assert _nulls(report.to_json_dict()) == 0


def _parts(node):
    yield node
    for value in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
        yield from _parts(value)


@pytest.mark.parametrize('document', ['json.md', 'json.ja.md'])
def test_every_example_in_the_document_is_what_a_record_gives(document):
    records = [report.to_json_dict() for report in [*fixtures(), *REPORTS]]
    records += [decode(with_fields(VOLCANO, [(50, 3, du)])).to_json_dict() for du in range(8)]
    given = [part for row in records for part in _parts(row)]
    examples = [json.loads(body) for body in
                re.findall(r'```json\n(.*?)```', (ROOT / 'docs' / document).read_text(encoding='utf-8'), re.S)]
    assert len(examples) == 10
    for example in examples:
        if 'tables' in example:
            for name, table in example['tables'].items():
                assert table['codes'] == CODE_TABLES[name]['codes']
        else:
            assert example in given, example


def test_the_document_names_every_key_and_state():
    text = (ROOT / 'docs/json.md').read_text(encoding='utf-8')
    words = {word for report in REPORTS for part in _parts(report.to_json_dict()) if isinstance(part, dict)
             for word in [*part, *([part['state']] if 'state' in part else []), part.get('action', 'action')]}
    assert sorted(word for word in words | set(TYPE_NAMES.values()) | set(DETAILS.values())
                  if f'`{word}`' not in text and f'"{word}"' not in text) == []


# ---------------------------------------------------------------- what every record has

@pytest.mark.parametrize('field', ['schema_version', 'type', 'message_id', 'is_test', 'action', 'title', 'issuer',
                                   'issued_at', 'priority', 'warning', 'event', 'areas', 'instructions', 'reception'])
def test_the_keys_of_a_type_are_required(field):
    row = record('Tsunami')
    row.update(is_test=False, priority={'code': '1', 'ja': '最優先', 'en': 'Maximum Priority'})
    VALIDATOR.validate(row)
    del row[field]
    assert not VALIDATOR.is_valid(row)


@pytest.mark.parametrize('path,value', [
    (('schema_version',), 2), (('is_test',), 'yes'), (('unknown',), 1),
    (('message_id',), 'qzss.dcr:AF'), (('message_id',), 'qzss.dcr:a'), (('message_id',), 'af89'),
    (('reception', 'nmea'), ''), (('reception', 'nmea'), '$QZQSM,55,broken*00'),
    (('reception', 'at'), '2026-02-30T01:00:00.000Z'), (('reception', 'at'), '2026-03-01T01:00:00+09:00'),
    (('reception', 'satellite_prn'), None), (('reception', 'satellite_prn'), '55'),
    (('title', 'en'), 1), (('title', 'ja'), ''), (('title',), {}),
    (('action',), 'update'), (('action',), 'test'), (('series',), '111.1'), (('ellipses',), []),
    (('event', 'type'), 'earthquake'), (('event', 'time'), {'at': '2026-03-01T01:00:00Z'}),
    (('areas', 0, 'type'), 'prefecture'),
    (('areas', 0, 'wave_height'), {'value': 3, 'unit': 'm'}),  # the height is a range, never one number
    (('areas', 0, 'wave_height', 'unit'), 'km'), (('areas', 0, 'wave_height', 'state'), 'lifted'),
    (('areas', 0, 'arrival'), {}), (('areas', 0, 'arrival'), {'at': '2026-03-01T01:00:00Z', 'state': 'arrived'}),
    (('warning', 'state'), 'unrecognized'),  # which has no name
])
def test_a_value_a_record_cannot_have_is_rejected(path, value):
    row = record('Tsunami')
    VALIDATOR.validate(row)
    _put(row, path, value)
    assert not VALIDATOR.is_valid(row)


@pytest.mark.parametrize('name,path,value', [
    ('LAlert', ('severity', 'level'), 'great'),
    ('LAlert', ('severity',), {'code': '9', 'state': 'unrecognized', 'en': 'x'}),
    ('LAlert', ('event', 'type'), 'party'),
    ('LAlert', ('event', 'duration', 'unit'), 'min'),
    ('LAlert', ('series',), '111.1.36'),
    ('LAlert', ('issued_at',), '2026-03-01T01:00:00Z'),
    ('LAlert', ('action',), 'cancellation'),
    ('JAlert', ('ellipses',), []),
    ('OutsideJapan', ('areas',), []),
    ('OutsideJapan', ('series',), '111.1.36.0'),
    ('EmergencyWarning', ('areas',), []),
    ('OutsideJapan', ('ellipses', 0, 'latitude'), 500),
    ('OutsideJapan', ('ellipses', 0, 'longitude'), 200),
    ('OutsideJapan', ('ellipses', 0, 'semi_major_axis_km'), -1),
    ('OutsideJapan', ('ellipses', 0, 'semi_minor_axis_km'), 0),
    ('OutsideJapan', ('ellipses', 0, 'bearing_deg'), 180),
    ('NankaiTroughEarthquake', ('page', 'number'), 64),
    ('NankaiTroughEarthquake', ('page', 'total'), -1),
    ('Hypocenter', ('event', 'depth'), {'value': 10, 'unit': 'm'}),
    ('Hypocenter', ('event', 'depth'), {'value': 10, 'unit': 'km', 'min': 1}),
    ('Hypocenter', ('event', 'time', 'precision'), 'day'),
    ('Volcano', ('event', 'time'), {'at': '2026-03-01T01:00:00Z', 'approximate': True, 'precision': 'month'}),
    ('NullMsg', ('is_test',), True),
    ('NullMsg', ('areas',), []),
    ('NullMsg', ('action',), 'issue'),
])
def test_a_value_its_type_cannot_have_is_rejected(name, path, value):
    row = record(name)
    VALIDATOR.validate(row)
    _put(row, path, value)
    assert not VALIDATOR.is_valid(row)


def test_an_area_keeps_what_the_message_says_of_it():
    for field in ('type', 'code', 'wave_height', 'arrival'):
        row = record('Tsunami')
        del row['areas'][0][field]
        assert not VALIDATOR.is_valid(row)
    row = record('OutsideJapan')
    del row['ellipses'][0]['semi_minor_axis_km']
    assert not VALIDATOR.is_valid(row)


def test_a_wrong_report_type_is_rejected():
    assert not VALIDATOR.is_valid({**record('Tsunami'), 'type': 'qzss.dcr.hypocenter'})


#: the keys that a type can use, beside those that every warning has
LISTS = {
    'EarthquakeEarlyWarning': {'areas', 'instructions'}, 'Hypocenter': {'instructions'}, 'SeismicIntensity': {'areas'},
    'NankaiTroughEarthquake': set(), 'Tsunami': {'areas', 'instructions'}, 'NorthwestPacificTsunami': {'areas'},
    'Volcano': {'areas'}, 'AshFall': {'areas'}, 'Weather': {'areas'}, 'Flood': {'areas'}, 'Typhoon': set(),
    'Marine': {'areas'}, 'NullMsg': set(), 'OutsideJapan': {'ellipses', 'instructions'},
    'LAlert': {'areas', 'ellipses', 'instructions'}, 'JAlert': {'areas', 'instructions'},
    'MTInfo': {'areas', 'ellipses', 'instructions'}, 'Unknown': {'ellipses', 'instructions'},
    'EmergencyWarning': {'ellipses', 'instructions'},
}


def test_a_list_is_there_where_the_type_can_use_it_and_nowhere_else():
    assert set(LISTS) == set(TYPE_NAMES)
    for report in REPORTS:
        row = report.to_json_dict()
        assert row.keys() & {'areas', 'ellipses', 'instructions'} == LISTS[type(report).__name__], row['type']


def test_no_target_area_is_an_empty_list():
    row = _decode(dcx(**JAPAN, a3=1, ex1=0)).to_json_dict()
    assert row['areas'] == []
    VALIDATOR.validate(row)


def test_the_null_message_has_no_warning():
    assert list(record('NullMsg')) == ['schema_version', 'type', 'message_id', 'is_test', 'reception']


def test_the_message_id_names_the_message_and_not_its_reception():
    for report in REPORTS:
        row = report.to_json_dict()
        system, content = row['message_id'].split(':')
        assert system == '.'.join(row['type'].split('.')[:2])
        assert content == report.raw.hex()
    # the same message from another satellite, received at another time
    sentence = dcx(**JAPAN, a3=1, a14=1)
    body = sentence[1:].split('*')[0].replace('QZQSM,55,', 'QZQSM,57,')
    received = datetime.datetime(2026, 3, 7, 6, 0, tzinfo=datetime.UTC)
    one = nmea.Decoder(sentence, timestamp=received).decode().to_json_dict()
    other = nmea.Decoder(f'${body}*{nmea_checksum(body)}',
                         timestamp=received + datetime.timedelta(minutes=5)).decode().to_json_dict()
    assert one['reception'] != other['reception']
    assert one['message_id'] == other['message_id']


def test_the_message_id_is_the_same_whatever_the_preamble_and_the_satellite_designation():
    ids = {_decode(dcx([(0, 8, preamble)], **JAPAN, a3=1, a14=1, sdmt=1, sdm=mask)).to_json_dict()['message_id']
           for preamble, mask in [(0x9A, 0), (0x53, 0x1ff), (0xC6, 0x0f0)]}
    assert len(ids) == 1


def test_the_sentence_of_a_record_gives_the_same_record():
    for report in REPORTS:
        row = report.to_json_dict()
        if row['type'] == 'galileo.ewss.emergency_warning':
            continue  # test_ewss.py
        again = decode(row['reception']['nmea'], 'nmea', timestamp=report.timestamp).to_json_dict()
        row.pop('text', None)  # an assembled text depends on what came before
        again.pop('text', None)
        assert again == row


# ---------------------------------------------------------------- what the message does

@pytest.mark.parametrize('name,series', [
    ('Tsunami', None), ('NankaiTroughEarthquake', None), ('OutsideJapan', None), ('Unknown', None),
    ('LAlert', r'111\.1\.\d+\.\d+'), ('JAlert', r'111\.2\.\d+'), ('MTInfo', r'111\.\d+\.\d+\.\d+'),
    ('EmergencyWarning', r'\d+\.\d+\.\d+\.[01]\.\d+'),
])
def test_a_series_where_the_specification_says_what_belongs_together(name, series):
    row = record(name)
    assert ('series' in row) is (series is not None)
    assert series is None or re.fullmatch(series, row['series'])


def test_an_alert_and_its_all_clear_are_one_series_and_another_area_another():
    # A2, A3, A4 and EX1 name an L-Alert
    def row(a1, ex1):
        return _decode(dcx(a1=a1, a2=111, a3=1, a4=36, ex1=ex1)).to_json_dict()
    alert, all_clear, elsewhere = row(1, 43213), row(3, 43213), row(1, 43214)
    assert (alert['action'], all_clear['action']) == ('issue', 'all_clear')
    assert alert['series'] == all_clear['series'] != elsewhere['series']
    assert alert['message_id'] != all_clear['message_id']


def test_the_pages_of_one_nankai_announcement_have_its_name():
    pages = {}
    for report in REPORTS:
        if type(report).__name__ == 'NankaiTroughEarthquake':
            row = report.to_json_dict()
            pages.setdefault(row['page']['announcement'], {})[row['page']['number']] = row['message_id']
            assert ('text' in row) is report.completed
    announcement = max(pages.values(), key=len)
    assert len(announcement) > 1  # the pages of one announcement, or the test proves nothing
    assert len(set(announcement.values())) == len(announcement)  # each page its own message


def test_the_name_of_an_announcement_is_in_utc():
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'NankaiTroughEarthquake'))
    name = report.to_json_dict()['page']['announcement']
    report.report_time = report.report_time.astimezone(datetime.timezone(datetime.timedelta(hours=9)))
    assert report.to_json_dict()['page']['announcement'] == name


@pytest.mark.parametrize('beyond', [False, True])
def test_a_page_that_is_not_one_of_the_text_is_unrecognized(beyond):
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'NankaiTroughEarthquake'))
    report.page_number = report.total_page + 1 if beyond else 0
    row = report.to_json_dict()
    assert row['page']['state'] == 'unrecognized' and 'announcement' not in row['page'] and 'text' not in row
    VALIDATOR.validate(row)


@pytest.mark.parametrize('a1,action', list(enumerate(['test', 'issue', 'update', 'all_clear'])))
def test_the_action_of_a_camf_warning(a1, action):
    row = _decode(dcx(a1=a1, a2=111, a3=1, a4=36, ex1=43213)).to_json_dict()
    assert (row['action'], row['is_test']) == (action, a1 == 0)
    VALIDATOR.validate(row)


@pytest.mark.parametrize('code,action', [(0, 'issue'), (1, 'correction'), (2, 'cancellation'), (3, 'unrecognized')])
def test_the_action_of_a_dcr_report(code, action):
    row = decode(with_fields(TSUNAMI, [(41, 2, code)])).to_json_dict()
    assert row['action'] == action
    VALIDATOR.validate(row)


def test_a_dcr_report_that_only_lifts_warnings_is_an_all_clear():
    def changed(name, **fields):
        report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == name and r.information_type_no == 0))
        for field, value in fields.items():
            given = getattr(report, field)
            fields[field] = [value(i, v) for i, v in enumerate(given)] if callable(value) else value
        row = type(report)(**report.get_params() | fields).to_json_dict()
        VALIDATOR.validate(row)
        return row

    assert changed('Weather', weather_warning_state_raw=1)['action'] == 'issue'
    row = changed('Weather', weather_warning_state_raw=2)
    assert row['action'] == 'all_clear'
    assert all(area['warning']['state'] == 'lifted' and area['warning']['ja'] for area in row['areas'])
    assert changed('Weather', weather_warning_state_raw=0)['action'] == 'unrecognized'
    unknown = changed('Weather', weather_warning_state_raw=2, weather_related_disaster_sub_categories_raw=lambda i, v: 8)
    assert unknown['action'] == 'all_clear' and unknown['areas'][0]['warning'] == {'code': '8', 'state': 'lifted'}
    for code in (1, 2):
        assert changed('Tsunami', tsunami_warning_code_raw=code)['action'] == 'all_clear'
    for code, action in ((11, 'all_clear'), (21, 'all_clear'), (35, 'all_clear'), (12, 'issue'), (52, 'issue')):
        assert changed('Volcano', volcanic_warning_code_raw=code)['action'] == action
    assert changed('Flood', flood_warning_levels_raw=lambda i, v: 1)['action'] == 'all_clear'
    for code, action in ((1, 'correction'), (2, 'cancellation')):  # which say more than that the warnings are lifted
        assert changed('Flood', flood_warning_levels_raw=lambda i, v: 1, information_type_no=code)['action'] == action
    assert changed('Marine', marine_warning_codes_raw=lambda i, v: 0)['action'] == 'all_clear'
    mixed = changed('Marine', marine_warning_codes_raw=lambda i, v: 0 if i else 20)
    assert mixed['action'] == ('issue' if len(mixed['areas']) else 'all_clear')
    assert mixed['areas'][0]['warning'].get('state') is None


def test_a_mixed_report_lifts_only_some_of_its_warnings():
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'Marine' and len(r.marine_warning_codes_raw) > 1))
    report.marine_warning_codes_raw = [0] + [20] * (len(report.marine_warning_codes_raw) - 1)
    row = report.to_json_dict()
    assert row['action'] == 'issue'
    assert [area['warning'].get('state') for area in row['areas'][:2]] == ['lifted', None]


@pytest.mark.parametrize('a3,a11,action', [
    (2, 126, 'test'), (2, 136, 'test'), (1, 126, 'test'),
    (2, 129, 'all_clear'), (2, 130, 'all_clear'), (2, 131, 'all_clear'), (2, 135, 'all_clear'), (2, 128, 'issue'),
    (1, 129, 'issue'),  # an L-Alert ends with A1
])
def test_a_j_alert_that_cancels_the_call_for_evacuation_is_an_all_clear(a3, a11, action):
    def row(**fields):
        row = _decode(dcx(**{'a1': 1, 'a2': 111, 'a3': a3, 'a4': 8, 'a9': 1, 'a11': a11, 'ex1': 0, 'ex8': 0, 'ex9': 0,
                             **fields})).to_json_dict()
        VALIDATOR.validate(row)
        return row

    assert (row()['action'], row()['is_test']) == (action, action == 'test')
    assert row(a1=2)['action'] == ('update' if action == 'issue' else action)
    assert row(a10=1)['action'] == row(a9=0)['action'] == 'issue'  # an instruction of another library ends nothing


@pytest.mark.parametrize('country,fields,is_test', [
    (219, {'a11': 29 << 5}, True), (219, {'a11': 29 << 5 | 31}, True), (219, {'a11': 28 << 5 | 31}, False),
    (219, {'a11': 30 << 5}, False), (219, {'a11': 126}, False), (219, {'a11': 136}, False),  # tests in Japan only
    (219, {'a11': 29 << 5, 'a10': 1}, False), (219, {'a11': 29 << 5, 'a9': 1}, False),  # which azarashi cannot read
    (219, {'a4': 113}, True), (219, {'a4': 113, 'a9': 1}, True), (219, {'a4': 113, 'a10': 1}, False),
    (111, {'a11': 29 << 5}, True), (111, {'a9': 1, 'a11': 126}, True), (111, {'a9': 1, 'a11': 29 << 5}, False),
])
def test_a_message_that_says_it_is_a_test_is_one_in_the_json_and_the_text(country, fields, is_test):
    alert = {'a1': 1, 'a2': country, 'a3': 1, 'a4': 8, 'a9': 0, **fields}
    for report in (_decode(dcx(**alert)), decode(f"{int(ewss.message(ewss.camf(**{**ewss.ITALY, **alert})), 2):040x}", 'hex')):
        row = report.to_json_dict()
        assert (row['is_test'], row['action']) == (is_test, 'test' if is_test else 'issue')
        assert ('*** This is a test message ***' in str(report)) is is_test
        VALIDATOR.validate(row)


def test_the_instructions_that_cancel_a_call_or_tell_of_a_test_say_so():
    from azarashi.definitions.camf.a11_international_library import a11_international_library
    assert [code for code, text in a11_international_library.items() if 'test' in text] == [29]
    from azarashi.definitions.camf.a11_japanese_library import a11_japanese_library_ja
    for said, codes in (('避難の呼びかけを解除します', RELEASES), ('テストです', JAPANESE_TESTS)):
        assert {code for code, text in a11_japanese_library_ja.items() if said in text} == codes


def test_the_test_flag_of_every_logged_report():
    seen = set()
    for log, received in LOGS.items():
        for line in open(f'{TESTS}/{log}', encoding='utf-8'):
            if not line.startswith('$QZQSM'):
                continue
            report = nmea.Decoder(line.strip(), timestamp=received).decode()
            row = report.to_json_dict()
            if row['type'].startswith('qzss.dcr.'):
                expected = report.report_classification_no == 7
                assert ('priority' in row) is not expected
            else:
                expected = row.get('action') == 'test'
            assert row['is_test'] is expected
            seen.add((row['type'].split('.')[1], row['is_test']))
    assert seen == {('dcr', True), ('dcr', False), ('dcx', True), ('dcx', False)}


@pytest.mark.parametrize('name,version,given', [
    ('LAlert', 1, False), ('JAlert', 0, True), ('MTInfo', 2, True), ('OutsideJapan', 0, False),
    ('OutsideJapan', 5, False), ('Unknown', 1, False), ('Tsunami', 1, False), ('Tsunami', 2, True),
])
def test_a_format_version_is_given_where_azarashi_does_not_know_it(name, version, given):
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == name))
    setattr(report, 'version' if name == 'Tsunami' else 'dcx_version', version)
    row = report.to_json_dict()
    assert row.get('format_version') == ({'code': str(version), 'state': 'unrecognized'} if given else None)
    VALIDATOR.validate(row)


# ---------------------------------------------------------------- named values and the code tables

def _tables(node, path=()):
    """The code tables of the fields of a definition, by path, as the schema names them in its descriptions."""
    if '$ref' in node:
        node = {**SCHEMA['$defs'][node['$ref'].rsplit('/', 1)[1]], **{k: v for k, v in node.items() if k != '$ref'}}
    found = {}
    for option in [node, *node.get('oneOf', []), *node.get('anyOf', [])]:
        match = re.search(r'A code of (?:the|a) table (?:that begins with )?([a-z0-9_.]+?)\.?( of the country\.)?$',
                          option.get('description', '').split(': ')[-1].replace('a code', 'A code'))
        if match:
            found.setdefault(path, set()).add(match[1])
    for part in [*node.get('allOf', []), *(o for key in ('oneOf', 'anyOf') for o in node.get(key, []))]:
        for key, tables in _tables(part, path).items():
            found.setdefault(key, set()).update(tables)
    for key, value in node.get('properties', {}).items():
        for where, tables in _tables(value, (*path, key)).items():
            found.setdefault(where, set()).update(tables)
    if 'items' in node:
        for where, tables in _tables(node['items'], path).items():
            found.setdefault(where, set()).update(tables)
    return found


def _coded(node, path=()):
    """Every code in a record with its path, and what the record says beside it."""
    if isinstance(node, dict):
        if 'code' in node:
            yield path, node
        for key, value in node.items():
            yield from _coded(value, (*path, key))
    elif isinstance(node, list):
        for value in node:
            yield from _coded(value, path)


def test_every_code_in_a_record_is_in_the_code_table_that_the_schema_names():
    checked, names = 0, {name: _tables(SCHEMA['$defs'][name]) for name in TYPE_NAMES}
    for report in REPORTS:
        name = type(report).__name__
        for path, value in _coded(report.to_json_dict()):
            if path in (('format_version',), ('event',)):  # the event is checked below
                continue
            tables = names[name][path]
            entries = [table['codes'][value['code']] for key, table in CODE_TABLES.items()
                       if any(key == t or key.startswith(t + '.') for t in tables) and value['code'] in table['codes']]
            if value.get('state') == 'unrecognized':
                assert set(value) - {'type', 'position', 'country', 'warning', 'wave_height', 'arrival', 'after',
                                     'intensity'} == {'code', 'state'}, value
                continue
            assert entries, (path, value)
            said = {key: value[key] for key in value if key in
                    {'state', 'min', 'max', 'unit', 'grade', 'level', 'ja', 'en'}}
            if value.get('state') == 'assumed' or value.get('state') == 'lifted' and name == 'Weather':
                del said['state']  # which another field of the message gives
            assert said in entries, (path, value)
            checked += 1
    assert checked > 1000, checked


def test_the_code_tables_are_the_catalogue_and_the_docs_file_is_the_same():
    assert json_code_tables() == built_code_tables()
    assert (FOLDER / 'code-tables-v3.json').read_text(encoding='utf-8') == code_tables_text(json_code_tables())
    assert json.loads((FOLDER / 'code-tables-v3.json').read_text(encoding='utf-8')) == json_code_tables()


def test_a_code_table_gives_what_a_record_says_beside_the_code():
    allowed = {'state', 'type', 'category', 'definition', 'grade', 'level', 'min', 'max', 'unit', 'ja', 'en'}
    for name, table in CODE_TABLES.items():
        assert set(table) == {'source', 'codes'}, name
        for code, entry in table['codes'].items():
            assert entry and set(entry) <= allowed, (name, code)
            assert entry.keys() & {'ja', 'en'}, (name, code)
            assert '' not in entry.values() and None not in entry.values(), (name, code)
            assert entry.get('state') != 'unrecognized', (name, code)  # a code the table lists has a name


def test_no_two_codes_of_a_table_are_spelled_alike():
    for table in TABLES.values():
        exact = PROFILES[table.name][0] if table.name in PROFILES else {}
        named = [code for code in table.codes if code not in exact]
        assert len({table.spell(code) for code in named}) == len(named), table.name


def test_a_table_names_the_specification_that_defines_it():
    for name, table in CODE_TABLES.items():
        prefix = name.split('.')[0] if name.startswith('camf.') else '.'.join(name.split('.')[:2])
        spec = {'camf': 'CAMF', 'qzss.dcr': 'IS-QZSS-DCR', 'qzss.dcx': 'IS-QZSS-DCX'}[prefix]
        source = table['source']  # A3 and the Japanese library are CAMF fields whose codes DCX lists
        assert source.startswith(spec) or (prefix == 'camf' and source.startswith('IS-QZSS-DCX')), name


def test_every_provider_table_is_that_of_dcx():
    providers = {name: table for name, table in CODE_TABLES.items() if name.startswith('camf.a3_provider_identifier.')}
    assert set(providers) == {f'camf.a3_provider_identifier.country_{n}' for n in (10, 71, 111, 219)}
    assert all(table['source'].startswith(DCX) for table in providers.values())


def test_a_place_has_one_code_whichever_service_names_it():
    dcr_towns, dcx_areas = (CODE_TABLES[name]['codes'] for name in
                            ('qzss.dcr.local_government', 'qzss.dcx.ex1_target_area_code'))
    shared = dcr_towns.keys() & dcx_areas.keys()
    assert len(shared) > 1700
    assert [code for code in shared if dcr_towns[code] != dcx_areas[code]] == ['39405']  # 檮原町 and 梼原町
    prefectures = CODE_TABLES['qzss.dcr.prefecture']['codes']
    assert list(prefectures) == [f'{n:02}' for n in range(1, 48)]
    assert all(dcx_areas[code] == entry for code, entry in prefectures.items())


def test_the_codes_of_places_have_the_digits_of_their_standard():
    for name, digits in {'prefecture': {2}, 'local_government': {5, 7}, 'weather_forecast_region': {6},
                         'flood_forecast_region': {12}}.items():
        assert {len(code) for code in CODE_TABLES['qzss.dcr.' + name]['codes']} == digits, name
    assert {len(code) for code in CODE_TABLES['qzss.dcx.ex1_target_area_code']['codes']} == {2, 5}


def test_a_code_jma_sends_for_a_value_its_table_lacks_is_other():
    for table, code in [('tsunami_warning_code', '15'), ('information_serial_code', '15'),
                        ('local_government', '0199999'), ('flood_forecast_region', '829999999999'),
                        ('tsunamigenic_potential', '7'), ('coastal_region', '100')]:
        assert CODE_TABLES['qzss.dcr.' + table]['codes'][code]['state'] == 'other', (table, code)
    # a text that only uses the word
    assert 'state' not in CODE_TABLES['qzss.dcr.information_serial_code']['codes']['3']


def test_the_sentences_azarashi_translated_say_so():
    # the note travels with the sentence; docs/english-translation-policy.md lists the rest of azarashi's English
    import importlib
    import pkgutil
    from azarashi.definitions.qzss import dcr
    note = ' (Translated by azarashi)'
    noted = {(name.name, code) for name in pkgutil.iter_modules(dcr.__path__)
             for code, text in getattr(importlib.import_module(f'{dcr.__name__}.{name.name}'),
                                        name.name + '_en', {}).items() if note in text}
    assert noted == {('notification_on_disaster_prevention', c) for c in (101, 102, 110, 112, 113, 114, 115, 216)}
    value = TABLES['qzss.dcr.notification_on_disaster_prevention'].value(115)
    assert value['en'].endswith(note) and note not in value['ja']


# ---------------------------------------------------------------- numbers, times and places

@pytest.mark.parametrize('table,code,expected', [
    ('qzss.dcr.depth_of_hypocenter', 10, {'value': 10, 'unit': 'km'}),
    ('qzss.dcr.depth_of_hypocenter', 501, {'code': '501', 'min': 500, 'unit': 'km'}),
    ('qzss.dcr.depth_of_hypocenter', 511, {'code': '511', 'state': 'unknown'}),
    ('qzss.dcr.depth_of_hypocenter', 502, {'code': '502', 'state': 'unrecognized'}),
    ('qzss.dcr.eew_magnitude', 72, {'value': 7.2}),
    ('qzss.dcr.hypocenter_magnitude', 126, {'code': '126', 'min': 8}),
    ('qzss.dcr.tsunami_height', 3, {'code': '3', 'min': 1, 'max': 3, 'unit': 'm'}),
    ('qzss.dcr.tsunami_height', 15, {'code': '15', 'state': 'other'}),
    ('qzss.dcr.northwest_pacific_tsunami_height', 508, {'code': '508', 'min': 10, 'unit': 'm'}),
    ('qzss.dcr.northwest_pacific_tsunami_height', 509, {'code': '509'}),
    ('qzss.dcr.northwest_pacific_tsunami_height', 511, {'code': '511', 'state': 'unknown'}),
    ('qzss.dcr.seismic_intensity_lower_limit', 8, {'code': '8', 'grade': '6-'}),
    ('qzss.dcr.seismic_intensity_upper_limit', 11, {'code': '11', 'state': 'or_greater'}),
    ('qzss.dcr.seismic_intensity', 1, {'code': '1', 'grade': '<4'}),
    ('qzss.dcr.long_period_ground_motion_lower_limit', 5, {'code': '5', 'grade': '4'}),
])
def test_a_value_says_what_its_code_stands_for(table, code, expected):
    value = TABLES[table].value(code)
    names = {key for key in ('ja', 'en') if key in value}
    assert {k: v for k, v in value.items() if k not in names} == expected
    assert bool(names) is (expected.get('state') != 'unrecognized' and 'value' not in expected)


def test_a_grade_is_the_one_its_name_gives():
    words = {'5弱': '5-', '5強': '5+', '6弱': '6-', '6強': '6+', '5 weak': '5-', '5 strong': '5+', '6 weak': '6-',
             '6 strong': '6+'}
    checked = 0
    for table in TABLES.values():
        for code, said in table.more.items():
            if 'grade' not in said:
                continue
            name = next(iter(table.names(code).values())).removeprefix('震度').removeprefix('長周期地震動階級')
            number = name.removesuffix('未満')
            assert said['grade'] == ('<' if name != number else '') + words.get(number, number), (table.name, code)
            checked += 1
    assert checked == 10 + 10 + 7 + 5 + 5 + 8


def test_every_code_a_numeric_b4_field_can_carry_converts_to_a_valid_record():
    # decode each field at every value its width allows, defined or not, and validate the JSON
    numeric = {name.removeprefix('camf.') for name in PROFILES if name.startswith('camf.d')}
    checked = set()
    for hazards, fields in B4_FIELDS:
        for name, position, size, _table in fields:
            if name not in numeric or name in checked:
                continue
            checked.add(name)
            for code in range(1 << size):
                others = [(p, s, 0) for n, p, s, _ in fields if n != name]
                row = _decode(dcx([(position, size, code), *others], **ELLIPSE, a4=hazards[0], a17=3)).to_json_dict()
                assert row['event'][DETAILS[name.split('_')[0]]]['code'] == str(code)
                VALIDATOR.validate(row)
    assert checked == numeric


def test_every_detail_of_a_hazard_has_a_key_and_a_table():
    from azarashi.definitions.camf.d_fields import D_FIELDS
    assert set(DETAILS) == set(D_FIELDS) - {'d3', 'd4'}  # which give the place of the epicentre
    assert len(set(DETAILS.values())) == len(DETAILS)
    assert set(DETAIL_TABLES) == set(DETAILS)
    assert not set(DETAILS.values()) & {'type', 'code', 'state', 'category', 'time', 'duration', 'place'}


def test_the_place_of_an_epicentre_is_given_from_the_ellipse():
    fields = next(fields for hazards, fields in B4_FIELDS if any(f[0].startswith('d3_') for f in fields))
    hazard = next(hazards[0] for hazards, f in B4_FIELDS if f is fields)
    codes = {'d3': 4, 'd4': 4}
    report = _decode(dcx([(p, s, codes.get(n.split('_')[0], 0)) for n, p, s, _ in fields], **ELLIPSE, a4=hazard, a17=3))
    row = report.to_json_dict()
    assert row['event']['place'] == {'type': 'epicenter_offset', 'offset': {
        'azimuth_deg': 90.0, 'distance_km': round(2 * report.a14_ellipse_semi_major_axis, 3)}}
    VALIDATOR.validate(row)


def test_an_assumed_hypocenter_gives_no_number():
    report = decode(EEW)
    report.assumptive = True
    row = report.to_json_dict()
    assert row['event']['depth'] == row['event']['magnitude'] == {'state': 'assumed'}
    assert row['event']['place']['state'] == 'assumed' and row['event']['place']['ja']
    VALIDATOR.validate(row)


@pytest.mark.parametrize('hour,minute,expected', [
    (31, 63, {'state': 'arrived', 'ja': '津波到達中と推測', 'en': 'Tsunami arrival expected'}),
    (30, 62, {'state': 'no_data', 'ja': '該当情報なし', 'en': 'No data'}),
    (25, 0, {'state': 'unrecognized'}),
])
def test_a_tsunami_arrival_that_is_not_a_time_says_what_it_is(hour, minute, expected):
    row = decode(_with_arrival_time(TSUNAMI, 0, 0, hour, minute)).to_json_dict()
    assert row['areas'][0]['arrival'] == expected
    VALIDATOR.validate(row)


def test_a_northwest_pacific_arrival_that_is_not_a_time_is_arrived_or_unknown():
    row = decode(with_fields(NWP, [(57, 5, 31), (62, 6, 63)])).to_json_dict()
    assert row['areas'][0]['arrival'] == {'state': 'arrived_or_unknown', 'en': 'Arrived or Unknown'}
    VALIDATOR.validate(row)
    row = decode(with_fields(NWP, [(57, 5, 25), (62, 6, 0)])).to_json_dict()
    assert row['areas'][0]['arrival'] == {'state': 'unrecognized'}
    VALIDATOR.validate(row)


@pytest.mark.parametrize('du,precision', [(0, None), (1, None), (2, None), (3, None), (4, 'hour'), (5, 'day'),
                                          (6, 'month'), (7, 'year')])
def test_a_volcano_activity_time_is_as_precise_as_its_ambiguity(du, precision):
    row = decode(with_fields(VOLCANO, [(50, 3, du)])).to_json_dict()
    activity = row['event']['time']
    assert activity.get('precision') == precision
    assert activity.get('approximate', False) is (du != 0)
    assert activity.get('state') == ('unknown' if du >= 6 else None)
    assert ('at' in activity) is (du < 6)
    VALIDATOR.validate(row)


def test_the_time_of_a_typhoon_is_that_of_its_position():
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'Typhoon'))
    report.elapsed_time_from_reference_time_raw = 24
    event = report.to_json_dict()['event']
    at = report.reference_time + datetime.timedelta(hours=24)
    assert event['time'] == {'at': f'{at:%Y-%m-%dT%H:%M:%SZ}'} and event['lead'] == {'value': 24, 'unit': 'h'}


@pytest.mark.parametrize('a7,expected', [(0, None), (1, True), (10081, {'state': 'unrecognized'})])
def test_an_onset_that_is_not_given_is_left_out(a7, expected):
    event = _decode(dcx(a1=1, a2=10, a3=2, a4=44, a7=a7, a14=1)).to_json_dict()['event']
    if expected is True:
        assert list(event['time']) == ['at']
    else:
        assert event.get('time') == expected


# ---------------------------------------------------------------- hazards, ellipses and instructions

@pytest.mark.parametrize('a4', [0, 44, 127])
def test_the_hazard_of_an_alert(a4):
    row = _decode(dcx(**JAPAN, a3=1, a4=a4, a14=1)).to_json_dict()
    event = {key: row['event'].get(key) for key in ('type', 'code', 'state', 'category')}
    assert (event, row.get('title')) == {
        0: ({'type': None, 'code': '0', 'state': 'none', 'category': None}, None),
        44: ({'type': 'tsunami', 'code': '44', 'state': None, 'category': 'GEO'}, {'en': 'Tsunami'}),
        127: ({'type': None, 'code': '127', 'state': 'unrecognized', 'category': None}, None),
    }[a4]
    VALIDATOR.validate(row)


def test_every_hazard_has_a_word_and_dcr_shares_those_of_the_same_kind():
    table = TABLES['camf.a4_hazard_type']
    assert set(CAMF_HAZARD_TYPES) == set(table.codes) - {0}
    words = list(CAMF_HAZARD_TYPES.values())
    assert len(set(words)) == len(words) and all(re.fullmatch('[a-z]+(_[a-z]+)*', word) for word in words)
    assert set(DCR_EVENT_TYPES) == set(DCR_TYPES)
    assert set(DCR_EVENT_TYPES.values()) - set(words) == {'weather', 'marine'}  # which the CAMF does not have


def _ellipse_parts(row):
    return {key: [{k: v for k, v in e.items() if k != 'instructions'} for e in row.get(key, [])]
            for key in ('ellipses', 'evacuate_to', 'evacuate_from')}


def test_the_refined_ellipse_takes_the_place_of_the_main_one():
    report = next(r for r in REPORTS if type(r).__name__ == 'OutsideJapan' and r.camf.a17 == 0)
    [ellipse] = report.to_json_dict()['ellipses']
    assert ellipse['semi_major_axis_km'] == report.c3_refined_length_of_semi_major_axis
    assert ellipse['latitude'] == round(report.c1_refined_latitude_of_centre_of_main_ellipse, 6)
    assert ellipse['bearing_deg'] == (90 - report.a16_ellipse_azimuth) % 180


@pytest.mark.parametrize('c9,bearing,direction', [(0, 90.0, 'east'), (8, 0.0, 'north'), (16, 90.0, 'west'), (24, 0.0, 'south')])
def test_the_second_ellipse_is_where_the_main_one_puts_it(c9, bearing, direction):
    azimuth = next(code for code in range(64) if _decode(dcx(**{**ELLIPSE, 'a16': code})).a16_ellipse_azimuth == 0)
    fields = {**ELLIPSE, 'a12': 32768, 'a13': 65536, 'a14': 12, 'a15': 10, 'a16': azimuth}  # near 0, 0
    report = _decode(dcx([(131, 2, 3), (133, 3, 7), (136, 5, c9), (141, 5, 7)], **fields, a17=2))
    row = report.to_json_dict()
    main, second = row['ellipses']
    assert second['bearing_deg'] == bearing
    for axis in ('semi_major_axis_km', 'semi_minor_axis_km'):
        assert second[axis] == pytest.approx(2 * main[axis], abs=0.001)
    moved = {key: (second[key] - main[key]) * 111.195 for key in ('latitude', 'longitude')}
    key, sign = {'east': ('longitude', 1), 'north': ('latitude', 1), 'west': ('longitude', -1),
                 'south': ('latitude', -1)}[direction]
    assert moved.pop(key) == pytest.approx(sign * 3 * main['semi_major_axis_km'], rel=0.001)
    assert next(iter(moved.values())) == pytest.approx(0, abs=0.01)
    assert second['instructions'] == [{'code': 'IC-C-08', 'en': 'Avoid the danger area.'}] and 'evacuate_to' not in row
    VALIDATOR.validate(row)


def test_a_second_ellipse_without_an_instruction_is_where_to_go():
    row = _decode(dcx([(131, 2, 3), (133, 3, 7), (136, 5, 8), (141, 5, 0)], **ELLIPSE, a17=2)).to_json_dict()
    assert len(row['ellipses']) == 1 and len(row['evacuate_to']) == 1
    assert 'instructions' not in row['evacuate_to'][0]
    VALIDATOR.validate(row)


@pytest.mark.parametrize('version', range(1, 8))
def test_the_instruction_of_the_second_ellipse_is_unrecognized_in_another_version(version):
    for code in (0, 7):  # 0 is no instruction in #1 only
        row = _decode(dcx([(141, 5, code)], **ELLIPSE, a10=version, a17=2)).to_json_dict()
        assert row['ellipses'][1]['instructions'] == [{'code': str(code), 'state': 'unrecognized'}]
        VALIDATOR.validate(row)


@pytest.mark.parametrize('ex2,key', [(0, 'evacuate_from'), (1, 'evacuate_to')])
def test_the_additional_ellipse_is_to_be_left_or_to_go_to(ex2, key):
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'MTInfo' and not r.ignore_ex2_to_ex7))
    report.camf.ex2 = ex2
    row = report.to_json_dict()
    [ellipse] = row[key]
    assert ellipse['semi_major_axis_km'] == report.ex5_additional_ellipse_semi_major_axis
    assert 'instructions' not in ellipse
    assert {'evacuate_from', 'evacuate_to'} & set(row) == {key}
    VALIDATOR.validate(row)


def test_a_position_over_a_pole_or_the_180th_meridian_is_on_the_globe():
    assert json_position(91, 10) == {'latitude': 89, 'longitude': -170}
    assert json_position(-91, -10) == {'latitude': -89, 'longitude': 170}
    assert json_position(0, 225) == {'latitude': 0, 'longitude': -135}
    assert json_position(0, 180) == {'latitude': 0, 'longitude': 180}
    assert json_position(0, -180.5) == {'latitude': 0, 'longitude': 179.5}
    assert moved(0, 0, 90, 111.19508) == pytest.approx((0, 1), abs=1e-6)
    assert moved(0, 0, 0, 111.19508) == pytest.approx((1, 0), abs=1e-6)


def test_the_instructions_of_each_library():
    def given(**fields):
        row = _decode(dcx(a1=1, a14=1, **fields)).to_json_dict()
        VALIDATOR.validate(row)
        return [(i['code'], i.get('state')) for i in row['instructions']]
    assert given(a2=10, a3=2, a9=0, a11=3 << 5 | 1) == [('IC-A-04', None), ('IC-B-02', None)]
    assert given(a2=10, a3=2, a9=0, a11=3 << 5) == [('IC-A-04', None)]
    assert given(a2=10, a3=2, a9=0, a11=0) == []
    assert given(a2=10, a3=2, a9=0, a11=29) == [('IC-B-30', 'unrecognized')]  # not assigned yet
    assert given(a2=10, a3=2, a9=0, a10=1, a11=97) == [('97', 'unrecognized')]  # another version
    assert given(a2=10, a3=2, a9=1, a11=5) == [('5', 'unrecognized')]  # a country library azarashi does not have
    assert given(a2=111, a3=1, a9=1, a11=1) == [('1', None)]
    assert given(a2=111, a3=1, a9=1, a11=0) == []


def test_an_identifier_is_that_of_the_specification():
    from azarashi.definitions.camf import a11_international_library as a11
    from azarashi.definitions.camf import c10_instruction_library_for_second_ellipse as c10
    for table, codes in [('camf.a11_instruction_library.international.list_a', a11.a11_international_library_code),
                         ('camf.a11_instruction_library.international.list_b', a11.a11_international_library_b_code),
                         ('camf.c10_instruction_library_for_second_ellipse',
                          c10.c10_instruction_library_for_second_ellipse_code)]:
        assert set(CODE_TABLES[table]['codes']) <= set(codes.values()), table


# ---------------------------------------------------------------- the whole

def test_no_input_report_is_mutated():
    for name in TYPE_NAMES:
        report = next(r for r in REPORTS if type(r).__name__ == name)
        before = copy.deepcopy(report.get_params())
        report.to_json_dict()
        after = report.get_params()
        assert {**after, 'camf': None} == {**before, 'camf': None}
        if 'camf' in before:
            assert vars(after['camf']) == vars(before['camf'])


class _Watched:
    """A report that remembers which of its fields were read."""

    def __init__(self, report):
        self._report, self.read = report, set()

    def __getattr__(self, name):
        self.read.add(name)
        return getattr(self._report, name)


def test_every_dcr_source_field_has_a_mapping():
    from azarashi.json.dcr import dcr_parts
    of_the_reception = {'sentence', 'raw', 'timestamp', 'message', 'nmea', 'message_header', 'satellite_id',
                        'satellite_prn', 'satellite_svid', 'preamble', 'message_type'}
    for name in DCR_TYPES:
        report = next(r for r in REPORTS if type(r).__name__ == name)
        watched = _Watched(report)
        dcr_parts(name, watched)
        # names are given from the code, and a time from what was decoded
        used = {re.sub('(_raw|_no)$', '', field) for field in watched.read}
        declared = {re.sub('(_raw|_no|_en)$', '', field) for field in _declared(type(report))}
        assert declared - of_the_reception <= used | {
            'disaster_category', 'expected_tsunami_arrival_time_types',
            'information_type', 'report_classification',  # by way of action and is_test
        }, name


def test_a_key_is_spelled_in_american_english():
    british = re.compile(r'centre|[a-z]{3}is(e|es|ed|ing|ation)(\b|_)|yse|metre|litre|colour|behaviour|grey|catalogue')

    def keys(node):
        if isinstance(node, dict):
            for key, value in node.items():
                yield key
                yield from keys(value)
        elif isinstance(node, list):
            for value in node:
                yield from keys(value)
    words = {key for report in REPORTS for key in keys(report.to_json_dict())} | set(DETAILS.values())
    assert sorted(word for word in words if british.search(word)) == []


@pytest.mark.parametrize('name, coordinates', [('Hypocenter', 'coordinates_of_hypocenter_raw'),
                                               ('Typhoon', 'coordinates_of_typhoon_raw')])
def test_no_position_is_minus_zero(name, coordinates):
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == name))
    getattr(report, coordinates).update(lat_ns=1, lat_d=0, lat_m=0, lat_s=0, lon_ew=1, lon_d=0, lon_m=0, lon_s=0)
    assert '"position":{"latitude":0,"longitude":0}' in report.to_ndjson()
    assert str(json_position(-1e-9, -1e-9)) == "{'latitude': 0.0, 'longitude': 0.0}"


@pytest.mark.parametrize('name', ['EarthquakeEarlyWarning', 'EWSS'])
def test_every_satellite_number_of_a_packet_is_in_the_schema(name):
    message = {'EarthquakeEarlyWarning': {'message_type': 'DCR', 'message': decode(EEW).message.hex()[:63]},
               'EWSS': {'message_type': 'EWSS', 'message': '00D848E8835808C5BF27865C1CCF02A706F60000'}}[name]
    for prn in range(256):
        row = decode(json.dumps({**message, 'satellite_prn': prn}).encode(), 'net').to_json_dict()
        assert row['reception'].get('satellite_prn') == (prn or None)  # no satellite has 0
        VALIDATOR.validate(row)


@pytest.mark.parametrize('south,west', [(0, 0), (1, 0), (0, 1), (1, 1)])
def test_a_position_in_the_south_or_the_west_is_negative(south, west):
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'Hypocenter'))
    report.coordinates_of_hypocenter_raw.update(lat_ns=south, lat_d=26, lat_m=36, lat_s=0,
                                                lon_ew=west, lon_d=127, lon_m=30, lon_s=36)
    row = report.to_json_dict()
    assert row['event']['place']['position'] == {'latitude': -26.6 if south else 26.6,
                                                 'longitude': -127.51 if west else 127.51}
    VALIDATOR.validate(row)
    report.coordinates_of_hypocenter_raw['lat_m'] = 61
    row = report.to_json_dict()
    assert row['event']['place']['position'] == {'state': 'unrecognized'}
    VALIDATOR.validate(row)


@pytest.mark.parametrize('lower,upper,given', [(0, 0, False), (0, 3, True), (3, 0, True), (3, 4, True)])
def test_long_period_ground_motion_is_given_unless_both_limits_are_none(lower, upper, given):
    report = copy.deepcopy(next(r for r in REPORTS if type(r).__name__ == 'EarthquakeEarlyWarning'))
    report.long_period_ground_motion_lower_limit_raw = lower
    report.long_period_ground_motion_upper_limit_raw = upper
    row = report.to_json_dict()
    assert ('expected_long_period_motion' in row['event']) is given
    VALIDATOR.validate(row)


def test_a_range_goes_up_and_the_ranges_of_a_table_follow_one_another():
    for name, (scalars, ranges, _) in PROFILES.items():
        for lower, upper in ranges.values():
            assert (lower, upper) != (None, None), name
            assert lower is None or upper is None or lower < upper, name
        edges = [lower for code, (lower, _) in ranges.items() if lower is not None
                 and (name, code) != ('qzss.dcr.hypocenter_magnitude', 126)]  # unknown, and over 8
        assert edges == sorted(edges), name
        assert list(scalars.values()) == sorted(scalars.values()), name


@pytest.mark.parametrize('table,code,expected', [
    ('camf.a5_severity', 1, {'level': 'moderate'}), ('camf.a5_severity', 2, {'level': 'severe'}),
    ('camf.a5_severity', 3, {'level': 'extreme'}),
    ('camf.a8_hazard_duration', 1, {'max': 6, 'unit': 'h'}),
    ('camf.a8_hazard_duration', 2, {'min': 6, 'max': 12, 'unit': 'h'}),
    ('camf.a8_hazard_duration', 3, {'min': 12, 'max': 24, 'unit': 'h'}),
    ('qzss.dcr.tsunami_height', 1, {'max': 0.2, 'unit': 'm'}), ('qzss.dcr.tsunami_height', 6, {'min': 10, 'unit': 'm'}),
    ('qzss.dcr.northwest_pacific_tsunami_height', 1, {'min': 0.3, 'max': 1, 'unit': 'm'}),
    ('qzss.dcr.seismic_intensity_lower_limit', 14, {'state': 'none'}),
    ('qzss.dcr.seismic_intensity_lower_limit', 15, {'state': 'unknown'}),
    ('camf.a4_hazard_type', 36, {'type': 'earthquake', 'category': 'GEO'}),
    ('camf.a4_hazard_type', 46, {'type': 'volcano', 'category': 'GEO'}),
    ('camf.a4_hazard_type', 71, {'type': 'heat_wave', 'category': 'MET'}),
])
def test_what_a_program_decides_by_is_what_the_specification_says(table, code, expected):
    said = TABLES[table].value(code)
    assert {key: said.get(key) for key in ('state', 'level', 'min', 'max', 'unit', 'type', 'category')
            if key in said} == expected


def test_a_j_alert_gives_its_series_and_each_of_its_areas():
    codes = (1101, 13104, 27100, 43213)
    ex9 = sum(code << shift for code, shift in zip(codes, (48, 32, 16, 0), strict=True))
    row = _decode(dcx(a1=1, a2=111, a3=2, a4=95, a9=1, a11=128, ex1=0, ex8=1, ex9=ex9)).to_json_dict()
    assert row['series'] == '111.2.95'
    assert [area['code'] for area in row['areas']] == ['01101', '13104', '27100', '43213']
    VALIDATOR.validate(row)


def test_an_ellipse_is_moved_east_away_from_the_equator():
    # by the spherical law of cosines
    assert moved(60, 10, 90, 1000) == pytest.approx((58.801659, 27.563918), abs=1e-6)


@pytest.mark.parametrize('start, bearing, distance_km, expected', [
    # Every way from the North Pole is south, and every way from the South Pole is north. The distance sets
    # the latitude. The bearing, counted from the meridian of the start, sets the longitude.
    ((90, 0), 90, 1111.9508, (80, 90)),
    ((90, 10), 180, 1111.9508, (80, 10)),
    ((90, 179.997253), -11.25, 5546.181, (40.122065, 11.247253)),
    ((-90, 0), 90, 1111.9508, (-80, 90)),
    ((-90, 10), 0, 1111.9508, (-80, 10)),
    ((-90, -180), -123.75, 0.648, (-89.994172, -303.75)),
])
def test_an_ellipse_is_moved_from_a_pole_in_its_direction(start, bearing, distance_km, expected):
    latitude, longitude = moved(*start, bearing, distance_km)
    assert latitude == pytest.approx(expected[0], abs=1e-6)
    assert (longitude - expected[1] + 180) % 360 - 180 == pytest.approx(0, abs=1e-6)


def test_an_l_alert_for_a_whole_prefecture():
    record = decode(dcx([(146, 16, 13000)], **JAPAN, a3=1, a4=44)).to_json_dict()
    assert [(area['type'], area['code']) for area in record['areas']] == [('prefecture', '13')]


def test_a_typhoon_whose_reference_time_is_not_a_time():
    record = decode(jma(12, [(53, 16, 0)])).to_json_dict()
    assert record['event']['time'] == {'state': 'unrecognized'}

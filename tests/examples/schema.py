"""The JSON Schema of the records, built from the tables the conversion itself uses.

The shapes that are not in those tables are written out here.
"""
import json

from azarashi.json.hazard_types import DCR_EVENT_TYPES
from azarashi.json.model import SCHEMA_VERSION, TYPE_NAMES
from azarashi.json.quantities import PROFILES
from azarashi.json.tables import DETAIL_TABLES, DETAILS, TABLES, UNRECOGNIZED, every_table

TIME = '^\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d(?:\\.\\d{1,6})?Z$'
NUMBER = '(0|[1-9][0-9]*)'
NAME = {'type': 'string', 'minLength': 1}


defs = {}


def ref(name):
    return {'$ref': f'#/$defs/{name}'}


def obj(properties, optional=(), **extra):
    return {'type': 'object', 'properties': properties,
            'required': [key for key in properties if key not in optional], **extra}


def array(items, **extra):
    return {'type': 'array', 'items': items, **extra}


def coded(table, **more):
    """A reference to the values of a table, which are defined when the first field needs them."""
    name = table.removeprefix('qzss.').replace('.', '_')  # dcr_flood_warning_level, camf_a5_severity
    defs.setdefault(name, value_of(TABLES[table], **more))
    return ref(name)


def named(tables, description, states=(), before=None, after=None, **said):
    """A code with what it says, for the tables that one field takes its codes from.

    before and after are the keys that stand with any code, one that azarashi has no name for among them.
    """
    before, after = before or {}, after or {}
    given = bool(states)  # by another field, for a code that azarashi has no name for too
    states = [*states, *sorted({state for table in tables for state in table.states.values()}), UNRECOGNIZED]
    more = {}
    for table in tables:
        for keys in table.more.values():
            for key, word in keys.items():
                more.setdefault(key, set()).add(word)
    said = {**{key: {'enum': sorted(words)} for key, words in more.items() if key != 'definition'}, **said}
    names = {language: NAME for language in ('ja', 'en') if language == 'en' or any(table.ja for table in tables)}
    node = obj({**before, 'code': {'type': 'string', 'pattern': '^[0-9A-Z-]+$'}, 'state': {'enum': states},
                **said, **names, **after}, optional=['state', *said, *names], description=description)
    node['if'] = {'properties': {'state': {'const': UNRECOGNIZED}}, 'required': ['state']}
    node['then'] = {'not': {'anyOf': [{'required': [key]} for key in (*said, *names)]}}
    if not given:
        node['else'] = {'anyOf': [{'required': [language]} for language in names]}
    return node


def value_of(table, **more):
    """What a record gives for the codes of a table: an exact number, or a code with what it says."""
    text = f'A code of the table {table.name}.'
    if table.name not in PROFILES:
        return named([table], text, **more)
    scalars, ranges, unit = PROFILES[table.name]
    units = {} if unit is None else {'unit': {'const': unit}}
    bounds = {key: {'type': 'number'} for i, key in enumerate(('min', 'max'))
              if any(edges[i] is not None for edges in ranges.values())}
    node = named([table], text, **more, **bounds, **(units if ranges else {}))
    if ranges and unit is not None:
        node['dependentRequired'] = {key: ['unit'] for key in bounds}
    if not scalars:
        return node
    return {'oneOf': [obj({'value': {'type': 'number'}, **units}, description='An exact number.'), node]}


# what every record can have
defs['title'] = {'type': 'object', 'properties': {'ja': NAME, 'en': NAME}, 'required': [], 'minProperties': 1,
                 'description': 'What the message is about, in the languages its specification names it in.'}
COUNTRY = coded('camf.a2_country_region_name')
defs['format_version'] = obj({'code': {'type': 'string', 'pattern': '^' + NUMBER + '$'}, 'state': {'const': UNRECOGNIZED}},
                             description='The version of the format, where it is not one that azarashi knows. The '
                                         'message can then have been read wrongly.')
defs['reception'] = obj({
    'at': {'type': 'string', 'format': 'date-time', 'pattern': TIME, 'description': 'When the message was received.'},
    'satellite_prn': {'type': 'integer', 'minimum': 1, 'maximum': 255, 'description': 'The PRN number of the satellite.'},
    'nmea': {'type': 'string', 'description': 'The message as a sentence, from which azarashi decodes the same report.',
             'pattern': '^(\\$QZQSM,[0-9]+,[0-9A-F]{63}|\\$GARLM,[0-9A-F]{15},([0-9]{6}(\\.[0-9]+)?)?,5,'
                        '[0-9A-F]{24})\\*[0-9A-F]{2}$'},
}, optional=['satellite_prn'], description='What differs from one reception of the message to another.')

# times and places
AT = {'type': 'string', 'format': 'date-time', 'pattern': TIME}
defs['time'] = {
    **obj({'at': AT, 'state': {'const': UNRECOGNIZED}}, optional=['at', 'state']),
    'oneOf': [{'required': ['at']}, {'required': ['state']}],
    'description': 'A time in UTC, or unrecognized where the fields of the message are not a time.',
}
defs['activity_time'] = {
    **obj({'at': AT, 'state': {'enum': ['unknown', UNRECOGNIZED]}, 'approximate': {'const': True},
           'precision': {'enum': ['hour', 'day', 'month', 'year']}}, optional=['at', 'state', 'approximate', 'precision']),
    'oneOf': [{'required': ['at'], 'properties': {'precision': {'enum': ['hour', 'day']}}},
              {'required': ['state']}],
    'description': 'A time in UTC. precision says to what it is known, where that is not the minute. Where only the '
                   'month or the year is known, there is no time.',
}
LATITUDE, LONGITUDE = ({'type': 'number', 'minimum': -limit, 'maximum': limit} for limit in (90, 180))
defs['position'] = {
    **obj({'latitude': LATITUDE, 'longitude': LONGITUDE}, description='WGS84 degrees, north and east positive.'),
}
defs['dcr_position'] = {
    **obj({'latitude': LATITUDE, 'longitude': LONGITUDE, 'state': {'const': UNRECOGNIZED}},
          optional=['latitude', 'longitude', 'state']),
    'oneOf': [{'required': ['latitude', 'longitude']}, {'required': ['state']}],
    'description': 'WGS84 degrees, north and east positive, or unrecognized where the fields of the message are not a '
                   'position.',
}

def dcr(table, **more):
    return coded('qzss.dcr.' + table, **more)


def place(kind, table, states=(), **more):
    """A named place: its type, the code of its table, and what more the message says of it."""
    return value_of(TABLES[table], states=states, before={'type': {'const': kind}}, after=more)


def area(kind, table, **more):
    return place(kind, 'qzss.dcr.' + table, **more)


def arrival(states, languages):
    return {
        **obj({'at': AT, 'state': {'enum': [*states, UNRECOGNIZED]}, **{language: NAME for language in languages}},
              optional=['at', 'state', *languages]),
        'oneOf': [{'required': ['at']}, {'required': ['state']}],
        'description': 'When the tsunami is expected to arrive, in UTC, or what the message says in place of a time.',
    }


defs['tsunami_arrival'] = arrival(['arrived', 'no_data'], ['ja', 'en'])
defs['northwest_pacific_tsunami_arrival'] = arrival(['arrived_or_unknown'], ['en'])

EPICENTER = 'qzss.dcr.epicenter_and_hypocenter'
VOLCANO = place('volcano', 'qzss.dcr.volcano_name')
ASSUMED = obj({'state': {'const': 'assumed'}}, description='A hypocenter that is assumed has none.')
NOTIFICATIONS = array(dcr('notification_on_disaster_prevention'))


def limits(table):
    return obj({'lower': dcr(table + '_lower_limit'), 'upper': dcr(table + '_upper_limit')})


#: what each type of DCR has beside what they all have: the keys of event, and the rest
DCR_PARTS = {
    'EarthquakeEarlyWarning': ({
        'time': ref('time'),
        'place': place('epicenter', EPICENTER, states=['assumed']),
        'depth': {'oneOf': [dcr('depth_of_hypocenter'), ASSUMED]},
        'magnitude': {'oneOf': [dcr('eew_magnitude'), ASSUMED]},
        'expected_intensity': limits('seismic_intensity'),
        'expected_long_period_motion': limits('long_period_ground_motion'),
    }, {'areas': array(area('eew_forecast_region', 'eew_forecast_region')), 'instructions': NOTIFICATIONS}),
    'Hypocenter': ({
        'time': ref('time'),
        'place': place('epicenter', EPICENTER, position=ref('dcr_position')),
        'depth': dcr('depth_of_hypocenter'),
        'magnitude': dcr('hypocenter_magnitude'),
    }, {'instructions': NOTIFICATIONS}),
    'SeismicIntensity': ({'time': ref('time')}, {
        'areas': array(area('prefecture', 'prefecture', intensity=dcr('seismic_intensity')))}),
    'NankaiTroughEarthquake': ({}, {
        'warning': dcr('information_serial_code'),
        'page': {**obj({
            'number': {'type': 'integer', 'minimum': 0, 'maximum': 63},
            'total': {'type': 'integer', 'minimum': 0, 'maximum': 63},
            'data': {'type': 'string', 'pattern': '^(?:[0-9a-f]{2})*$',
                     'description': 'The bytes of the text in this page, in hex. A character can go on in the next page.'},
            'announcement': {'type': 'string', 'pattern': '^\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\dZ(\\.' + NUMBER + '){4}$',
                             'description': 'The same for every page of one text.'},
            'state': {'const': UNRECOGNIZED},
        }, optional=['announcement', 'state']), 'oneOf': [{'required': ['announcement']}, {'required': ['state']}],
            'description': 'The page of the text that this message carries, unrecognized where its number is not one of '
                           'the text.'},
        'text': obj({'ja': {'type': 'string'}}, description='The whole text, once every page of it has been received.'),
    }),
    'Tsunami': ({}, {
        'warning': dcr('tsunami_warning_code'),
        'areas': array(area('tsunami_forecast_region', 'tsunami_forecast_region', wave_height=dcr('tsunami_height'),
                            arrival=ref('tsunami_arrival'))),
        'instructions': NOTIFICATIONS,
    }),
    'NorthwestPacificTsunami': ({}, {
        'warning': dcr('tsunamigenic_potential'),
        'areas': array(area('coastal_region', 'coastal_region', wave_height=dcr('northwest_pacific_tsunami_height'),
                            arrival=ref('northwest_pacific_tsunami_arrival'))),
    }),
    'Volcano': ({'time': ref('activity_time'), 'place': VOLCANO}, {
        'warning': dcr('volcanic_warning_code'),
        'areas': array(area('municipality', 'local_government')),
    }),
    'AshFall': ({'time': ref('time'), 'place': VOLCANO, 'basis': dcr('ash_fall_warning_type')}, {
        'areas': array(area('municipality', 'local_government', warning=dcr('ash_fall_warning_code'),
                            after=dcr('expected_ash_fall_time')))}),
    'Weather': ({}, {'areas': array(area('weather_forecast_region', 'weather_forecast_region',
                                         # a warning that is lifted keeps its own code
                                         warning=dcr('weather_related_disaster_sub_category', states=['lifted'])))}),
    'Flood': ({}, {'areas': array(area('flood_forecast_region', 'flood_forecast_region',
                                       warning=dcr('flood_warning_level')))}),
    'Typhoon': ({
        'number': dcr('typhoon_number'),
        'time': {**ref('time'), 'description': 'The time the position and the strength are of.'},
        'basis': dcr('typhoon_reference_time_type'),
        'lead': {**dcr('typhoon_elapsed_time_from_reference_time'),
                 'description': 'How long after the reference time of the message time is.'},
        'place': obj({'type': {'const': 'typhoon_center'}, 'position': ref('dcr_position')}),
        'size': dcr('typhoon_scale_category'),
        'strength': dcr('typhoon_intensity_category'),
        'central_pressure': dcr('typhoon_central_pressure'),
        'max_wind': dcr('typhoon_maximum_wind_speed'),
        'max_gust': dcr('typhoon_maximum_gust_wind_speed'),
    }, {}),
    'Marine': ({}, {'areas': array(area('marine_forecast_region', 'marine_forecast_region',
                                        warning=dcr('marine_warning_code')))}),
}

#: the keys that only some messages of a type have
OPTIONAL = ('format_version', 'priority', 'expected_long_period_motion', 'text', 'evacuate_to', 'evacuate_from')


ACTION = 'What the message does. An all clear says that there is no warning, or no longer one.'
ISSUER = obj({'ja': NAME, 'en': NAME, 'country': COUNTRY}, description='Who issued the warning.')
for name, (event, rest) in DCR_PARTS.items():
    node = obj({
        'type': {'const': TYPE_NAMES[name]},
        'action': {'enum': ['issue', 'correction', 'cancellation', 'all_clear', UNRECOGNIZED], 'description': ACTION},
        'title': ref('title'),
        'issuer': ISSUER,
        'issued_at': {**AT, 'description': 'When the issuer issued the warning.'},
        'format_version': ref('format_version'),
        'priority': dcr('report_classification'),
        'event': obj({'type': {'const': DCR_EVENT_TYPES[name]}, **event}, optional=OPTIONAL),
        **rest,
    }, optional=OPTIONAL)
    # a test has no priority: the message gives one or the other
    node['if'] = {'properties': {'is_test': {'const': True}}}
    node['then'] = {'not': {'required': ['priority']}}
    node['else'] = {'required': ['priority']}
    defs[name] = node

# CAMF: DCX and EWSS
INSTRUCTION_TABLES = [table for table in every_table() if table.name.startswith('camf.a11_')]
defs['camf_instruction'] = named(INSTRUCTION_TABLES, 'A code of a table that begins with camf.a11_instruction_library.')
ELLIPSE = {
    'latitude': LATITUDE, 'longitude': LONGITUDE,
    'semi_major_axis_km': {'type': 'number', 'exclusiveMinimum': 0},
    'semi_minor_axis_km': {'type': 'number', 'exclusiveMinimum': 0},
    'bearing_deg': {'type': 'number', 'minimum': 0, 'exclusiveMaximum': 180,
                    'description': 'The direction of the major axis, in degrees clockwise from north.'},
}
defs['camf_ellipse'] = obj(ELLIPSE, description='An ellipse by its centre, in WGS84 degrees, and its axes.')
defs['camf_warned_ellipse'] = obj({
    **ELLIPSE,
    'instructions': array(coded('camf.c10_instruction_library_for_second_ellipse'), minItems=1,
                          description='What those who are in this ellipse and not in the first are to do, in place of '
                                      'the instructions of the record.'),
}, optional=['instructions'], description='An ellipse by its centre, in WGS84 degrees, and its axes.')
defs['camf_issuer'] = named([table for table in every_table() if table.name.startswith('camf.a3_')],
                            'Who issued the warning: a code of the table camf.a3_provider_identifier of the country.',
                            after={'country': COUNTRY})
HAZARD = TABLES['camf.a4_hazard_type']
defs['camf_event'] = obj({
    'type': {'type': 'string', 'pattern': '^[a-z]+(_[a-z]+)*$',
             'description': f'The kind of hazard: the type of the code in the table {HAZARD.name}. A later release may '
                            'add some.'},
    'code': {'type': 'string', 'pattern': '^' + NUMBER + '$', 'description': f'A code of the table {HAZARD.name}.'},
    'state': {'enum': ['none', UNRECOGNIZED]},
    'category': {'enum': sorted({said['category'] for said in HAZARD.more.values()})},
    'time': {**ref('time'), 'description': 'When the hazard begins, in UTC.'},
    'duration': coded('camf.a8_hazard_duration'),
    'place': {'oneOf': [
        obj({'type': {'const': 'hazard_center'}, 'position': ref('position')}),
        obj({'type': {'const': 'epicenter_offset'}, 'offset': obj({
            'azimuth_deg': {'type': 'number', 'minimum': 0, 'exclusiveMaximum': 360},
            'distance_km': {'type': 'number', 'exclusiveMinimum': 0},
        }, description='From the centre of the first ellipse. The specification does not say which direction an azimuth '
                       'of 0 is.')}),
    ]},
    **{key: coded(DETAIL_TABLES[field].name) for field, key in DETAILS.items()},
}, optional=['type', 'state', 'category', 'time', 'place', *DETAILS.values()],
    oneOf=[{'required': ['type', 'category']}, {'required': ['state']}])

CAMF = {
    'action': {'enum': ['issue', 'update', 'all_clear', 'test'], 'description': ACTION},
    'title': ref('title'),
    'issuer': ref('camf_issuer'),
    'severity': coded('camf.a5_severity'),
    'event': ref('camf_event'),
    'instructions': array(ref('camf_instruction'), description='What people are to do.'),
}
defs['camf_warning'] = {
    **obj(CAMF, optional=['title']),
    'if': {'properties': {'is_test': {'const': True}}},
    'then': {'properties': {'action': {'const': 'test'}}},
    'else': {'properties': {'action': {'not': {'const': 'test'}}}},
    'description': 'What the warnings of DCX and of EWSS, which are both in the CAMF, have alike.',
}
SHAPES = {'ellipses': array(ref('camf_warned_ellipse'), description='Whom the warning is for.'),
          'evacuate_to': array(ref('camf_ellipse'), minItems=1, description='Where to go.')}
LEAVE = {'evacuate_from': array(ref('camf_ellipse'), minItems=1, description='What to leave.')}
AREAS = {'areas': array(value_of(TABLES['qzss.dcx.ex1_target_area_code'],
                                 before={'type': {'enum': ['municipality', 'prefecture']}}),
                        description='Whom the warning is for, where the record has no ellipses.')}


def series(items):
    return {'series': {'type': 'string', 'pattern': '^' + NUMBER + '(\\.' + NUMBER + '){%d}' % (items - 1) + '$',
                       'description': 'The same for every message about one warning.'}}


VERSION = {'format_version': ref('format_version')}
CAMF_TYPES = {
    'OutsideJapan': SHAPES,
    'LAlert': {**series(4), **VERSION, **AREAS, **SHAPES},
    'JAlert': {**series(3), **VERSION, **AREAS},
    'MTInfo': {**series(4), **VERSION, **AREAS, **SHAPES, **LEAVE},
    'Unknown': SHAPES,
    'EmergencyWarning': {**series(5), **SHAPES},
}
defs['NullMsg'] = {**obj({'type': {'const': TYPE_NAMES['NullMsg']}, 'is_test': {'const': False}}),
                   'description': 'A message that has no warning.'}
for name, rest in CAMF_TYPES.items():
    defs[name] = {**obj({'type': {'const': TYPE_NAMES[name]}, **rest}, optional=OPTIONAL), 'allOf': [ref('camf_warning')]}

ENVELOPE = {
    'schema_version': {'const': SCHEMA_VERSION},
    'type': {'type': 'string', 'pattern': '^[a-z0-9_]+(\\.[a-z0-9_]+)+$',
             'description': 'A report type. This version defines those its allOf names; a later release may add types.'},
    'message_id': {'type': 'string', 'pattern': '^[a-z0-9_]+\\.[a-z0-9_]+:(?:[0-9a-f]{2})+$',
                   'description': 'The first two parts of type, a colon, and the message without what differs from one '
                                  'satellite or transmission to another, in lower-case hex. Two records with the same '
                                  'message_id carry the same message.'},
    'is_test': {'type': 'boolean', 'description': 'Whether the message is for training or a test.'},
    'reception': ref('reception'),
}
branches = [{'if': {'properties': {'type': {'const': type_name}}, 'required': ['type']}, 'then': ref(name)}
            for name, type_name in TYPE_NAMES.items()]
for system, reception in (('qzss', {'nmea': {'pattern': '^\\$QZQSM,'}}),
                          ('galileo', {'nmea': {'pattern': '^\\$GARLM,'}, 'satellite_prn': {'maximum': 36}})):
    branches.append({'if': {'properties': {'type': {'pattern': f'^{system}\\.'}}, 'required': ['type']},
                     'then': {'properties': {'reception': {'properties': reception}}}})

schema = {
    '$schema': 'https://json-schema.org/draft/2020-12/schema',
    '$id': f'urn:azarashi:report:{SCHEMA_VERSION}',
    'title': 'Azarashi report',
    'description': 'One decoded report. docs/json.md describes it. A key that is not there is one that the message does '
                   'not give; no value is null.',
    '$comment': 'Every $defs entry with the name of a report class is one type of report. What a schema cannot express, '
                'such as a min below its max or the names of a code, is checked by the conversion tests instead.',
    **obj(ENVELOPE),
    'allOf': branches,
    '$defs': defs,
}


def schema_text():
    """The schema as the package gives it."""
    return json.dumps(schema, ensure_ascii=False, indent=2) + '\n'

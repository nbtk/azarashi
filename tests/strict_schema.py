"""The published schema as the tests check azarashi's own output: no key and no report type it does not define."""
import copy

from azarashi.json.hazard_types import CAMF_HAZARD_TYPES
from azarashi.json.model import TYPE_NAMES


def strict(schema):
    schema = copy.deepcopy(schema)
    # these describe the record itself, each a part of its keys, so the record is closed as a whole
    parts = [schema, schema['$defs']['camf_warning'], *(schema['$defs'][name] for name in TYPE_NAMES)]

    def close(node):
        if isinstance(node, dict):
            if node.get('type') == 'object' and 'properties' in node and not any(node is part for part in parts):
                node['additionalProperties'] = False
            for value in node.values():
                close(value)
        elif isinstance(node, list):
            for value in node:
                close(value)

    close(schema)
    schema['unevaluatedProperties'] = False
    schema['properties']['type'] = {'enum': list(TYPE_NAMES.values())}
    schema['$defs']['camf_event']['properties']['type'] = {'enum': sorted(CAMF_HAZARD_TYPES.values())}
    return schema

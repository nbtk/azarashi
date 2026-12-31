"""The published schema as the tests check azarashi's own output: no key and no report type it does not define."""
import copy

from azarashi.json.model import TYPE_NAMES


def strict(schema):
    schema = copy.deepcopy(schema)

    def close(node):
        if isinstance(node, dict):
            if node.get('type') == 'object' and 'properties' in node:
                node['additionalProperties'] = False
            for value in node.values():
                close(value)
        elif isinstance(node, list):
            for value in node:
                close(value)

    close(schema)
    schema['$defs']['envelope']['properties']['type'] = {'enum': list(TYPE_NAMES.values())}
    return schema

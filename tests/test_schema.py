"""Guard the schema against features Bedrock structured outputs reject."""

from sheet2silicon.schema import REGISTER_MAP_SCHEMA

UNSUPPORTED = {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
               "minLength", "maxLength", "nullable", "$ref"}


def _objects(node, path="$"):
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield path, node
        for key, value in node.items():
            yield from _objects(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _objects(value, f"{path}[{i}]")


def _keys(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            if key != "properties":
                yield from _keys(value)
            else:
                for prop in value.values():
                    yield from _keys(prop)
    elif isinstance(node, list):
        for value in node:
            yield from _keys(value)


def test_every_object_is_closed_and_fully_required():
    for path, obj in _objects(REGISTER_MAP_SCHEMA):
        assert obj.get("additionalProperties") is False, path
        assert set(obj["required"]) == set(obj["properties"]), path


def test_no_unsupported_keywords():
    assert not UNSUPPORTED & set(_keys(REGISTER_MAP_SCHEMA))


def test_no_union_types():
    for key in _keys(REGISTER_MAP_SCHEMA):
        assert key != "anyOf"

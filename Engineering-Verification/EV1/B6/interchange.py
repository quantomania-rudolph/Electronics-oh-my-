"""Bounded, data-only interchange shared by the B6 API and CLI."""
import json
from pathlib import Path
import re

from checks import canonical_json

MAX_INPUT = 2 * 1024 * 1024
MAX_ARTIFACT = 32 * 1024 * 1024
MAX_NODES = 120_000
MAX_DEPTH = 40
SHA256 = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")


def bounded_read(path, limit=MAX_INPUT):
    with Path(path).open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError("FILE_LIMIT")
    return data


def pairs(items):
    result = {}
    for key, value in items:
        if type(key) is not str or key == "<<":
            raise ValueError("MAPPING_KEY")
        if key in result:
            raise ValueError(f"DUPLICATE_KEY: {key}")
        result[key] = value
    return result


def bad_number(_):
    raise ValueError("USE_EXACT_DECIMAL_STRINGS")


def detached(data):
    """Copy and bound JSON-shaped API input without coercing types or keys."""
    remaining = MAX_NODES
    remaining_text = MAX_INPUT

    def visit(value, depth):
        nonlocal remaining, remaining_text
        remaining -= 1
        if remaining < 0 or depth > MAX_DEPTH:
            raise ValueError("STRUCTURE_LIMIT")
        if type(value) is dict:
            return pairs((visit(key, depth + 1), visit(item, depth + 1)) for key, item in value.items())
        if type(value) is list:
            return [visit(item, depth + 1) for item in value]
        if type(value) is str:
            remaining_text -= len(value)
            if remaining_text < 0 or any(0xd800 <= ord(char) <= 0xdfff for char in value):
                raise ValueError("STRING_LIMIT_OR_ENCODING")
            return value
        if type(value) in (bool, type(None)):
            return value
        if type(value) is int and value.bit_length() <= 63:
            return value
        raise ValueError("JSON_DATA_REQUIRED: use exact decimal strings")

    copied = visit(data, 0)
    if len(canonical_json(copied)) > MAX_INPUT:
        raise ValueError("CANONICAL_INPUT_LIMIT")
    return copied


def loads(blob, *, format="json"):
    if type(blob) is not bytes or len(blob) > MAX_INPUT:
        raise ValueError("INPUT_BYTES_LIMIT")
    source = blob.decode("utf-8")
    try:
        if format == "json":
            value = json.loads(source, object_pairs_hook=pairs, parse_float=bad_number,
                               parse_constant=bad_number)
        elif format == "yaml":
            value = _yaml(source)
        else:
            raise ValueError("INPUT_FORMAT")
    except RecursionError as error:
        raise ValueError("STRUCTURE_LIMIT") from error
    return detached(value)


def _yaml(source):
    import yaml

    class Loader(yaml.SafeLoader):
        depth = 0
        nodes = 0

        def compose_node(self, parent, index):
            event = self.peek_event()
            if isinstance(event, yaml.AliasEvent) or event.anchor is not None or event.tag is not None:
                raise ValueError("YAML_ALIAS_ANCHOR_OR_TAG")
            self.depth += 1
            self.nodes += 1
            if self.depth > MAX_DEPTH or self.nodes > MAX_NODES:
                raise ValueError("STRUCTURE_LIMIT")
            node = super().compose_node(parent, index)
            self.depth -= 1
            return node

        def construct_mapping(self, node, deep=False):
            return pairs((self.construct_object(key, deep=deep),
                          self.construct_object(value, deep=deep)) for key, value in node.value)

    try:
        return yaml.load(source, Loader=Loader)
    except yaml.YAMLError as error:
        raise ValueError("MALFORMED_YAML") from error


def shape(record, required, optional=(), *, at):
    if type(record) is not dict or set(required) - record.keys() or record.keys() - set(required) - set(optional):
        raise ValueError(f"RECORD_SHAPE: {at}")


def version(value, at):
    if type(value) is not int or value != 1:
        raise ValueError(f"SCHEMA_VERSION: {at}; explicit migration required")


def sha(value, at):
    if type(value) is not str or not SHA256.fullmatch(value):
        raise ValueError(f"SHA256: {at}")


def identifier(value, at):
    if type(value) is not str or not ID.fullmatch(value):
        raise ValueError(f"ID: {at}")


def label(value, at):
    if type(value) is not str or not value.strip() or len(value) > 4096:
        raise ValueError(f"TEXT: {at}")

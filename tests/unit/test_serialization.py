"""Scenarios of the serialization requirements in specs/frozen-values/spec.md.

Each test dumps a value and its frozen form with every Pydantic dump method,
with serializer warnings turned into errors, and compares the Python results
and the parsed JSON.
"""

import json
import warnings
from collections.abc import Callable

import pytest
from pydantic import BaseModel, TypeAdapter

from permafrost import freeze

from ..models import Attr, SchemaData, SchemaNode, TupleFields


def _dumps(value: object, adapter: TypeAdapter[object], **options: object) -> list[object]:
    """Return the dumps of ``value`` by each Pydantic dump method, with JSON results parsed."""
    out: list[object] = []
    if isinstance(value, BaseModel):
        out.append(value.model_dump(**options))  # ty: ignore[invalid-argument-type]
        out.append(value.model_dump(mode="json", **options))  # ty: ignore[invalid-argument-type]
        out.append(json.loads(value.model_dump_json(**options)))  # ty: ignore[invalid-argument-type]
    out.append(adapter.dump_python(value, **options))  # ty: ignore[invalid-argument-type]
    out.append(json.loads(adapter.dump_json(value, **options)))  # ty: ignore[invalid-argument-type]
    return out


def assert_same_dumps(original: object, adapter: TypeAdapter[object] | None = None, /, **options: object) -> object:
    """Freeze ``original`` and check that every dump equals the dump of ``original``, with no warning.

    Return the frozen value.
    """
    adapter = adapter or TypeAdapter(type(original))
    frozen = freeze(original)
    expected = _dumps(original, adapter, **options)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _dumps(frozen, adapter, **options) == expected
    return frozen


def schema_node() -> SchemaNode:
    """Return a ``SchemaNode`` with a value in every collection field."""
    return SchemaNode(
        name="Device",
        attributes=[Attr(name="name"), Attr(name="role", label="Role")],
        counts={"a": 1, "b": 2},
        tags={1, 2},
        sequence=[1, 2],
        mapping={"x": 1},
        anything=[{"k": (1, 2)}],
        loose={"v": [1]},
        optional=[4],
        nested={"group": [Attr(name="n")]},
    )


def schema_data() -> SchemaData:
    """Return a ``SchemaData`` with a value in every collection field."""
    return SchemaData(
        name="Device",
        attributes=[Attr(name="name")],
        counts={"a": 1},
        tags={1, 2},
        sequence=[1, 2],
        mapping={"x": 1},
        anything=[{"k": 1}],
        loose={"v": [1]},
        optional=[4],
        nested={"group": [Attr(name="n")]},
    )


def test_dump_frozen_model_to_json_and_python():
    frozen = assert_same_dumps(schema_node())
    assert isinstance(frozen, SchemaNode)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        dumped = frozen.model_dump()
    assert type(dumped["attributes"]) is list and type(dumped["attributes"][0]) is dict
    assert type(dumped["counts"]) is dict and type(dumped["tags"]) is set
    assert type(dumped["nested"]["group"]) is list and type(dumped["nested"]["group"][0]) is dict


def test_dump_frozen_pydantic_dataclass():
    assert_same_dumps(schema_data())


@pytest.mark.parametrize("make", [schema_node, schema_data])
def test_fields_declared_with_abstract_types_object_any_and_unions(make: Callable[[], object]):
    # The models declare Sequence, Mapping, object, Any and list[int] | None fields.
    frozen = assert_same_dumps(make())
    assert isinstance(frozen, (SchemaNode, SchemaData))
    assert frozen.sequence == [1, 2] and frozen.loose == {"v": [1]}


def test_collections_and_models_nested_at_any_depth():
    original = SchemaNode(name="n", nested={"a": [Attr(name="x"), Attr(name="y")], "b": []})
    frozen = assert_same_dumps(original)
    assert isinstance(frozen, SchemaNode)
    assert frozen.model_dump()["nested"]["a"][1] == {"name": "y", "label": None}


def test_frozen_collection_passed_to_a_type_adapter():
    adapter = TypeAdapter(dict[str, list[Attr]])
    assert_same_dumps({"n": [Attr(name="a")]}, adapter)  # ty: ignore[invalid-argument-type]
    assert_same_dumps([{"a": {1, 2}}, ({"b": [Attr(name="c")]},)], TypeAdapter(object))


def test_frozen_tuple_in_an_object_field_serializes_as_a_tuple():
    assert_same_dumps((Attr(name="a"), (1, 2)), TypeAdapter(object))


def test_fields_declared_as_tuple_frozenset_or_abstract_set_give_the_same_result():
    original = TupleFields(numbers=(1, 2), attributes=(Attr(name="a"),), unique=frozenset({3}), abstract_set={4})
    frozen = freeze(original)
    with warnings.catch_warnings():
        # Pydantic warns for these fields: the read-only tuple and set are not tuple or frozenset subclasses.
        warnings.simplefilter("ignore")
        assert frozen.model_dump() == original.model_dump()
        assert json.loads(frozen.model_dump_json()) == json.loads(original.model_dump_json())
        assert frozen.model_dump()["attributes"] == ({"name": "a", "label": None},)


def test_dictionary_key_order_differs_from_the_original():
    # Keep the first dictionary in memory, so that the model's equal dictionary shares its node.
    first = freeze({"a": 1, "b": 2})
    original = SchemaNode(name="n", counts={"b": 2, "a": 1})
    frozen = assert_same_dumps(original)
    assert isinstance(frozen, SchemaNode)
    assert frozen.counts is first
    assert list(json.loads(frozen.model_dump_json())["counts"]) == ["a", "b"]


@pytest.mark.parametrize(
    "options",
    [
        {"by_alias": True},
        {"exclude_none": True},
        {"exclude_defaults": True},
        {"include": {"name", "attributes"}},
        {"exclude": {"attributes": {0: {"name"}}}},
        {"include": {"nested": {"group": {0}}}},
    ],
)
def test_serialization_options_apply_to_frozen_values(options: dict[str, object]):
    assert_same_dumps(schema_node(), **options)


def test_computed_field_reads_a_frozen_collection():
    frozen = assert_same_dumps(schema_node())
    assert isinstance(frozen, SchemaNode)
    assert frozen.model_dump()["attribute_count"] == 2

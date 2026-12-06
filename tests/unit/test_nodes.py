import copy
import pickle
import weakref
from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from permafrost import FrozenDict, FrozenList, FrozenSet, FrozenTuple, ReadOnlyError, freeze

from ..models import Device, Site


def test_dict_cannot_change():
    d = freeze({"a": 1})
    with pytest.raises(TypeError):
        d["b"] = 2
    with pytest.raises(TypeError):
        del d["a"]
    with pytest.raises(ReadOnlyError):
        d.update({"b": 2})
    with pytest.raises(ReadOnlyError):
        d.pop("a")
    with pytest.raises(ReadOnlyError):
        d._pf_hash = b""  # ty: ignore[invalid-assignment]
    with pytest.raises(ReadOnlyError):
        d |= {"b": 2}
    assert d == {"a": 1}


def test_list_cannot_change():
    lst = freeze([1, 2])
    for method, args in [
        ("append", (3,)),
        ("extend", ([3],)),
        ("insert", (0, 3)),
        ("pop", ()),
        ("remove", (1,)),
        ("sort", ()),
        ("clear", ()),
    ]:
        with pytest.raises(ReadOnlyError):
            getattr(lst, method)(*args)
    with pytest.raises(TypeError):
        lst[0] = 5
    with pytest.raises(TypeError):
        del lst[0]
    with pytest.raises(ReadOnlyError):
        lst.foo = 1  # ty: ignore[invalid-assignment]
    assert lst == [1, 2]


def test_set_cannot_change():
    s = freeze({1, 2})
    for method in ("add", "discard", "remove", "clear", "update"):
        with pytest.raises(ReadOnlyError):
            getattr(s, method)(3)
    assert s == {1, 2}


def test_model_field_cannot_change():
    d = freeze(Device(name="r1"))
    with pytest.raises(FrozenInstanceError):
        d.name = "r2"  # ty: ignore[invalid-assignment]
    m = freeze(Site(name="s"))
    with pytest.raises(ValidationError, match="frozen_instance"):
        m.name = "t"  # ty: ignore[invalid-assignment]
    with pytest.raises(ReadOnlyError):
        m.devices.append("x")
    assert d.name == "r1"


def test_read_operations_and_equality():
    d = freeze({"a": 1, "b": [1, 2], ("x", 1): "tuple key"})
    assert isinstance(d, FrozenDict)
    assert d["a"] == 1 and d.get("z") is None and "a" in d and len(d) == 3
    assert list(d) == ["a", "b", ("x", 1)]
    assert d[("x", 1)] == "tuple key"
    assert dict(d.items())["b"] == [1, 2]
    assert d == {"a": 1, "b": [1, 2], ("x", 1): "tuple key"}

    lst = freeze([1, 2, 3])
    assert isinstance(lst, FrozenList)
    assert lst == [1, 2, 3] and [1, 2, 3] == lst and lst != [1, 2]
    assert lst[0] == 1 and lst[-1] == 3 and lst[1:] == (2, 3)
    assert list(reversed(lst)) == [3, 2, 1] and lst.index(2) == 1 and lst.count(1) == 1 and 2 in lst

    t = freeze((1, 2))
    assert isinstance(t, FrozenTuple) and t == (1, 2) and hash(t) == hash((1, 2))
    assert lst != t

    s = freeze({1, 2})
    assert isinstance(s, FrozenSet) and s == {1, 2} and s == frozenset({1, 2})
    assert s & {2, 3} == {2} and s | {3} == {1, 2, 3} and s <= {1, 2, 3}


def test_nodes_support_weak_references():
    for value in ({"a": 1}, [1], (1,), {1}, Device(name="r1"), Site(name="s")):
        node = freeze(value)
        assert weakref.ref(node)() is node


def test_collections_have_no_instance_dict():
    # The type parameters must not add a __dict__ to the slotted classes.
    for node, cls in (
        (freeze({"slots": 1}), FrozenDict),
        (freeze(["slots"]), FrozenList),
        (freeze(("slots",)), FrozenTuple),
        (freeze({"slots"}), FrozenSet),
    ):
        assert type(node) is cls
        assert not hasattr(node, "__dict__")
        assert weakref.ref(node)() is node


def test_nodes_are_hashable():
    assert len({freeze({"a": 1}), freeze({"a": 1}), freeze([1]), freeze({1})}) == 3


# Every public method and in-place operator of the built-in types that changes the content.
CHANGING_METHODS = {
    FrozenList: (
        "append",
        "extend",
        "insert",
        "remove",
        "pop",
        "clear",
        "sort",
        "reverse",
        "__setitem__",
        "__delitem__",
        "__iadd__",
        "__imul__",
        "__init__",
    ),
    FrozenDict: (
        "__setitem__",
        "__delitem__",
        "clear",
        "pop",
        "popitem",
        "setdefault",
        "update",
        "__ior__",
        "__init__",
    ),
    FrozenSet: (
        "add",
        "discard",
        "remove",
        "pop",
        "clear",
        "update",
        "intersection_update",
        "difference_update",
        "symmetric_difference_update",
        "__ior__",
        "__iand__",
        "__isub__",
        "__ixor__",
        "__init__",
    ),
}

BUILTIN_BASE = {FrozenList: list, FrozenDict: dict, FrozenSet: set}

# Methods of the built-in types that only read the content, or return a new object.
READING_METHODS = {
    list: {"copy", "count", "index", "__add__", "__mul__", "__rmul__"},
    dict: {"copy", "fromkeys", "get", "items", "keys", "values", "__or__", "__ror__"},
    set: {
        "copy",
        "difference",
        "intersection",
        "isdisjoint",
        "issubset",
        "issuperset",
        "symmetric_difference",
        "union",
        "__and__",
        "__or__",
        "__rand__",
        "__ror__",
        "__rsub__",
        "__rxor__",
        "__sub__",
        "__xor__",
    },
}


def test_every_changing_method_is_overridden():
    # A method that a later Python version adds to list, dict or set must be classified here.
    for cls, base in BUILTIN_BASE.items():
        public = {name for name in vars(base) if not name.startswith("_") or name.startswith("__i")}
        public |= {"__setitem__", "__delitem__", "__init__"} & set(vars(base))
        unknown = public - set(CHANGING_METHODS[cls]) - READING_METHODS[base] - {"__init_subclass__", "__iter__"}
        assert not unknown, f"{base.__name__} methods not classified: {sorted(unknown)}"
        for name in CHANGING_METHODS[cls]:
            assert name in vars(cls), f"{cls.__name__} does not override {name}"


@pytest.mark.parametrize(
    ("value", "calls"),
    [
        (
            [2, 1],
            [
                ("append", (3,)),
                ("extend", ([3],)),
                ("insert", (0, 3)),
                ("remove", (1,)),
                ("pop", ()),
                ("clear", ()),
                ("sort", ()),
                ("reverse", ()),
                ("__setitem__", (0, 5)),
                ("__delitem__", (0,)),
                ("__iadd__", ([3],)),
                ("__imul__", (2,)),
                ("__init__", ([3],)),
            ],
        ),
        (
            {"a": 1},
            [
                ("__setitem__", ("b", 2)),
                ("__delitem__", ("a",)),
                ("clear", ()),
                ("pop", ("a",)),
                ("popitem", ()),
                ("setdefault", ("b", 2)),
                ("update", ({"b": 2},)),
                ("__ior__", ({"b": 2},)),
                ("__or__", ({"b": 2},)),
                ("__init__", ({"b": 2},)),
            ],
        ),
        (
            {1, 2},
            [
                ("add", (3,)),
                ("discard", (1,)),
                ("remove", (1,)),
                ("pop", ()),
                ("clear", ()),
                ("update", ({3},)),
                ("intersection_update", ({1},)),
                ("difference_update", ({1},)),
                ("symmetric_difference_update", ({1},)),
                ("__ior__", ({3},)),
                ("__iand__", ({1},)),
                ("__isub__", ({1},)),
                ("__ixor__", ({1},)),
                ("__init__", ({3},)),
            ],
        ),
    ],
)
def test_changing_methods_raise(value, calls):
    node = freeze(value)
    for name, args in calls:
        with pytest.raises(ReadOnlyError):
            getattr(node, name)(*args)
    assert node == value


def test_in_place_operators_raise():
    lst, d, s = freeze([1]), freeze({"a": 1}), freeze({1})
    with pytest.raises(ReadOnlyError):
        lst += [2]
    with pytest.raises(ReadOnlyError):
        d |= {"b": 2}
    with pytest.raises(ReadOnlyError):
        s |= {2}
    assert lst == [1] and d == {"a": 1} and s == {1}


def test_collections_are_instances_of_builtin_types():
    value = freeze({"a": [1], "c": {3}, "t": (2,)})
    assert isinstance(value, dict) and isinstance(value["a"], list) and isinstance(value["c"], set)
    assert not isinstance(value["t"], tuple)


def test_collections_work_as_dictionary_keys():
    lst, d, t, s = freeze([1]), freeze({"a": 1}), freeze((1, 2)), freeze({1, 2})
    table = {lst: "list", d: "dict", t: "tuple", s: "set"}
    assert table[freeze([1])] == "list" and table[freeze({"a": 1})] == "dict"
    assert table[freeze((1, 2))] == "tuple" and table[freeze({1, 2})] == "set"
    builtin_keys: dict[object, str] = {(1, 2): "tuple", frozenset({1, 2}): "frozenset"}
    assert builtin_keys[t] == "tuple" and builtin_keys[s] == "frozenset"
    assert hash(s) == hash(frozenset({1, 2}))


def test_operators_that_build_a_new_object_return_builtin_types():
    lst, s = freeze([1]), freeze({1})
    assert type(lst + [2]) is list and type(lst.copy()) is list
    assert type(s | {2}) is set and s | {2} == {1, 2}
    assert lst[0:1] == (1,)


def test_collections_cannot_be_copied_or_pickled():
    for value in ({"a": 1}, [1], {1}, (1,)):
        node = freeze(value)
        assert copy.copy(node) is node and copy.deepcopy(node) is node
        with pytest.raises(TypeError):
            pickle.dumps(node)


def test_repr():
    assert repr(freeze([1])) == "FrozenList([1])"
    assert repr(freeze({"a": 1})) == "FrozenDict({'a': 1})"
    assert repr(freeze({1})) == "FrozenSet({1})"

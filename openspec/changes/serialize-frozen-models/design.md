# Design

## Context

See `proposal.md` for the reason for this change, and `specs/frozen-values/spec.md` and `specs/external-cache/spec.md` for the required behavior.

How the code works today, at commit `0f0d304`:

- `FrozenDict`, `FrozenList`, `FrozenTuple` and `FrozenSet` (`nodes.py`) implement `Mapping`, `Sequence` and `Set`, and keep their items in a `_data` slot: a `dict`, a `tuple` or a `frozenset`. `types.py` (`children()`, `encode_node()`, size accounting) and `ops.py` (`set_in()`, `delete_in()`, `merge()`) read `_data` directly.
- The registry (`registry.py`) is a `weakref.WeakValueDictionary`, so every node must support weak references.
- `freeze()` returns any value whose exact type is a node type before it checks `isinstance(value, list)` and the other built-in types, so a node that subclasses a built-in type is not frozen again.
- `_build_model()` sets `__pydantic_fields_set__` to all fields on every Pydantic model it creates. `make_model()` reuses the original instance, with its own `model_fields_set`, only when every frozen field value is the same object as the original one. `encode_model()` writes `[tag, path, field values]`, so `model_fields_set` is not part of the hash.
- `ops.py` creates new models through `make_model()` in `_set()` (one changed field) and `_merge()` (fields from a mapping or from a model of the same class).

What the prototypes showed, with Pydantic 2.12.4 and Python 3.12.13:

- Pydantic's serializers for `list`, `dict`, `set` and `tuple` schemas check the value with `isinstance` against the built-in type. A value that fails the check is serialized by inference after a `PydanticSerializationUnexpectedValue` warning. For an unknown type, inference raises an error in JSON mode and returns the object unchanged in Python mode.
- A class attribute `__pydantic_serializer__` (a `SchemaSerializer`) on the read-only classes makes inference produce the correct output, including nested models and options such as `exclude_none`. The warning for a field declared `list[...]` or `dict[...]` remains, because the type check runs first.
- Subclasses of `list`, `dict` and `set` with `__slots__ = ("_pf_hash", ...)` serialize with no warning, for fields declared with built-in types, abstract types, `object` and unions, and through `TypeAdapter`. A subclass of `set` declared as `frozenset[...]` still warns.
- A subclass of `tuple` cannot declare non-empty `__slots__`, and its instances do not support weak references, so it cannot be held in the registry.
- A `WrapSerializer` added to each collection field removes every warning, but ran 1.7 times slower than the original model in a two-field test, and needs every model to opt in.

## Goals / Non-Goals

**Goals:**

- No warning for the field types that Infrahub's schema models use: `list[...]`, `set[str]`, `dict[...]`, nested models and unions with `None`.
- No copy of a collection when Pydantic serializes it, so that SC-002 (at most 1.5 times the time for the original model) holds.
- Keep the read-only guarantee for every method and operator of the read-only classes.

**Non-Goals:**

- No warning for fields declared `tuple[...]`, `frozenset[...]` or `AbstractSet[...]`. Their output is correct, and the README documents the warning.
- Protection against code that calls a built-in method directly on a read-only collection, such as `list.append(frozen, 1)` or `dict.__setitem__(frozen, k, v)`.
- Keeping private attributes (`PrivateAttr`) through `freeze()`. Pydantic does not serialize them.
- Reading external cache entries written by earlier versions.

## Decisions

### 1. `FrozenList`, `FrozenDict` and `FrozenSet` subclass the built-in types

This is the decision that most needs your confirmation. The question went unanswered twice, so I chose it myself.

`FrozenList(list)`, `FrozenDict(dict)` and `FrozenSet(set)` keep their items in the built-in storage and drop `_data`. Each class declares `__slots__ = ("_pf_hash", "__weakref__")`, except `FrozenSet`, which already gets `__weakref__` from `set` and declares only `"_pf_hash"`. Each stays `@final` and keeps its type parameters.

Each class overrides every method and operator of its base type that changes the content, and the override raises `ReadOnlyError`:

- **`list`:** `append`, `extend`, `insert`, `remove`, `pop`, `clear`, `sort`, `reverse`, `__setitem__`, `__delitem__`, `__iadd__` and `__imul__`.
- **`dict`:** `__setitem__`, `__delitem__`, `clear`, `pop`, `popitem`, `setdefault`, `update` and `__ior__`. `__or__` keeps its current error message, which points to `merge()`.
- **`set`:** `add`, `discard`, `remove`, `pop`, `clear`, `update`, `intersection_update`, `difference_update`, `symmetric_difference_update`, `__ior__`, `__iand__`, `__isub__` and `__ixor__`.
- **All three:** `__init__`, so that calling it again on a node cannot refill it.

Permafrost creates a node with `list.__new__(cls)` followed by `list.__init__(obj, items)`, called on the base type, and sets `_pf_hash` through the slot descriptor, as `_new()` does today.

Each class also keeps or adds these methods:

- **`__eq__`:** keeps the fast path that compares two nodes of the same class by content hash, and otherwise uses the base type's comparison.
- **`__hash__`:** keeps the current hash. The base types set `__hash__ = None`, so the subclass must define it.
- **`__copy__`, `__deepcopy__` and `__reduce__`:** keep their current behavior. `__reduce_ex__` must also refuse pickling.
- **`__repr__`:** keeps the current text.
- **`FrozenList.__getitem__`:** keeps returning a tuple for a slice, as the static types in the `static-typing` spec say.

Alternatives considered:

- **A class-level `__pydantic_serializer__` on the current classes.** The output is correct, but Pydantic warns on every dump of a field declared `list` or `dict`, which fails FR-001.
- **An opt-in Permafrost base class that rewrites the model's serialization schema.** It covers every field type and keeps the read-only guarantee and the current classes. But Infrahub's models would need a new base class, it ran 1.7 times slower in a test (SC-002 asks for 1.5), and a bare `TypeAdapter` on a frozen collection would still warn.

### 2. `FrozenTuple` keeps its class and gains a Pydantic serializer

`FrozenTuple` cannot become a tuple subclass (see Context). It keeps its current class.

The class gets a `__pydantic_serializer__` attribute: a `SchemaSerializer` with a plain function serializer that returns `self._data`, the built-in tuple it already holds, so nothing is copied. The serializer's return schema is a variadic `tuple_schema` of `any_schema`, so Pydantic serializes the items, including nested models, with the options of the call.

A `FrozenTuple` in a field declared `object`, `Any` or a union, or passed to `TypeAdapter(object)`, therefore serializes with no warning. In a field declared `tuple[...]` it serializes correctly, with a warning.

`FrozenSet` in a field declared `frozenset[...]` or `AbstractSet[...]` gives a correct result with a warning, because Pydantic serializes both with its `frozenset` serializer, which does not accept a `set` subclass. Found during implementation: the prototype had not tested `AbstractSet`. Making `FrozenSet` a `frozenset` subclass instead would move the warning to fields declared `set[...]`, which Infrahub uses.

### 3. `model_fields_set` is stored as a bit mask of field positions

For a Pydantic model, `encode_model()` writes a fourth element: an integer whose bit `i` is set when field `i` (in `info.fields` order) is in `model_fields_set`. Dataclass encodings keep three elements, so their hashes do not change.

The mask goes into the content hash, so equal values with different explicitly set fields get different hashes (FR-006). A mask is smaller than a list of names, and the order of field names cannot change it. Fields not declared on the class cannot be in `model_fields_set`, because Permafrost already refuses models with extra fields.

`_freeze_model()` computes the mask from the original's `model_fields_set`. `make_model()` takes the mask as a new argument. It reuses the original instance only when the mask also matches, which is always the case for an instance frozen from itself.

`_build_model()` sets `__pydantic_fields_set__` from the mask. Instances with the same class and mask share one `set` object, held in a dictionary keyed by `(class, mask)`. This meets SC-003, and it uses less memory than today, where each built model has its own set of every field.

Sharing a mutable `set` is safe for frozen models. Pydantic changes `__pydantic_fields_set__` in place only on attribute assignment, which frozen models refuse. `model_copy()` copies the set before it adds the updated fields. A test checks that `model_copy(update=...)` on one frozen model leaves the set of every other model unchanged.

Decoding (`build()`) reads the mask from the fourth element. An entry with three elements under the Pydantic model tag is malformed and raises `ValueError`, which `store._fetch()` already treats as a cache miss.

### 4. Updates add the changed fields to `model_fields_set`

- **`set_in()`:** sets one field, so the new mask is the old mask plus that field.
- **`merge()` with a mapping:** adds each key of the mapping.
- **`merge()` with a model of the same class:** adds the fields in that model's `model_fields_set`. This matches what Pydantic's `model_copy(update=...)` does with the keys it receives.

### 5. Code that reads `_data`

The three subclasses no longer have `_data`. Their reads switch to the built-in storage:

- **`children()` and `encode_node()`:** iterate over the node itself, or call `dict.items(node)` for a dictionary.
- **Size accounting:** uses `sys.getsizeof(node)`, which now includes the item storage.
- **`ops.py`:** `dict(node)`, `list(node)` and `tuple(node)`.

`FrozenTuple` keeps `_data`. The node creation helpers (`make_dict()`, `make_list()`, `make_set()` and `build()`) pass built-in containers to `_new()` as today.

### 6. Tests and benchmark

- **Unit tests in `tests/unit/test_serialization.py`, parameterized over a `BaseModel` and a Pydantic dataclass that inherits from `FrozenModel`:** each test compares `model_dump()`, `model_dump(mode="json")`, `model_dump_json()` and `TypeAdapter` dumps of the frozen value with those of the original value. The tests use `warnings.catch_warnings()` with warnings turned into errors. Tuple and frozenset fields have their own test that allows the warning.
- **Unit tests in `tests/unit/test_nodes.py`:** every overridden method raises `ReadOnlyError`, the `isinstance` results, use as dictionary keys, hashing, copying and pickling.
- **Unit tests for `model_fields_set`:** freezing, hashing, `set_in()`, `merge()` and `model_copy(update=...)`.
- **A Redis integration test in `tests/integration/test_redis.py`:** a writer stores a frozen model through the public `Store` API with the `redis_backend` fixture. A reader in a separate `Process` context with the `redis_peer` fixture reads it, checks `model_fields_set` and `model_dump(exclude_unset=True)`, and compares `model_dump_json()` with the original. The test model has nested list, dictionary and set fields, so the reader rebuilds the collection subclasses from Redis.
- **A benchmark in `benchmarks/serialization.py`:** it measures `model_dump()` and `model_dump_json()` on a model shaped like an Infrahub schema node (about 50 attribute models and 20 relationship models, each with list and dictionary fields), frozen and not frozen, and reports the ratio for SC-002.

## Risks / Trade-offs

- [Code calls a built-in method directly on a read-only collection and changes a shared node] → The README states the limit. Every method and operator of the classes raises, which covers normal use. A test lists every changing method of each base type, so a method that Python adds in a later version fails the test until it is overridden.
- [`isinstance(value, list)` is now true, and code that branched on it treats read-only collections as mutable lists] → The README and the release notes call this out. Inside Permafrost, `freeze()` already checks node types first.
- [Type checkers see `FrozenList[T]` as a `list[T]` and do not report a call to `append()`] → The overrides are annotated `-> NoReturn`, so code after the call is reported as unreachable. The `static-typing` scenarios that rely on `Sequence` and `Mapping` still hold.
- [Fields declared `tuple`, `frozenset` or `AbstractSet` still warn] → The README recommends `Sequence[...]` instead of `tuple[...]`, and `set[...]` for set fields. Infrahub's schema models declare no such field.
- [SC-002 is not met] → The benchmark reports the ratio. The subclasses serialize without a copy or a Python call, so their cost should be close to that of the built-in types. The open question below covers the threshold.
- [Fewer shared nodes, because models with equal values but different explicitly set fields are now separate] → This was accepted when the scope was decided.

## Migration Plan

There is no deployment of Permafrost, so no migration is needed. Hashes and the external cache encoding of Pydantic model nodes change. An external cache filled by an earlier version should be emptied. Entries in the old encoding are treated as cache misses.

## Open Questions

None. The 1.5-times limit of SC-002 was measured on 2026-12-05 with `benchmarks/serialization.py` (Python 3.12.13, Pydantic 2.12.4): `model_dump()` of the frozen schema node took 1.00 to 1.01 times as long as for the original model, and `model_dump_json()` 0.99 to 1.00 times.

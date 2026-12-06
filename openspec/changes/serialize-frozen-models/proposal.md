# Proposal

## Why

Infrahub plans to store its in-memory schema registry in Permafrost and serializes its schema models with Pydantic, for API responses and for workflow payloads such as [`SchemaUpdateMigrationData.serialize_model()`](https://github.com/opsmill/infrahub/blob/bc12036b61f8060ec9e873af48d05ce88e3f0239/backend/infrahub/core/migrations/schema/models.py#L23-L31) ([issue #17](https://github.com/opsmill/permafrost/issues/17)). After `freeze()`, a model's collection fields hold Permafrost read-only collections. Pydantic cannot serialize these collections to JSON, dumps them to Python with a warning, and leaves the models inside them unconverted. `freeze()` also loses the set of fields that were set explicitly (`model_fields_set`), so `model_dump(exclude_unset=True)` gives a different result. Infrahub calls it in `attribute_schema.py`, `relationship_schema.py` and `basenode_schema.py`.

## What Changes

- Serializing a frozen model, a frozen Pydantic dataclass or a frozen value with `model_dump()`, `model_dump(mode="json")`, `model_dump_json()`, `TypeAdapter.dump_python()` or `TypeAdapter.dump_json()` gives the same output as for the value before `freeze()`, with no warnings. "Same output" means equal Python values and equal parsed JSON. Dictionary key order and set item order can differ, because equal dictionaries share one node.
- This holds for fields declared as `list`, `dict` or `set`, as `Sequence` or `Mapping`, as `object`, `Any` or a union, for collections and models nested at any depth, and for the dump options `by_alias`, `exclude_none`, `exclude_defaults`, `exclude_unset`, `include` and `exclude`, and `@computed_field` values.
- **BREAKING**: `FrozenList`, `FrozenDict` and `FrozenSet` become subclasses of `list`, `dict` and `set`. `isinstance(value, list)` and the matching checks become true for them. Pydantic's serializers accept these subclasses without a warning, which they do not do for classes that only implement `Sequence`, `Mapping` and `Set`.
- `FrozenTuple` keeps its current class, because Python does not allow weak references to a subclass of `tuple` and the registry holds nodes by weak reference. Fields declared `tuple`, `frozenset` or `AbstractSet` serialize with the same output, but Pydantic still emits a warning for them, because it serializes `AbstractSet` fields as `frozenset`. Infrahub's schema models declare no such field. The README advice to declare model fields as `tuple` changes to recommend `Sequence`.
- Every method and operator that would change a read-only collection still raises `ReadOnlyError`. Calling a built-in method directly on the collection, such as `list.append(frozen, 1)`, bypasses this check. The documentation states this limit.
- Freezing a Pydantic model keeps its `model_fields_set`. This set is part of the model's content: two models with equal values but different sets of explicitly set fields have different hashes and are separate nodes. The external cache stores this set, so a model read back from the external cache keeps it.
- **BREAKING**: the hash and the external cache encoding of Pydantic model nodes change. Nobody runs Permafrost in production, so the change does not read entries written by earlier versions.
- Changing a field of a frozen Pydantic model through `set_in()` or `merge()` adds that field to the new model's `model_fields_set`, as Pydantic's `model_copy(update=...)` does.
- The README documents serialization, the key order rule, and that `@field_serializer` and `@model_serializer` functions receive read-only collections.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `frozen-values`: the "Read-only collections behave like built-in collections for reading" requirement adds that they are instances of the matching built-in types. The "Returned values are read-only" requirement states the limit for direct calls to built-in methods. New requirements cover serialization with Pydantic and keeping `model_fields_set`, including its effect on the content hash.
- `external-cache`: a new requirement states that a Pydantic model read back from the external cache keeps its `model_fields_set`.

## Impact

- `src/permafrost/nodes.py`: `FrozenList`, `FrozenDict` and `FrozenSet` change their base classes and store their items in the built-in storage instead of `_data`. `FrozenTuple` gains a Pydantic serializer.
- `src/permafrost/types.py` and `src/permafrost/ops.py`: every use of `node._data`, `_build_model()`, `make_model()`, `_freeze_model()` and the model update in `ops.py`.
- `src/permafrost/codec.py`: `encode_model()` writes the explicitly set fields of a Pydantic model.
- `SPEC.md`, `README.md` ("Models", "Type checking", a new section on serialization).
- Tests in `tests/unit/`, a Redis integration test in `tests/integration/test_redis.py`, and a serialization benchmark in `benchmarks/`.
- No new dependency: Pydantic is already a required dependency.
- The in-flight change `store-enum-members` also modifies `frozen-values`. The two changes touch different requirements.
- Not checked: that Infrahub's schema models serialize correctly once this change is in place. The checks in this change use test models shaped like Infrahub's.

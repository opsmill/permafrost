# Tasks

## 1. Make the read-only list, dictionary and set subclasses of the built-in types

- [x] 1.1 In `src/permafrost/nodes.py`, make `FrozenList` a subclass of `list`, `FrozenDict` of `dict` and `FrozenSet` of `set`, with the slots, the overridden changing methods, `__init__`, `__eq__`, `__hash__`, `__copy__`, `__deepcopy__`, `__reduce__`, `__reduce_ex__`, `__repr__` and `FrozenList.__getitem__` for slices described in design decision 1. Keep each class `@final` and generic, give every method a docstring, and annotate the overrides `-> NoReturn`. Verify with tests in `tests/unit/test_nodes.py` that each listed changing method and in-place operator raises `ReadOnlyError` and leaves the node unchanged (spec scenario "Change a returned collection with an in-place operator"), that `isinstance()` gives `list`, `dict` and `set` (scenario "Check the built-in type of a returned collection"), that each node works as a dictionary key (scenario "Use a returned collection as a dictionary key"), and that `copy.copy()`, `copy.deepcopy()` and `pickle.dumps()` behave as before.
- [x] 1.2 Add a test in `tests/unit/test_nodes.py` that lists every public method and in-place operator of `list`, `dict` and `set` that changes the content, and checks that the matching read-only class overrides each one. Verify that the test fails when one override is removed.
- [x] 1.3 Change `children()`, `encode_node()` and the size accounting in `src/permafrost/types.py`, `build()` and the `make_*` helpers, and `_set()`, `_delete()` and `_merge()` in `src/permafrost/ops.py`, to read the built-in storage instead of `_data` for the three classes (design decision 5). Verify with `uv run pytest tests/unit` that every existing test passes unchanged, including the hash and encoding tests in `tests/unit/test_codec.py`, which show that hashes of dictionaries, lists and sets did not change.
- [x] 1.4 Verify with `uv run ty check` that the type tests in `tests/unit/test_typing.py` still pass. Add a test that calling `append()` on a `FrozenList[int]` is typed `NoReturn`.

## 2. Serialize frozen values with Pydantic

- [x] 2.1 In `src/permafrost/nodes.py`, add the `__pydantic_serializer__` class attribute to `FrozenTuple`, returning its built-in tuple with a variadic tuple return schema (design decision 2), with a comment that explains why `FrozenTuple` cannot subclass `tuple`. Verify with a test that `TypeAdapter(object).dump_json()` of a frozen tuple of models returns the same JSON as for the original tuple, with no warning.
- [x] 2.2 Create `tests/unit/test_serialization.py` with test models: a `BaseModel` and a Pydantic dataclass that inherits from `FrozenModel`, each with an `Attr` model and fields declared `list[Attr]`, `dict[str, int]`, `set[int]`, `Sequence[int]`, `Mapping[str, int]`, `object`, `Any`, `list[int] | None` and `dict[str, list[Attr]]`. Add a helper that dumps a value and its frozen form with `model_dump()`, `model_dump(mode="json")`, `model_dump_json()`, `TypeAdapter.dump_python()` and `TypeAdapter.dump_json()`, with warnings turned into errors, and compares the Python results and the parsed JSON. Verify that tests for the spec scenarios "Dump a frozen model to JSON", "Dump a frozen model to Python", "Dump a frozen Pydantic dataclass", "Fields declared with read-only abstract types", "Fields declared as object, Any or a union", "Collections and models nested at any depth" and "Frozen collection passed to a type adapter" pass.
- [x] 2.3 Add tests for the spec scenarios "Fields declared as tuple, frozenset or AbstractSet" (equal results, warning allowed) and "Dictionary key order differs from the original" (parsed JSON equal), and for the requirement "Serialization options apply to frozen values": `by_alias`, `exclude_none` on nested models, `exclude_defaults`, `include` and `exclude` with item indexes inside a list, and a `@computed_field` that reads a list field. Verify that the tests pass.
- [x] 2.4 In `README.md`, add a section on serializing frozen values with Pydantic, covering:
  - that the output is the same as before `freeze()`
  - the key order rule
  - that fields declared `tuple`, `frozenset` or `AbstractSet` serialize correctly with a warning
  - that `@field_serializer` and `@model_serializer` functions receive read-only collections
  - that `FrozenList`, `FrozenDict` and `FrozenSet` are instances of `list`, `dict` and `set`, and the limit for direct calls to built-in methods

  Replace the advice in "Models" to declare fields as `tuple[str, ...]` with `Sequence[str]`. Include a Python example that freezes a model and calls `model_dump_json()`. Verify with `uv run pytest tests/unit/test_readme.py`.
- [x] 2.5 Update `SPEC.md`: state the serialization behavior and the built-in base classes in the section on read-only values, and the limit of the read-only guarantee. Verify by reading the sections against `specs/frozen-values/spec.md` of this change.

## 3. Keep `model_fields_set` through freezing, updates and the external cache

- [x] 3.1 In `src/permafrost/codec.py`, make `encode_model()` take an optional fields-set mask and write it as a fourth element for the Pydantic model tag only (design decision 3). In `src/permafrost/types.py`, compute the mask in `_freeze_model()`, pass it to `make_model()`, reuse the original instance only when the mask matches, read it in `build()` (raising `_malformed()` when it is missing for a Pydantic model), and set `__pydantic_fields_set__` in `_build_model()` from a set shared per class and mask. Verify with tests in `tests/unit/test_freeze.py` for the spec scenarios "Dump a frozen model without unset fields", "Equal values, different explicitly set fields" and "Same values and same explicitly set fields", a test that dataclass hashes in `tests/unit/test_codec.py` are unchanged, and a test that two built models with the same mask share one set object.
- [x] 3.2 In `src/permafrost/ops.py`, make `_set()` add the changed field to the mask, and `_merge()` add the keys of a mapping or the `model_fields_set` of a model of the same class (design decision 4). Verify with tests in `tests/unit/test_ops.py` for the spec scenario "Update a field of a frozen model" and for both forms of `merge()`.
- [x] 3.3 Add a test for the spec scenario "Copy a frozen model with an update": `model_copy(update={"c": "x"})` on one frozen model leaves the `model_fields_set` of that model and of another frozen model with the same mask unchanged. Verify that the test passes.
- [x] 3.4 Add a unit test in `tests/unit/test_external_cache.py` with `MemoryBackend` and `tests/process.py`: a second process reads a frozen `M(a=2)` and gets `model_fields_set == {"a"}`. Add a test that an entry encoded without the mask is treated as a cache miss and calls the loader. Verify that both tests pass.
- [x] 3.5 Add a Redis integration test in `tests/integration/test_redis.py`, through the public `Store` API with the `redis_backend` and `redis_peer` fixtures and separate `Process` contexts. The writer stores a frozen model with nested list, dictionary and set fields and unset fields. The reader checks `model_fields_set`, `model_dump(exclude_unset=True)`, that the collections are instances of `list`, `dict` and `set`, and that the parsed `model_dump_json()` equals that of the original model, with warnings turned into errors (spec scenarios "Read a model with unset fields from another process" and "Serialize a model read from the external cache"). Verify with `uv run pytest tests/integration` with Docker available, and report it if Docker is not available.
- [x] 3.6 Update `SPEC.md` to state that the content of a Pydantic model includes its explicitly set fields. In `README.md`, state that `model_fields_set` is kept and that models with equal values but different explicitly set fields are stored separately. Verify with `uv run pytest tests/unit/test_readme.py` and by reading `SPEC.md` against both spec deltas of this change.

## 4. Measure serialization time

- [x] 4.1 Add `benchmarks/serialization.py`, which builds a model shaped like an Infrahub schema node (about 50 attribute models and 20 relationship models, each with list and dictionary fields), and prints the time of `model_dump()` and `model_dump_json()` for the original and the frozen model, and their ratio. Follow the structure of `benchmarks/dimensions.py`. Verify by running `uv run python benchmarks/serialization.py` and recording the ratios in the pull request description. Report whether each ratio is at most 1.5 (SC-002).

## 5. Integration checks

- [x] 5.1 Run `uv run ruff check`, `uv run ruff format --check`, `uv run ty check` and `uv run pytest`, and check by reading the changed files that every function, method and class in `src/permafrost/` has a docstring, including internal ones. Verify that all commands pass.
- [x] 5.2 Run `uv run pytest tests/integration` with Docker available. Verify that it passes, or report why it could not run.
- [x] 5.3 Run `openspec validate serialize-frozen-models --strict`. Verify that it reports no error.

## Workflow follow-up

- Confirm design decision 1 (subclasses of the built-in types, with fields declared `tuple` or `frozenset` still warning) before you start group 1.
- Archive the change after the pull request is reviewed and merged.

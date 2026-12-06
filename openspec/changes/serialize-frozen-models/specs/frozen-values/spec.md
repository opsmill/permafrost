# Spec Delta

## MODIFIED Requirements

### Requirement: Returned values are read-only
Every value that the library returns SHALL be read-only at every level. Assigning an attribute, setting or deleting a key, or adding, removing or replacing an item SHALL raise an error. This holds for every method and operator of the returned value. A caller that invokes a method of a built-in type directly on a returned collection, such as `list.append(value, item)`, is outside this guarantee.

#### Scenario: Set a key on a returned dictionary
- **WHEN** a user sets a key on a dictionary returned by the library
- **THEN** the library raises an error and the stored value is unchanged

#### Scenario: Append to a returned list
- **WHEN** a user appends an item to a list returned by the library
- **THEN** the library raises an error and the stored value is unchanged

#### Scenario: Assign a field on a returned model
- **WHEN** a user assigns a field on a Pydantic dataclass instance returned by the library
- **THEN** an error is raised and the stored value is unchanged

#### Scenario: Change a returned collection with an in-place operator
- **WHEN** a user applies `+=` to a returned list, `|=` to a returned dictionary or set, or calls `sort()`, `update()`, `add()` or `clear()` on a returned collection
- **THEN** the library raises an error and the stored value is unchanged

### Requirement: Read-only collections behave like built-in collections for reading
Read-only dictionaries, lists, tuples and sets returned by the library SHALL support the same read operations as the matching built-in types, including indexing, iteration, length, membership and comparison for equality with built-in values that have the same content. Read-only dictionaries, lists and sets SHALL be instances of the matching built-in type: `dict`, `list` or `set`.

#### Scenario: Compare a returned list with a built-in list
- **WHEN** a user stores `[1, 2, 3]` and compares the returned value with `[1, 2, 3]`
- **THEN** the comparison is true

#### Scenario: Check the built-in type of a returned collection
- **WHEN** a user stores `{"a": [1], "c": {3}}` and checks the returned values with `isinstance()`
- **THEN** the returned value is a `dict`, its value for `"a"` is a `list` and its value for `"c"` is a `set`

#### Scenario: Use a returned collection as a dictionary key
- **WHEN** a user uses a returned list, dictionary, tuple or set as a dictionary key
- **THEN** the lookup succeeds, and a returned tuple finds the entry stored under the equal built-in tuple

## ADDED Requirements

### Requirement: Frozen values serialize like the original values
Serializing a frozen Pydantic model, a frozen Pydantic dataclass that inherits from the library base class, or a frozen value through a Pydantic type adapter SHALL give the same result as serializing the value before it was frozen, to Python and to JSON, with no serializer warning. The same result means equal Python values and equal parsed JSON. For fields declared `tuple`, `frozenset` or `AbstractSet`, the result SHALL be the same and a serializer warning is allowed.

#### Scenario: Dump a frozen model to JSON
- **WHEN** a user freezes a Pydantic model whose fields are declared `list[Attr]`, `dict[str, int]` and `set[int]`, where `Attr` is a Pydantic model, and calls `model_dump_json()`
- **THEN** the parsed JSON is equal to the parsed JSON of the original model, and Pydantic raises no error

#### Scenario: Dump a frozen model to Python
- **WHEN** a user calls `model_dump()` on the same frozen model
- **THEN** the result is equal to the dump of the original model, each `Attr` is a dictionary, each collection is a built-in `list`, `dict` or `set`, and Pydantic emits no warning

#### Scenario: Dump a frozen Pydantic dataclass
- **WHEN** a user freezes a Pydantic dataclass that inherits from the library base class and has the same fields, and serializes it with a type adapter to Python and to JSON
- **THEN** both results are equal to those of the original instance, with no warning

#### Scenario: Fields declared with read-only abstract types
- **WHEN** a user freezes a model whose fields are declared `Sequence[int]` and `Mapping[str, int]` and dumps it to Python and to JSON
- **THEN** both results are equal to those of the original model, with no warning

#### Scenario: Fields declared as object, Any or a union
- **WHEN** a user freezes a model whose fields are declared `object`, `Any` and `list[int] | None`, each holding a collection, and dumps it to Python and to JSON
- **THEN** both results are equal to those of the original model, with no warning

#### Scenario: Collections and models nested at any depth
- **WHEN** a user freezes a model with a field declared `dict[str, list[Attr]]` and dumps it to Python and to JSON
- **THEN** both results are equal to those of the original model, and every `Attr` is a dictionary

#### Scenario: Frozen collection passed to a type adapter
- **WHEN** a user freezes `{"n": [Attr(name="a")]}` and calls `dump_python()` and `dump_json()` on a type adapter for `dict[str, list[Attr]]`
- **THEN** both results are equal to those for the original dictionary, with no warning

#### Scenario: Fields declared as tuple, frozenset or AbstractSet
- **WHEN** a user freezes a model whose fields are declared `tuple[int, ...]`, `frozenset[int]` and `AbstractSet[int]` and dumps it to Python and to JSON
- **THEN** both results are equal to those of the original model, and Pydantic can emit a serializer warning

#### Scenario: Dictionary key order differs from the original
- **WHEN** a user freezes `{"a": 1, "b": 2}`, then freezes a model whose `dict[str, int]` field holds `{"b": 2, "a": 1}`, and dumps the model to JSON
- **THEN** the parsed JSON is equal to that of the original model, and the keys can appear in the order `a`, `b`

### Requirement: Serialization options apply to frozen values
The serialization options `by_alias`, `exclude_none`, `exclude_defaults`, `exclude_unset`, `include` and `exclude`, and computed fields, SHALL give the same result on a frozen model as on the model before it was frozen, including options that select items inside collections.

#### Scenario: Exclude an item field inside a list
- **WHEN** a user dumps a frozen model with `exclude={"attributes": {0: {"name"}}}`
- **THEN** the result is equal to the dump of the original model with the same option

#### Scenario: Exclude None values in nested models
- **WHEN** a user dumps a frozen model whose list field holds models with `None` fields, with `exclude_none=True`
- **THEN** the result is equal to the dump of the original model with the same option

#### Scenario: Computed field reads a frozen collection
- **WHEN** a model has a computed field that returns the length of a list field, and a user dumps the frozen model
- **THEN** the computed field has the same value as in the dump of the original model

### Requirement: Frozen models keep their explicitly set fields
Freezing a Pydantic model SHALL keep the set of fields that were set explicitly (`model_fields_set`). Changing a field of a frozen Pydantic model through a library update operation SHALL add that field to the set of the new model.

#### Scenario: Dump a frozen model without unset fields
- **WHEN** a user creates a Pydantic model `M(a=2)`, where `M` also has the fields `b` and `c` with default values, freezes it and calls `model_dump(exclude_unset=True)`
- **THEN** the result is `{"a": 2}`

#### Scenario: Update a field of a frozen model
- **WHEN** a user sets the field `b` of the frozen `M(a=2)` with the library's update operation
- **THEN** the new model's `model_fields_set` is `{"a", "b"}`, and the previous model's is still `{"a"}`

#### Scenario: Copy a frozen model with an update
- **WHEN** a user calls `model_copy(update={"c": "x"})` on a frozen model
- **THEN** the copy's `model_fields_set` includes `c`, and the `model_fields_set` of the frozen model and of every other frozen model is unchanged

### Requirement: Explicitly set fields are part of the content hash
The content hash of a Pydantic model SHALL depend on its set of explicitly set fields. Two Pydantic models with equal field values and different sets of explicitly set fields SHALL have different hashes and SHALL NOT share a node. Pydantic dataclasses do not record explicitly set fields, and their hash SHALL NOT depend on them.

#### Scenario: Equal values, different explicitly set fields
- **WHEN** a user freezes `M(a=1)` and `M(a=1, b=[])`, where `[]` is the default value of `b`
- **THEN** the two frozen models have different hashes and are different objects

#### Scenario: Same values and same explicitly set fields
- **WHEN** a user freezes `M(a=1)` twice
- **THEN** both frozen models have the same hash and are the same object

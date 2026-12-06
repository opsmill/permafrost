# Spec Delta

## ADDED Requirements

### Requirement: Models fetched from the external cache keep their explicitly set fields
When the library rebuilds a Pydantic model from the external cache, the model SHALL have the same set of explicitly set fields (`model_fields_set`) as the model that was stored, and SHALL serialize with the same result.

#### Scenario: Read a model with unset fields from another process
- **WHEN** a process stores a frozen `M(a=2)`, where `M` also has the fields `b` and `c` with default values, with an external cache, and a second process that uses the same external cache reads the value
- **THEN** in the second process the model's `model_fields_set` is `{"a"}` and `model_dump(exclude_unset=True)` returns `{"a": 2}`

#### Scenario: Serialize a model read from the external cache
- **WHEN** a second process reads a frozen model with nested list and dictionary fields from the external cache and calls `model_dump_json()`
- **THEN** the parsed JSON is equal to the parsed JSON of the original model, with no warning

"""Model classes shared by the tests. They live in a module so they can be imported by path."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from enum import Enum, IntEnum, IntFlag, StrEnum

# A test model declares a field as Any, because Pydantic serializes Any fields by inference.
from typing import Any  # noqa: TID251

from pydantic import BaseModel, ConfigDict, Field, computed_field
from pydantic.dataclasses import dataclass

from permafrost import FrozenModel

POST_INIT_CALLS = []


class State(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"


class OtherState(str, Enum):
    PRESENT = "present"


class Color(StrEnum):
    RED = "red"


class Level(IntEnum):
    LOW = 1
    HIGH = 2
    HUGE = 2**70


class Perm(IntFlag):
    R = 4
    W = 2
    X = 1


@dataclass(frozen=True, slots=True)
class Interface(FrozenModel):
    name: str
    vlans: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class Device(FrozenModel):
    name: str
    site: str = "paris"
    interfaces: tuple[Interface, ...] = ()
    tags: list[str] | None = None

    def __post_init__(self) -> None:
        POST_INIT_CALLS.append(self.name)


class Site(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    devices: list[str] = []


class Item(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    state: State = State.PRESENT


class Attr(BaseModel):
    """An attribute of a schema node, nested inside collections."""

    model_config = ConfigDict(frozen=True)

    name: str
    label: str | None = None


class SchemaNode(BaseModel):
    """A model shaped like an Infrahub schema node, with a field of each declared collection type."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    name: str
    kind: str = Field(default="node", alias="schemaKind")
    attributes: list[Attr] = []
    counts: dict[str, int] = {}
    tags: set[int] = set()
    sequence: Sequence[int] = ()
    mapping: Mapping[str, int] = {}
    anything: object = None
    loose: Any = None
    optional: list[int] | None = None
    nested: dict[str, list[Attr]] = {}

    @computed_field
    @property
    def attribute_count(self) -> int:
        """Return the number of attributes."""
        return len(self.attributes)


@dataclass(frozen=True, slots=True)
class SchemaData(FrozenModel):
    """A Pydantic dataclass with the same collection fields as ``SchemaNode``."""

    name: str
    attributes: list[Attr] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    tags: set[int] = Field(default_factory=set)
    sequence: Sequence[int] = ()
    mapping: Mapping[str, int] = Field(default_factory=dict)
    anything: object = None
    loose: Any = None
    optional: list[int] | None = None
    nested: dict[str, list[Attr]] = Field(default_factory=dict)


class TupleFields(BaseModel):
    """A model with fields that Pydantic serializes as ``tuple`` or ``frozenset``, which the read-only forms are not."""

    model_config = ConfigDict(frozen=True)

    numbers: tuple[int, ...] = ()
    attributes: tuple[Attr, ...] = ()
    unique: frozenset[int] = frozenset()
    abstract_set: AbstractSet[int] = frozenset()


class Settings(BaseModel):
    """A model with default values, to check the fields that were set explicitly."""

    model_config = ConfigDict(frozen=True)

    a: int = 1
    b: list[int] = []
    c: str | None = None

"""Read-only node classes.

Every node stores its content hash in the ``_pf_hash`` slot. Nodes are created
only by Permafrost (``permafrost.types`` and ``permafrost.keymap``), which sets
the slots through the member descriptors and so bypasses ``__setattr__``.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import NoReturn, Self, SupportsIndex, final, overload

from pydantic_core import SchemaSerializer, core_schema

from .errors import ReadOnlyError


def _read_only(self: object, *args: object) -> NoReturn:
    """Raise ``ReadOnlyError``: used for every method that would change a node."""
    raise ReadOnlyError(f"{type(self).__name__} is read-only")


class _Frozen:
    """Base class of the read-only node classes: refuses attribute changes, copies and pickling."""

    __slots__ = ()

    _pf_hash: bytes

    __setattr__ = _read_only
    __delattr__ = _read_only

    def __hash__(self) -> int:
        """Return the first 8 bytes of the content hash as an integer."""
        return int.from_bytes(self._pf_hash[:8])

    def __copy__(self) -> Self:
        """Return the node itself: a read-only node needs no copy."""
        return self

    def __deepcopy__(self, memo: object) -> Self:
        """Return the node itself: a read-only node needs no copy."""
        return self

    def __reduce__(self) -> NoReturn:
        """Raise ``TypeError``: nodes cannot be pickled."""
        raise TypeError(f"{type(self).__name__} cannot be pickled")


@final
class FrozenDict[K, V](_Frozen, dict[K, V]):
    """Read-only dictionary.

    It is a subclass of ``dict``, so that code which checks for a ``dict``,
    such as Pydantic's serializer, accepts it. Every method and operator that
    would change it raises ``ReadOnlyError``. Calling a ``dict`` method directly
    on it, such as ``dict.__setitem__(node, key, value)``, bypasses this check
    and must not be done.
    """

    __slots__ = ("__weakref__", "_pf_hash")

    _pf_hash: bytes

    @classmethod
    def _new(cls, data: dict[K, V], h: bytes) -> FrozenDict[K, V]:
        """Create a dictionary node holding the items of ``data``, with content hash ``h``."""
        obj = dict.__new__(cls)
        dict.update(obj, data)
        _set_dict_hash(obj, h)
        return obj

    def __init__(self, *args: object, **kwargs: object) -> NoReturn:
        """Raise ``ReadOnlyError``: only Permafrost creates dictionary nodes."""
        _read_only(self)

    def __setitem__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __delitem__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __ior__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def clear(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def pop(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def popitem(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def setdefault(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def update(self, *args: object, **kwargs: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __eq__(self, other: object) -> bool:
        """Compare by content hash with another ``FrozenDict``, and by content with any other mapping."""
        if type(other) is FrozenDict:
            return self._pf_hash == other._pf_hash
        if isinstance(other, dict):
            return dict.__eq__(self, other)
        if isinstance(other, Mapping):
            return dict.__eq__(self, dict(other.items()))
        return NotImplemented

    def __ne__(self, other: object) -> bool:
        """Return the opposite of ``__eq__``."""
        result = self.__eq__(other)
        return result if result is NotImplemented else not result

    __hash__ = _Frozen.__hash__

    def __or__(self, other: object) -> NoReturn:
        """Raise ``ReadOnlyError``: use ``permafrost.merge()`` to combine dictionaries."""
        raise ReadOnlyError("FrozenDict is read-only, use permafrost.merge()")

    def __repr__(self) -> str:
        """Return ``FrozenDict({...})``."""
        return f"FrozenDict({dict.__repr__(self)})"


class _FrozenSequence[T](_Frozen, Sequence[T]):
    """Base class of ``FrozenList`` and ``FrozenTuple``: a read-only sequence stored as a tuple."""

    __slots__ = ()

    _data: tuple[T, ...]

    @overload
    def __getitem__(self, index: int) -> T: ...
    @overload
    def __getitem__(self, index: slice) -> tuple[T, ...]: ...
    def __getitem__(self, index: int | slice) -> T | tuple[T, ...]:
        """Return the item at ``index``, or a tuple of items for a slice."""
        return self._data[index]

    def __iter__(self) -> Iterator[T]:
        """Iterate over the items, in order."""
        return iter(self._data)

    def __len__(self) -> int:
        """Return the number of items."""
        return len(self._data)

    def __contains__(self, item: object) -> bool:
        """Return whether ``item`` is in the sequence."""
        return item in self._data

    def __reversed__(self) -> Iterator[T]:
        """Iterate over the items, last first."""
        return reversed(self._data)

    def __repr__(self) -> str:
        """Return the class name and the items as a list, such as ``FrozenList([...])``."""
        return f"{type(self).__name__}({list(self._data)!r})"


@final
class FrozenList[T](_Frozen, list[T]):
    """Read-only list.

    It is a subclass of ``list``, so that code which checks for a ``list``,
    such as Pydantic's serializer, accepts it. Every method and operator that
    would change it raises ``ReadOnlyError``. Calling a ``list`` method directly
    on it, such as ``list.append(node, item)``, bypasses this check and must
    not be done.
    """

    __slots__ = ("__weakref__", "_pf_hash")

    _pf_hash: bytes

    @classmethod
    def _new(cls, items: Iterable[T], h: bytes) -> FrozenList[T]:
        """Create a list node holding ``items``, with content hash ``h``."""
        obj = list.__new__(cls)
        list.extend(obj, items)
        _set_list_hash(obj, h)
        return obj

    def __init__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``: only Permafrost creates list nodes."""
        _read_only(self)

    @overload
    def __getitem__(self, index: SupportsIndex) -> T: ...
    @overload
    def __getitem__(self, index: slice) -> tuple[T, ...]: ...
    def __getitem__(self, index: SupportsIndex | slice) -> T | tuple[T, ...]:  # ty: ignore[invalid-method-override]
        """Return the item at ``index``, or a tuple of items for a slice."""
        if isinstance(index, slice):
            return tuple(list.__getitem__(self, index))
        return list.__getitem__(self, index)

    def __setitem__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __delitem__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __iadd__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __imul__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def append(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def extend(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def insert(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def remove(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def pop(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def clear(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def sort(self, *args: object, **kwargs: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def reverse(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __eq__(self, other: object) -> bool:
        """Compare by content hash with another ``FrozenList``, and item by item with a ``list``."""
        if type(other) is FrozenList:
            return self._pf_hash == other._pf_hash
        return list.__eq__(self, other)

    def __ne__(self, other: object) -> bool:
        """Return the opposite of ``__eq__``."""
        result = self.__eq__(other)
        return result if result is NotImplemented else not result

    __hash__ = _Frozen.__hash__

    def __repr__(self) -> str:
        """Return ``FrozenList([...])``."""
        return f"FrozenList({list.__repr__(self)})"


@final
class FrozenTuple[T](_FrozenSequence[T]):
    """Read-only tuple."""

    __slots__ = ("__weakref__", "_data", "_pf_hash")

    _pf_hash: bytes

    @classmethod
    def _new(cls, items: tuple[T, ...], h: bytes) -> FrozenTuple[T]:
        """Create a tuple node holding ``items``, with content hash ``h``."""
        obj = object.__new__(cls)
        _set_tuple_data(obj, items)
        _set_tuple_hash(obj, h)
        return obj

    def __eq__(self, other: object) -> bool:
        """Compare by content hash with another ``FrozenTuple``, and by content with a ``tuple``."""
        if isinstance(other, FrozenTuple):
            return self._pf_hash == other._pf_hash
        if isinstance(other, tuple):
            return self._data == other
        return NotImplemented

    def __hash__(self) -> int:
        """Return the hash of the items as a built-in tuple."""
        # Same hash as the built-in tuple, so that a FrozenTuple key matches a tuple key.
        return hash(self._data)


@final
class FrozenSet[T](_Frozen, set[T]):
    """Read-only set.

    It is a subclass of ``set``, so that code which checks for a ``set``, such
    as Pydantic's serializer, accepts it. Every method and operator that would
    change it raises ``ReadOnlyError``. Calling a ``set`` method directly on it,
    such as ``set.add(node, item)``, bypasses this check and must not be done.
    """

    # ``set`` already provides the slot for weak references.
    __slots__ = ("_pf_hash", "_pf_set_hash")

    _pf_hash: bytes
    _pf_set_hash: int

    @classmethod
    def _new(cls, items: Iterable[T], h: bytes) -> FrozenSet[T]:
        """Create a set node holding ``items``, with content hash ``h``."""
        obj = set.__new__(cls)
        set.update(obj, items)
        _set_set_hash(obj, h)
        return obj

    def __init__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``: only Permafrost creates set nodes."""
        _read_only(self)

    def __ior__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __iand__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __isub__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __ixor__(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def add(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def discard(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def remove(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def pop(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def clear(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def update(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def intersection_update(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def difference_update(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def symmetric_difference_update(self, *args: object) -> NoReturn:
        """Raise ``ReadOnlyError``."""
        _read_only(self)

    def __eq__(self, other: object) -> bool:
        """Compare by content hash with another ``FrozenSet``, and by content with a ``set`` or ``frozenset``."""
        if type(other) is FrozenSet:
            return self._pf_hash == other._pf_hash
        return set.__eq__(self, other)

    def __ne__(self, other: object) -> bool:
        """Return the opposite of ``__eq__``."""
        result = self.__eq__(other)
        return result if result is NotImplemented else not result

    def __hash__(self) -> int:
        """Return the hash of the items as a built-in frozenset, computed once."""
        # Same hash as the built-in frozenset, so that a FrozenSet key matches a frozenset key.
        try:
            return self._pf_set_hash
        except AttributeError:
            value = hash(frozenset(self))
            _set_set_set_hash(self, value)
            return value

    def __repr__(self) -> str:
        """Return ``FrozenSet({...})``."""
        return f"FrozenSet({set(self)!r})"


class FrozenModel:
    """Base class for Pydantic dataclasses stored in Permafrost.

    It adds a slot for weak references and a slot for the content hash. Use it
    with ``@pydantic.dataclasses.dataclass(frozen=True, slots=True)``.
    """

    __slots__ = ("__weakref__", "_pf_hash")


@final
class KMBranch(_Frozen):
    """Branch of a key map: a 32-bit bitmap and one child for each set bit.

    A child is either an entry ``(key, value_hash)`` or another key map node.
    """

    __slots__ = ("__weakref__", "_pf_hash", "bitmap", "children")

    bitmap: int
    children: tuple[KMChild, ...]
    _pf_hash: bytes

    @classmethod
    def _new(cls, bitmap: int, children: tuple[KMChild, ...], h: bytes) -> KMBranch:
        """Create a key map branch with ``bitmap`` and ``children``, with content hash ``h``."""
        obj = object.__new__(cls)
        _set_branch_bitmap(obj, bitmap)
        _set_branch_children(obj, children)
        _set_branch_hash(obj, h)
        return obj

    def __eq__(self, other: object) -> bool:
        """Compare by content hash with another ``KMBranch``."""
        if isinstance(other, KMBranch):
            return self._pf_hash == other._pf_hash
        return NotImplemented

    __hash__ = _Frozen.__hash__

    def __repr__(self) -> str:
        """Return ``KMBranch(<hex hash>)``."""
        return f"KMBranch({self._pf_hash.hex()})"


@final
class KMCollision(_Frozen):
    """Key map node for keys whose key hashes are equal, sorted by key."""

    __slots__ = ("__weakref__", "_pf_hash", "entries")

    entries: tuple[tuple[str, bytes], ...]
    _pf_hash: bytes

    @classmethod
    def _new(cls, entries: tuple[tuple[str, bytes], ...], h: bytes) -> KMCollision:
        """Create a key map collision node with ``entries``, with content hash ``h``."""
        obj = object.__new__(cls)
        _set_collision_entries(obj, entries)
        _set_collision_hash(obj, h)
        return obj

    def __eq__(self, other: object) -> bool:
        """Compare by content hash with another ``KMCollision``."""
        if isinstance(other, KMCollision):
            return self._pf_hash == other._pf_hash
        return NotImplemented

    __hash__ = _Frozen.__hash__

    def __repr__(self) -> str:
        """Return ``KMCollision(<hex hash>)``."""
        return f"KMCollision({self._pf_hash.hex()})"


_set_dict_hash = FrozenDict.__dict__["_pf_hash"].__set__
_set_list_hash = FrozenList.__dict__["_pf_hash"].__set__
_set_tuple_data = FrozenTuple.__dict__["_data"].__set__
_set_tuple_hash = FrozenTuple.__dict__["_pf_hash"].__set__
_set_set_hash = FrozenSet.__dict__["_pf_hash"].__set__
_set_set_set_hash = FrozenSet.__dict__["_pf_set_hash"].__set__
_set_branch_bitmap = KMBranch.__dict__["bitmap"].__set__
_set_branch_children = KMBranch.__dict__["children"].__set__
_set_branch_hash = KMBranch.__dict__["_pf_hash"].__set__
_set_collision_entries = KMCollision.__dict__["entries"].__set__
_set_collision_hash = KMCollision.__dict__["_pf_hash"].__set__
set_model_hash = FrozenModel.__dict__["_pf_hash"].__set__

# A child of a key map branch: an entry ``(key, value_hash)`` or another key map node.
type KMChild = tuple[str, bytes] | KMBranch | KMCollision

COLLECTION_TYPES = (FrozenDict, FrozenList, FrozenTuple, FrozenSet)


def _tuple_items(node: FrozenTuple[object]) -> tuple[object, ...]:
    """Return the built-in tuple that a tuple node holds, without copying it: Pydantic serializes its items."""
    return node._data


# FrozenTuple cannot subclass ``tuple``: Python does not allow weak references to
# instances of a tuple subclass, and the registry holds every node by weak
# reference. Pydantic serializes an object of a type it does not know with the
# serializer in its ``__pydantic_serializer__`` attribute, so a FrozenTuple in a
# field declared ``object``, ``Any`` or a union serializes as a tuple. A field
# declared ``tuple`` still gives the same result, after a serializer warning.
FrozenTuple.__pydantic_serializer__ = SchemaSerializer(  # ty: ignore[unresolved-attribute]
    core_schema.any_schema(
        serialization=core_schema.plain_serializer_function_ser_schema(
            _tuple_items,
            return_schema=core_schema.tuple_schema([core_schema.any_schema()], variadic_item_index=0),
        )
    )
)

KEYMAP_TYPES = (KMBranch, KMCollision)

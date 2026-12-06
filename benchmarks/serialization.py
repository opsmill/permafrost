"""Measure the time to serialize a frozen model with Pydantic, compared with the original model.

The model is shaped like an Infrahub schema node: about 50 attribute models and
20 relationship models, each with list and dictionary fields.

Run with: uv run python benchmarks/serialization.py
"""

from __future__ import annotations

import timeit
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from permafrost import freeze

ATTRIBUTES = 50
RELATIONSHIPS = 20
REPEATS = 5
CALLS = 200


class Attribute(BaseModel):
    """An attribute of a schema node."""

    model_config = ConfigDict(frozen=True)

    name: str
    kind: str
    label: str | None = None
    optional: bool = True
    choices: list[str] = []
    parameters: dict[str, int] = {}


class Relationship(BaseModel):
    """A relationship of a schema node."""

    model_config = ConfigDict(frozen=True)

    name: str
    peer: str
    cardinality: str = "many"
    filters: list[str] = []
    labels: dict[str, str] = {}


class NodeSchema(BaseModel):
    """A schema node with attributes and relationships."""

    model_config = ConfigDict(frozen=True)

    name: str
    namespace: str
    inherit_from: list[str] = []
    attributes: list[Attribute] = []
    relationships: list[Relationship] = []
    uniqueness_constraints: list[list[str]] | None = None


def node_schema() -> NodeSchema:
    """Return a schema node with ``ATTRIBUTES`` attributes and ``RELATIONSHIPS`` relationships."""
    return NodeSchema(
        name="Device",
        namespace="Infra",
        inherit_from=["CoreArtifactTarget", "CoreNode"],
        attributes=[
            Attribute(
                name=f"attribute{i}",
                kind="Text",
                label=f"Attribute {i}",
                choices=[f"choice{j}" for j in range(3)],
                parameters={"min_length": 1, "max_length": 64},
            )
            for i in range(ATTRIBUTES)
        ],
        relationships=[
            Relationship(
                name=f"relationship{i}",
                peer=f"InfraPeer{i}",
                filters=["name__value", "id"],
                labels={"en": f"Relationship {i}"},
            )
            for i in range(RELATIONSHIPS)
        ],
        uniqueness_constraints=[["name__value"], ["namespace__value", "name__value"]],
    )


def best_time(call: Callable[[], object]) -> float:
    """Return the best time of one call, in seconds, over ``REPEATS`` runs of ``CALLS`` calls."""
    return min(timeit.repeat(call, number=CALLS, repeat=REPEATS)) / CALLS


def measure() -> None:
    """Print the time of each dump method for the original and the frozen model, and their ratio."""
    original = node_schema()
    frozen = freeze(original)
    assert frozen.model_dump() == original.model_dump()
    print(f"Schema node with {ATTRIBUTES} attributes and {RELATIONSHIPS} relationships:")
    for method in ("model_dump", "model_dump_json"):
        before = best_time(getattr(original, method))
        after = best_time(getattr(frozen, method))
        print(f"  {method}(): original {before * 1e6:.0f} µs, frozen {after * 1e6:.0f} µs, ratio {after / before:.2f}")


if __name__ == "__main__":
    measure()

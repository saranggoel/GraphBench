"""Shared types for generation."""

from __future__ import annotations

from dataclasses import dataclass

from infragraph.graph import ServiceGraph


@dataclass
class DomainBlueprint:
    domain_id: str
    description: str
    gold: ServiceGraph
    constraint_specs: list[dict]

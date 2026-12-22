"""Cross-model contracts, projections, and consistency validation."""

from .generator import MultiModelResult, export_multimodel, generate_multimodel
from .models import (
    AttributeSpec,
    EntitySpec,
    IdentityRegistry,
    MultiModelContract,
    RelationshipSpec,
    load_multimodel_contract,
)

__all__ = [
    "AttributeSpec",
    "EntitySpec",
    "IdentityRegistry",
    "MultiModelContract",
    "MultiModelResult",
    "RelationshipSpec",
    "export_multimodel",
    "generate_multimodel",
    "load_multimodel_contract",
]

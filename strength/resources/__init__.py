"""Versioned resource vectors for official, playtest and licensed D&D publications."""
from .build import build
from .abilities import validate_allocation,origin_scores
from .catalog import Catalog
from .schema import resource_id
from .verify import verify

__all__=("build","verify","Catalog","resource_id","validate_allocation","origin_scores")

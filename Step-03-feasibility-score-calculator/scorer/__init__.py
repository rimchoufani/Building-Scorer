# scorer/__init__.py
from .inputs import BuildingInputs
from .engine import calculate_viability_score

__all__ = ['BuildingInputs', 'calculate_viability_score']
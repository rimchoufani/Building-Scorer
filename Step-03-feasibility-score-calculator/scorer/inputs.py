# scorer/inputs.py
from dataclasses import dataclass
from typing import Optional

@dataclass
class BuildingInputs:
    """
    Represents all the information we know about a building.
    Each field is Optional because we might not always have complete data.
    """
    
    # From facade image segmentation
    window_wall_ratio: Optional[float] = None
    facade_material: Optional[str] = None
    shading_coverage: Optional[float] = None   # 0–1: fraction of facade in shade/shadow
    
    # Building metadata
    building_type: Optional[str] = None
    year_built: Optional[int] = None
    facade_orientation: Optional[str] = None
    climate_zone: Optional[str] = None
    
    # Building systems
    glazing_type: Optional[str] = None       # single, single_tinted, double_clear, double_low_e, triple_clear, triple_low_e
    hvac_type: Optional[str] = None
    roof_type: Optional[str] = None
    insulation_type: Optional[str] = None
    has_pv_panels: Optional[bool] = None
    has_rainwater_harvesting: Optional[bool] = None
    has_smart_systems: Optional[bool] = None
    has_vegetation: Optional[bool] = None
    
    # Physical building dimension
    building_height_m: Optional[float] = None

    # FROM TEAMMATE'S MODEL (integration points)
    predicted_energy_kwh_m2: Optional[float] = None
    predicted_carbon_kgco2_m2: Optional[float] = None

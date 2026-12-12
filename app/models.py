"""Pydantic data models for the VCPD Wanted-Level & Police Response Simulator."""

from typing import Literal
from pydantic import BaseModel, Field


StrategyType = Literal["Patrol", "Pursuit", "Containment", "Roadblock", "SWAT Strike", "Negotiation"]


class ActionRequest(BaseModel):
    """Player action submitted from dashboard or voice input."""

    action: str = Field(..., min_length=2, max_length=300, description="Simulated player action")
    zone_id: str = Field(default="ocean_beach", description="Vice City zone identifier")


class MissionResolveRequest(BaseModel):
    """Player tactical choice to resolve the active counter-mission."""

    choice_index: int = Field(..., ge=0, le=1, description="0 for high-risk, 1 for stealth/evade")


class ZoneInfo(BaseModel):
    """City district on the Vice City tactical map."""

    id: str
    name: str
    x: float
    y: float
    risk_level: str


class PoliceUnit(BaseModel):
    """Active police unit tracked on the city map."""

    unit_id: str
    callsign: str
    unit_type: Literal["Patrol Car", "Interceptor", "Roadblock", "SWAT Van", "Air-1 Chopper"]
    x: float
    y: float
    target_zone: str
    status: Literal["Standby", "En Route", "Engaging", "Perimeter"]


class IncidentRecord(BaseModel):
    """AI-classified incident and resulting police response."""

    id: str
    timestamp: str
    zone_id: str
    zone_name: str
    player_action: str
    crime_category: str
    severity_score: int = Field(..., ge=1, le=5)
    wanted_delta: int
    new_wanted_level: int = Field(..., ge=0, le=5)
    strategy: StrategyType
    ai_reasoning: str
    police_response: str
    radio_chatter: list[str]
    dynamic_event: str
    consequence: str
    provider_used: str


class MissionChallenge(BaseModel):
    """Dynamic mission/challenge triggered during pursuit."""

    title: str
    objective: str
    choices: list[str]
    reward_xp: int
    status: Literal["Active", "Completed", "Failed"]


class SimulationState(BaseModel):
    """Full live state returned to the dashboard."""

    wanted_level: int = Field(..., ge=0, le=5)
    heat_points: int = Field(..., ge=0, le=100)
    player_status: str
    player_health: int = Field(..., ge=0, le=100)
    player_xp: int = Field(..., ge=0)
    active_strategy: StrategyType
    active_zone: str
    ai_provider: str
    zones: list[ZoneInfo]
    units: list[PoliceUnit]
    active_mission: MissionChallenge | None = None
    incidents: list[IncidentRecord]
    radio_feed: list[str]

"""FastAPI server for the VCPD AI Wanted-Level & Police Response Simulator."""

from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.models import ActionRequest, MissionResolveRequest, SimulationState
from app.simulator import simulator

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="VCPD AI Dispatch — HACK CITY",
    description="AI-Powered Wanted Level & Police Response Simulator",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Serve the Vice City Tactical Command Center UI."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    """Return service health and active AI provider."""
    return {"status": "ok", "ai_provider": settings.active_provider}


@app.get("/api/state", response_model=SimulationState)
async def get_state() -> SimulationState:
    """Return the current simulation state."""
    try:
        return simulator.get_state()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read state: {exc}") from exc


@app.post("/api/action", response_model=SimulationState)
async def submit_action(payload: ActionRequest) -> SimulationState:
    """Process a simulated player action through the AI dispatch engine."""
    try:
        return await simulator.process_action(payload.action.strip(), payload.zone_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Action processing failed: {exc}") from exc


@app.post("/api/mission/resolve", response_model=SimulationState)
async def resolve_mission(payload: MissionResolveRequest) -> SimulationState:
    """Resolve the active counter-mission with the player's tactical choice."""
    try:
        return simulator.resolve_mission(payload.choice_index)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Mission resolution failed: {exc}") from exc


@app.post("/api/cooldown", response_model=SimulationState)
async def cooldown_heat() -> SimulationState:
    """Reduce wanted level by 1 star (Pay 'n' Spray / Lay Low)."""
    try:
        return simulator.cool_down()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Cooldown failed: {exc}") from exc


@app.post("/api/reset", response_model=SimulationState)
async def reset_simulation() -> SimulationState:
    """Reset the simulation back to 0-star patrol."""
    try:
        return simulator.reset()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Reset failed: {exc}") from exc

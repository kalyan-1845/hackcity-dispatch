"""Core Vice City wanted-level, multi-unit dispatch, and persistent history engine."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

from app.ai_engine import analyze_player_action
from app.config import settings
from app.models import (
    IncidentRecord,
    MissionChallenge,
    PoliceUnit,
    SimulationState,
    StrategyType,
    ZoneInfo,
)

STATE_FILE = Path(__file__).resolve().parent.parent / "data" / "session_state.json"

ZONES: dict[str, ZoneInfo] = {
    "ocean_beach": ZoneInfo(id="ocean_beach", name="Ocean Beach", x=80, y=70, risk_level="Moderate"),
    "downtown": ZoneInfo(id="downtown", name="Downtown Vice", x=42, y=28, risk_level="High"),
    "starfish_island": ZoneInfo(id="starfish_island", name="Starfish Island", x=55, y=54, risk_level="VIP Secure"),
    "vice_port": ZoneInfo(id="vice_port", name="Vice Port", x=24, y=78, risk_level="Smuggler Hub"),
    "escobar_airport": ZoneInfo(id="escobar_airport", name="Escobar Intl", x=18, y=30, risk_level="Restricted"),
}


class ViceCitySimulator:
    """Stateful simulation engine for VCPD Wanted Level & Police Response."""

    def __init__(self) -> None:
        if not self._load_state():
            self.reset()

    def _save_state(self) -> None:
        """Persist current criminal profile and simulation state to disk."""
        try:
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(self.get_state().model_dump_json(indent=2), encoding="utf-8")
        except Exception:
            pass

    def _load_state(self) -> bool:
        """Load persisted simulation state if available."""
        try:
            if not STATE_FILE.exists():
                return False
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            state = SimulationState(**data)
            self.wanted_level = state.wanted_level
            self.heat_points = state.heat_points
            self.player_health = state.player_health
            self.player_xp = state.player_xp
            self.active_strategy = state.active_strategy
            self.active_zone = state.active_zone
            self.active_mission = state.active_mission
            self.incidents = state.incidents
            self.radio_feed = state.radio_feed
            self.units = state.units
            return True
        except Exception:
            return False

    def reset(self) -> SimulationState:
        """Reset the simulation to clean 0-star patrol state."""
        self.wanted_level: int = 0
        self.heat_points: int = 0
        self.player_health: int = 100
        self.player_xp: int = 0
        self.active_strategy: StrategyType = "Patrol"
        self.active_zone: str = "ocean_beach"
        self.active_mission: MissionChallenge | None = None
        self.incidents: list[IncidentRecord] = []
        self.radio_feed: list[str] = [
            "Dispatch: Vice City grid online. All VCPD units on routine patrol."
        ]
        self.units: list[PoliceUnit] = self._spawn_units(0, "ocean_beach")
        self._save_state()
        return self.get_state()

    def _spawn_units(self, wanted: int, zone_id: str) -> list[PoliceUnit]:
        """Place active police units in a non-overlapping tactical ring around the zone."""
        zone = ZONES.get(zone_id, ZONES["ocean_beach"])
        specs: list[tuple[str, str, str, str]] = [
            ("u1", "VCPD-11", "Patrol Car", "Standby" if wanted == 0 else "Engaging")
        ]
        if wanted >= 2:
            specs.append(("u2", "INTERCEPT-2", "Interceptor", "En Route"))
        if wanted >= 3:
            specs.append(("u3", "BLOCKADE-7", "Roadblock", "Perimeter"))
        if wanted >= 4:
            specs.append(("u4", "SWAT-ALPHA", "SWAT Van", "Engaging"))
        if wanted >= 5:
            specs.append(("u5", "AIR-1", "Air-1 Chopper", "Engaging"))

        offsets = [(14, -14), (-14, -14), (16, 12), (-14, 14), (0, -20)]
        units: list[PoliceUnit] = []
        for idx, (uid, callsign, utype, status) in enumerate(specs):
            dx, dy = offsets[idx % len(offsets)]
            units.append(
                PoliceUnit(
                    unit_id=uid,
                    callsign=callsign,
                    unit_type=utype,  # type: ignore[arg-type]
                    x=max(10, min(90, zone.x + dx)),
                    y=max(10, min(90, zone.y + dy)),
                    target_zone=zone.name,
                    status=status,  # type: ignore[arg-type]
                )
            )
        return units

    def _history_summary(self) -> str:
        """Summarize criminal profile and recent incidents for long-term AI memory."""
        if not self.incidents:
            return "Clean record: no prior offenses."
        counts = Counter(i.crime_category for i in self.incidents)
        top_crime, top_count = counts.most_common(1)[0]
        recent = "; ".join(
            f"{i.crime_category} in {i.zone_name} ({i.new_wanted_level}★)" for i in self.incidents[:3]
        )
        return f"Total offenses: {len(self.incidents)} (repeat {top_crime} x{top_count}). Recent: {recent}"

    def _player_status_label(self) -> str:
        """Derive a GTA-style status string from wanted level and health."""
        if self.player_health <= 0:
            return "WASTED"
        labels = {
            0: "Clean / Undetected",
            1: "Low Heat — Patrol Alert",
            2: "Active Pursuit",
            3: "High Alert — Roadblocks",
            4: "SWAT Mobilized",
            5: "MOST WANTED — Full Lockdown",
        }
        return labels.get(self.wanted_level, "Active Pursuit")

    async def process_action(self, action: str, zone_id: str) -> SimulationState:
        """Analyze a player action via AI, update wanted level, units, and mission."""
        zone = ZONES.get(zone_id, ZONES["ocean_beach"])
        self.active_zone = zone.id

        ai_result = await analyze_player_action(
            action=action,
            zone_name=zone.name,
            wanted_level=self.wanted_level,
            history_summary=self._history_summary(),
        )

        self.wanted_level = max(0, min(5, self.wanted_level + ai_result["wanted_delta"]))
        if self.wanted_level == 0 and ai_result["severity_score"] >= 1 and ai_result["wanted_delta"] > 0:
            self.wanted_level = 1

        self.heat_points = min(100, max(0, self.wanted_level * 20))
        self.active_strategy = ai_result["strategy"]
        if self.wanted_level >= 4:
            self.player_health = max(15, self.player_health - 8)
        self.player_xp += ai_result["severity_score"] * 25

        self.units = self._spawn_units(self.wanted_level, zone.id)
        self.active_mission = MissionChallenge(
            title=ai_result["mission_title"],
            objective=ai_result["mission_objective"],
            choices=ai_result["mission_choices"],
            reward_xp=max(50, self.wanted_level * 100),
            status="Active",
        )

        record = IncidentRecord(
            id=str(uuid.uuid4())[:8],
            timestamp=datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
            zone_id=zone.id,
            zone_name=zone.name,
            player_action=action,
            crime_category=ai_result["crime_category"],
            severity_score=ai_result["severity_score"],
            wanted_delta=ai_result["wanted_delta"],
            new_wanted_level=self.wanted_level,
            strategy=ai_result["strategy"],
            ai_reasoning=ai_result["ai_reasoning"],
            police_response=ai_result["police_response"],
            radio_chatter=ai_result["radio_chatter"],
            dynamic_event=ai_result["dynamic_event"],
            consequence=ai_result["consequence"],
            provider_used=ai_result["provider_used"],
        )
        self.incidents.insert(0, record)
        self.incidents = self.incidents[:20]

        for line in reversed(ai_result["radio_chatter"]):
            self.radio_feed.insert(0, f"[{record.timestamp}] {line}")
        self.radio_feed = self.radio_feed[:16]
        self._save_state()
        return self.get_state()

    def resolve_mission(self, choice_index: int) -> SimulationState:
        """Resolve the active counter-mission using the player's tactical choice."""
        if not self.active_mission or self.active_mission.status != "Active":
            return self.get_state()

        chosen = self.active_mission.choices[choice_index]
        success = choice_index == 1
        if success:
            self.active_mission.status = "Completed"
            self.player_xp += self.active_mission.reward_xp
            self.wanted_level = max(0, self.wanted_level - 1)
            self.heat_points = self.wanted_level * 20
            self.radio_feed.insert(0, f"Dispatch: Suspect executed '{chosen}' — visual lost! ({self.wanted_level}★)")
        else:
            self.active_mission.status = "Failed"
            self.player_health = max(10, self.player_health - 12)
            self.wanted_level = min(5, self.wanted_level + 1)
            self.heat_points = self.wanted_level * 20
            self.radio_feed.insert(0, f"Dispatch: '{chosen}' intercepted! Units closing in ({self.wanted_level}★).")

        self.active_strategy = "Patrol" if self.wanted_level == 0 else self.active_strategy
        self.units = self._spawn_units(self.wanted_level, self.active_zone)
        self.radio_feed = self.radio_feed[:16]
        self._save_state()
        return self.get_state()

    def cool_down(self) -> SimulationState:
        """Reduce wanted level by 1 star (Pay 'n' Spray / Lay Low)."""
        if self.wanted_level > 0:
            self.wanted_level -= 1
            self.heat_points = self.wanted_level * 20
            self.player_health = min(100, self.player_health + 15)
            self.active_strategy = "Patrol" if self.wanted_level == 0 else "Containment"
            self.units = self._spawn_units(self.wanted_level, self.active_zone)
            if self.wanted_level == 0 and self.active_mission and self.active_mission.status == "Active":
                self.active_mission.status = "Completed"
                self.player_xp += self.active_mission.reward_xp
            self.radio_feed.insert(
                0, f"Dispatch: Visual lost. Wanted level reduced to {self.wanted_level}★."
            )
            self.radio_feed = self.radio_feed[:16]
            self._save_state()
        return self.get_state()

    def get_state(self) -> SimulationState:
        """Return a snapshot of the current simulation state."""
        return SimulationState(
            wanted_level=self.wanted_level,
            heat_points=self.heat_points,
            player_status=self._player_status_label(),
            player_health=self.player_health,
            player_xp=self.player_xp,
            active_strategy=self.active_strategy,
            active_zone=self.active_zone,
            ai_provider=settings.active_provider,
            zones=list(ZONES.values()),
            units=self.units,
            active_mission=self.active_mission,
            incidents=self.incidents,
            radio_feed=self.radio_feed,
        )


simulator = ViceCitySimulator()

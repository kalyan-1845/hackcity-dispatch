"""AI incident classifier and tactical response generator with retries and fallback."""

import json
import logging
import re
from typing import Any
import httpx

from app.config import settings

logger = logging.getLogger(__name__)

VALID_STRATEGIES = {"Patrol", "Pursuit", "Containment", "Roadblock", "SWAT Strike", "Negotiation"}


def _build_prompt(action: str, zone_name: str, wanted_level: int, history_summary: str) -> str:
    """Build a structured prompt for the Vice City AI Police Dispatcher."""
    return (
        "You are VCPD-AI, the tactical police dispatch AI for Vice City (GTA-inspired fictional game).\n"
        f"Current Wanted Level: {wanted_level}/5\n"
        f"District: {zone_name}\n"
        f"Recent Player History: {history_summary}\n"
        f"New Player Action: {action}\n\n"
        "Respond ONLY with valid JSON matching these exact keys:\n"
        "{\n"
        '  "crime_category": "short label e.g. Grand Theft Auto, Armed Heist, Reckless Driving, Hacking",\n'
        '  "severity_score": <integer 1 to 5>,\n'
        '  "wanted_delta": <integer -1 to 2>,\n'
        '  "strategy": "<one of: Patrol, Pursuit, Containment, Roadblock, SWAT Strike, Negotiation>",\n'
        '  "ai_reasoning": "<1 concise sentence explaining why VCPD-AI chose this severity and strategy>",\n'
        '  "police_response": "<1-2 crisp sentences describing how VCPD responds>",\n'
        '  "radio_chatter": ["<Dispatch line>", "<Unit response line>"],\n'
        '  "dynamic_event": "<random city complication e.g. Drawbridge raised, Neon blackout, News chopper>",\n'
        '  "consequence": "<gameplay consequence e.g. +20 Heat, Tire spike strip deployed>",\n'
        '  "mission_title": "<short dynamic escape/counter-op mission title>",\n'
        '  "mission_objective": "<short 1-sentence objective for the player>",\n'
        '  "mission_choices": ["<High-risk bold tactical choice>", "<Stealth/evasion tactical choice>"]\n'
        "}"
    )


def _extract_json(raw_text: str) -> dict[str, Any]:
    """Parse JSON from an LLM response, stripping markdown fences if present."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.MULTILINE)
    return json.loads(cleaned)


def _normalize_ai_payload(data: dict[str, Any], provider: str) -> dict[str, Any]:
    """Validate and clamp AI output fields to safe simulation bounds."""
    severity = max(1, min(5, int(data.get("severity_score", 2))))
    delta = max(-1, min(2, int(data.get("wanted_delta", 1))))
    strategy = str(data.get("strategy", "Pursuit"))
    if strategy not in VALID_STRATEGIES:
        strategy = "Pursuit"
    chatter = data.get("radio_chatter") or ["Dispatch: All units, suspect spotted."]
    if not isinstance(chatter, list):
        chatter = [str(chatter)]
    choices = data.get("mission_choices") or ["Outrun Pursuit", "Slip into Alley"]
    if not isinstance(choices, list) or len(choices) < 2:
        choices = ["Outrun Pursuit", "Slip into Alley"]
    return {
        "crime_category": str(data.get("crime_category", "Street Offense"))[:60],
        "severity_score": severity,
        "wanted_delta": delta,
        "strategy": strategy,
        "ai_reasoning": str(data.get("ai_reasoning", "Classified based on threat level and district risk."))[:180],
        "police_response": str(data.get("police_response", "Units converging on sector."))[:240],
        "radio_chatter": [str(line)[:160] for line in chatter[:3]],
        "dynamic_event": str(data.get("dynamic_event", "Traffic cameras locked onto suspect."))[:160],
        "consequence": str(data.get("consequence", "Heat increased; nearby patrol alerted."))[:160],
        "mission_title": str(data.get("mission_title", "Break the Perimeter"))[:60],
        "mission_objective": str(data.get("mission_objective", "Evade VCPD radar for 60 seconds."))[:160],
        "mission_choices": [str(c)[:50] for c in choices[:2]],
        "provider_used": provider,
    }


async def _call_gemini(prompt: str) -> dict[str, Any]:
    """Call Google Gemini REST API with JSON response mode."""
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7},
    }
    async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return _normalize_ai_payload(_extract_json(text), f"gemini:{settings.gemini_model}")


async def _call_groq(prompt: str) -> dict[str, Any]:
    """Call Groq OpenAI-compatible chat completions API."""
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.groq_api_key}", "Content-Type": "application/json"}
    payload = {
        "model": settings.groq_model,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
    }
    async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        return _normalize_ai_payload(_extract_json(text), f"groq:{settings.groq_model}")


def _tactical_fallback(action: str, zone_name: str, wanted_level: int) -> dict[str, Any]:
    """Deterministic, context-aware fallback when no LLM key is set or APIs fail."""
    lower = action.lower()
    if any(w in lower for w in ("heist", "bank", "vault", "explosive", "rpg", "tank", "chopper")):
        severity, delta, cat = 5, 2, "High-Threat Armed Heist"
        strategy = "SWAT Strike"
        reason = f"Heavy weaponry/high-value target in {zone_name} triggers immediate SWAT & Air-1 protocol."
        event = f"Emergency lockdown in {zone_name}; Air-1 thermal chopper launched."
        mission = ("Ghost the Grid", "Escape the 5-star containment ring before SWAT breaches.")
        choices = ["Ram Blockade Full Speed", "Dive into Underground Tunnel"]
    elif any(w in lower for w in ("hack", "bribe", "surrender", "negotiate", "pay", "hide")):
        severity, delta, cat = 2, -1 if wanted_level > 1 else 0, "Counter-Measure / Evasion"
        strategy = "Negotiation" if "surrender" in lower or "negotiate" in lower else "Containment"
        reason = "Non-lethal evasion or cyber interference shifts VCPD to containment/trace mode."
        event = "VCPD cyber-unit attempting to trace spoofed signal."
        mission = ("Signal Jammer", "Clear your heat signature at a Vice City safehouse.")
        choices = ["Spoof Police Comms", "Slip into Neon Safehouse"]
    elif any(w in lower for w in ("steal", "car", "hijack", "shoot", "rob", "smash")):
        severity, delta, cat = 3, 1, "Grand Theft & Felony Assault"
        strategy = "Roadblock" if wanted_level >= 2 else "Pursuit"
        reason = f"Repeat vehicle/felony activity at {wanted_level}★ requires {strategy} interception."
        event = f"Spike strips deployed along {zone_name} avenue."
        mission = ("Neon Getaway", "Outrun Interceptor units and cross into another district.")
        choices = ["Boost Across Causeway", "Swap Cars in Alley"]
    else:
        severity, delta, cat = 1, 1, "Reckless Street Disturbance"
        strategy = "Patrol" if wanted_level == 0 else "Pursuit"
        reason = f"Low-severity street infraction in {zone_name} warrants local patrol response."
        event = f"Civilian 911 calls spiking near {zone_name}."
        mission = ("Heat Check", "Lay low until patrol sweep moves out of the block.")
        choices = ["Speed Through Side Streets", "Park & Blend In"]

    next_stars = max(0, min(5, wanted_level + delta))
    return {
        "crime_category": cat,
        "severity_score": severity,
        "wanted_delta": delta,
        "strategy": strategy,
        "ai_reasoning": reason,
        "police_response": (
            f"VCPD escalated to {next_stars}★ {strategy} in {zone_name} following '{action}'."
        ),
        "radio_chatter": [
            f"Dispatch: Code {severity * 100} in {zone_name} — {cat}. Execute {strategy}!",
            f"Unit-04: Copy Dispatch, moving to intercept suspect in {zone_name}.",
        ],
        "dynamic_event": event,
        "consequence": f"Wanted level shifted to {next_stars}★; {strategy} units active.",
        "mission_title": mission[0],
        "mission_objective": mission[1],
        "mission_choices": choices,
        "provider_used": "tactical-fallback",
    }


async def analyze_player_action(
    action: str, zone_name: str, wanted_level: int, history_summary: str
) -> dict[str, Any]:
    """Classify a player action using configured LLMs with retries and fallback."""
    prompt = _build_prompt(action, zone_name, wanted_level, history_summary)
    providers = []
    if settings.gemini_api_key:
        providers.append(("gemini", _call_gemini))
    if settings.groq_api_key:
        providers.append(("groq", _call_groq))

    for name, fn in providers:
        for attempt in range(1, settings.llm_max_retries + 1):
            try:
                return await fn(prompt)
            except Exception as exc:
                logger.warning("LLM %s attempt %d failed: %s", name, attempt, exc)

    return _tactical_fallback(action, zone_name, wanted_level)

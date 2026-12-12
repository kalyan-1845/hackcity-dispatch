const stateRefs = {
  stars: document.querySelectorAll(".star"),
  playerStatus: document.getElementById("playerStatus"),
  aiProviderBadge: document.getElementById("aiProviderBadge"),
  healthVal: document.getElementById("healthVal"),
  heatVal: document.getElementById("heatVal"),
  heatBarFill: document.getElementById("heatBarFill"),
  strategyVal: document.getElementById("strategyVal"),
  xpVal: document.getElementById("xpVal"),
  zoneSelect: document.getElementById("zoneSelect"),
  activeZoneLabel: document.getElementById("activeZoneLabel"),
  actionForm: document.getElementById("actionForm"),
  actionInput: document.getElementById("actionInput"),
  submitBtn: document.getElementById("submitBtn"),
  spinner: document.getElementById("spinner"),
  missionTitle: document.getElementById("missionTitle"),
  missionObjective: document.getElementById("missionObjective"),
  missionChoices: document.getElementById("missionChoices"),
  choiceBtn0: document.getElementById("choiceBtn0"),
  choiceBtn1: document.getElementById("choiceBtn1"),
  mapZonesLayer: document.getElementById("mapZonesLayer"),
  mapUnitsLayer: document.getElementById("mapUnitsLayer"),
  vectorsSvg: document.getElementById("vectorsSvg"),
  incidentPulse: document.getElementById("incidentPulse"),
  unitCountLabel: document.getElementById("unitCountLabel"),
  radioFeed: document.getElementById("radioFeed"),
  incidentList: document.getElementById("incidentList"),
  ttsToggleBtn: document.getElementById("ttsToggleBtn"),
  cooldownBtn: document.getElementById("cooldownBtn"),
  resetBtn: document.getElementById("resetBtn"),
  voiceBtn: document.getElementById("voiceBtn"),
  autoDemoBtn: document.getElementById("autoDemoBtn"),
  flowBtn: document.getElementById("flowBtn"),
  flowModal: document.getElementById("flowModal"),
  closeFlowBtn: document.getElementById("closeFlowBtn"),
  chopperSpotlight: document.getElementById("chopperSpotlight"),
};

let ttsEnabled = false;
let lastSpokenLine = "";
let previousWanted = 0;
let currentUnits = [];
let currentTargetZone = null;
let currentWantedLevel = 0;

function setLoading(isLoading) {
  stateRefs.submitBtn.disabled = isLoading;
  stateRefs.spinner.classList.toggle("hidden", !isLoading);
}

function playSirenChirp() {
  if (!ttsEnabled) return;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;
  try {
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(660, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(980, ctx.currentTime + 0.16);
    gain.gain.setValueAtTime(0.06, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.22);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.22);
  } catch (_) {}
}

function speakRadio(line) {
  if (!ttsEnabled || !("speechSynthesis" in window) || !line || line === lastSpokenLine) return;
  lastSpokenLine = line;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(line.replace(/\[.*?\]\s*/, ""));
  utter.rate = 1.06;
  window.speechSynthesis.speak(utter);
}

function renderState(data) {
  if (data.wanted_level > previousWanted) playSirenChirp();
  previousWanted = data.wanted_level;

  stateRefs.stars.forEach((star) => {
    const level = Number(star.dataset.star);
    star.classList.toggle("active", level <= data.wanted_level);
    star.classList.toggle("flash", data.wanted_level >= 4 && level <= data.wanted_level);
  });

  stateRefs.playerStatus.textContent = data.player_status;
  stateRefs.aiProviderBadge.textContent = `AI: ${data.ai_provider}`;
  stateRefs.healthVal.textContent = `${data.player_health}%`;
  stateRefs.heatVal.textContent = `${data.heat_points}%`;
  stateRefs.heatBarFill.style.width = `${data.heat_points}%`;
  stateRefs.strategyVal.textContent = data.active_strategy;
  stateRefs.xpVal.textContent = data.player_xp;

  if (stateRefs.zoneSelect.options.length === 0) {
    data.zones.forEach((z) => {
      const opt = document.createElement("option");
      opt.value = z.id;
      opt.textContent = `${z.name} (${z.risk_level})`;
      stateRefs.zoneSelect.appendChild(opt);
    });
  }
  stateRefs.zoneSelect.value = data.active_zone;
  const activeZoneObj = data.zones.find((z) => z.id === data.active_zone);
  stateRefs.activeZoneLabel.textContent = `Zone: ${activeZoneObj ? activeZoneObj.name : data.active_zone}`;

  if (data.active_mission) {
    stateRefs.missionTitle.textContent = `${data.active_mission.title} (${data.active_mission.status})`;
    stateRefs.missionObjective.textContent = `${data.active_mission.objective} (+${data.active_mission.reward_xp} XP)`;
    const showChoices = data.active_mission.status === "Active" && data.active_mission.choices?.length >= 2;
    stateRefs.missionChoices.classList.toggle("hidden", !showChoices);
    if (showChoices) {
      stateRefs.choiceBtn0.textContent = `⚡ ${data.active_mission.choices[0]}`;
      stateRefs.choiceBtn1.textContent = `🕶 ${data.active_mission.choices[1]}`;
    }
  } else {
    stateRefs.missionTitle.textContent = "No Active Pursuit";
    stateRefs.missionObjective.textContent = "Trigger an action to generate a dynamic escape or counter-op challenge.";
    stateRefs.missionChoices.classList.add("hidden");
  }

  stateRefs.mapZonesLayer.innerHTML = "";
  data.zones.forEach((z) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `zone-node ${z.id === data.active_zone ? "active" : ""}`;
    btn.style.left = `${z.x}%`;
    btn.style.top = `${z.y}%`;
    btn.textContent = z.name;
    btn.onclick = () => { stateRefs.zoneSelect.value = z.id; };
    stateRefs.mapZonesLayer.appendChild(btn);
  });

  if (activeZoneObj && data.wanted_level > 0) {
    stateRefs.incidentPulse.style.left = `${activeZoneObj.x}%`;
    stateRefs.incidentPulse.style.top = `${activeZoneObj.y}%`;
    stateRefs.incidentPulse.classList.remove("hidden");
  } else {
    stateRefs.incidentPulse.classList.add("hidden");
  }

  if (activeZoneObj && data.wanted_level >= 4) {
    stateRefs.chopperSpotlight.style.left = `${activeZoneObj.x}%`;
    stateRefs.chopperSpotlight.style.top = `${activeZoneObj.y}%`;
    stateRefs.chopperSpotlight.classList.remove("hidden");
  } else {
    stateRefs.chopperSpotlight.classList.add("hidden");
  }

  currentUnits = data.units.map((u) => ({ ...u }));
  currentTargetZone = activeZoneObj || null;
  currentWantedLevel = data.wanted_level;
  renderUnitsLayer();
  stateRefs.unitCountLabel.textContent = `${data.units.length} Unit(s) Active`;

  stateRefs.radioFeed.innerHTML = "";
  data.radio_feed.forEach((line) => {
    const li = document.createElement("li");
    li.textContent = line;
    stateRefs.radioFeed.appendChild(li);
  });
  if (data.radio_feed.length > 0 && data.incidents.length > 0) speakRadio(data.radio_feed[0]);

  if (data.incidents.length === 0) {
    stateRefs.incidentList.innerHTML = '<div class="empty-state">No incidents yet. Execute a player action to test VCPD-AI.</div>';
  } else {
    stateRefs.incidentList.innerHTML = data.incidents.map((inc) => `
      <div class="incident-item">
        <div class="incident-top">
          <span>${inc.crime_category} (${inc.new_wanted_level}★)</span>
          <span>${inc.strategy}</span>
        </div>
        <div><strong>Action:</strong> ${inc.player_action} (${inc.zone_name})</div>
        <div><strong>VCPD:</strong> ${inc.police_response}</div>
        <div class="incident-reason">🧠 AI Reasoning: ${inc.ai_reasoning}</div>
        <div class="incident-event">⚡ ${inc.dynamic_event} | ${inc.consequence}</div>
      </div>
    `).join("");
  }
}

async function apiCall(url, method = "GET", body = null) {
  const options = { method, headers: { "Content-Type": "application/json" } };
  if (body) options.body = JSON.stringify(body);
  const res = await fetch(url, options);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function executeAction(actionText) {
  if (!actionText.trim()) return;
  setLoading(true);
  try {
    const data = await apiCall("/api/action", "POST", {
      action: actionText.trim(),
      zone_id: stateRefs.zoneSelect.value || "ocean_beach",
    });
    renderState(data);
    stateRefs.actionInput.value = "";
  } catch (err) {
    alert(`Failed to execute action: ${err.message}`);
  } finally {
    setLoading(false);
  }
}

stateRefs.actionForm.addEventListener("submit", (e) => {
  e.preventDefault();
  executeAction(stateRefs.actionInput.value);
});

document.querySelectorAll(".quick-btn").forEach((btn) => {
  btn.addEventListener("click", () => executeAction(btn.dataset.action));
});

stateRefs.choiceBtn0.addEventListener("click", async () => {
  renderState(await apiCall("/api/mission/resolve", "POST", { choice_index: 0 }));
});
stateRefs.choiceBtn1.addEventListener("click", async () => {
  renderState(await apiCall("/api/mission/resolve", "POST", { choice_index: 1 }));
});

stateRefs.cooldownBtn.addEventListener("click", async () => {
  renderState(await apiCall("/api/cooldown", "POST"));
});

stateRefs.resetBtn.addEventListener("click", async () => {
  previousWanted = 0;
  renderState(await apiCall("/api/reset", "POST"));
});

stateRefs.ttsToggleBtn.addEventListener("click", () => {
  ttsEnabled = !ttsEnabled;
  stateRefs.ttsToggleBtn.textContent = `🔊 Radio Voice: ${ttsEnabled ? "ON" : "OFF"}`;
  if (!ttsEnabled && "speechSynthesis" in window) window.speechSynthesis.cancel();
});

stateRefs.voiceBtn.addEventListener("click", () => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    alert("Voice input requires Chrome or Edge browser.");
    return;
  }
  const recognition = new SpeechRecognition();
  recognition.lang = "en-US";
  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    stateRefs.actionInput.value = transcript;
    executeAction(transcript);
  };
  recognition.start();
});

function renderUnitsLayer() {
  stateRefs.vectorsSvg.innerHTML = "";
  stateRefs.mapUnitsLayer.innerHTML = "";
  currentUnits.forEach((u) => {
    const tag = document.createElement("div");
    const isHeavy = u.unit_type === "SWAT Van" || u.unit_type === "Air-1 Chopper";
    tag.className = `unit-marker ${isHeavy ? "heavy" : ""}`;
    tag.style.left = `${u.x}%`;
    tag.style.top = `${u.y}%`;
    tag.textContent = u.callsign;
    tag.title = `${u.unit_type} — ${u.status}`;
    stateRefs.mapUnitsLayer.appendChild(tag);

    if (currentTargetZone && currentWantedLevel > 0) {
      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("x1", String(u.x));
      line.setAttribute("y1", String(u.y));
      line.setAttribute("x2", String(currentTargetZone.x));
      line.setAttribute("y2", String(currentTargetZone.y));
      line.setAttribute("class", "pursuit-line");
      stateRefs.vectorsSvg.appendChild(line);
    }
  });
}

setInterval(() => {
  if (!currentTargetZone || currentWantedLevel === 0 || currentUnits.length === 0) return;
  currentUnits = currentUnits.map((u, idx) => {
    const angle = Date.now() / 1600 + idx * 1.3;
    const radius = u.unit_type === "Air-1 Chopper" ? 8 : 14;
    return {
      ...u,
      x: Math.max(10, Math.min(90, currentTargetZone.x + Math.cos(angle) * radius)),
      y: Math.max(10, Math.min(90, currentTargetZone.y + Math.sin(angle) * radius)),
    };
  });
  renderUnitsLayer();
}, 900);

stateRefs.flowBtn.addEventListener("click", () => stateRefs.flowModal.classList.remove("hidden"));
stateRefs.closeFlowBtn.addEventListener("click", () => stateRefs.flowModal.classList.add("hidden"));
stateRefs.flowModal.addEventListener("click", (e) => {
  if (e.target === stateRefs.flowModal) stateRefs.flowModal.classList.add("hidden");
});

stateRefs.autoDemoBtn.addEventListener("click", async () => {
  stateRefs.autoDemoBtn.disabled = true;
  const demoSteps = [
    { zone: "ocean_beach", action: "Speed through red light in a stolen sports car" },
    { zone: "starfish_island", action: "Hijack a luxury convertible near the boulevard" },
    { zone: "downtown", action: "Rob the Neon Vault Bank with an armed crew" },
  ];
  try {
    previousWanted = 0;
    renderState(await apiCall("/api/reset", "POST"));
    for (const step of demoSteps) {
      stateRefs.zoneSelect.value = step.zone;
      await executeAction(step.action);
      await new Promise((r) => setTimeout(r, 1800));
    }
  } finally {
    stateRefs.autoDemoBtn.disabled = false;
  }
});

apiCall("/api/state").then(renderState).catch((err) => console.error(err));

(() => {
  const dataNode = document.getElementById("interactive-data");
  if (!dataNode) return;

  let payload = {};
  try {
    payload = JSON.parse(dataNode.textContent || "{}");
  } catch {
    return;
  }

  const state = {
    currentStep: 1,
    playing: false,
    timer: null,
    filterCharacter: "",
    panelCharacter: "",
  };

  const dom = {
    cards: Array.from(document.querySelectorAll(".step-card")),
    slider: document.getElementById("playback-step"),
    playToggle: document.getElementById("playback-toggle"),
    indicator: document.getElementById("playback-indicator"),
    sceneMeta: document.getElementById("playback-scene"),
    worldMeta: document.getElementById("playback-world"),
    clearFilter: document.getElementById("filter-clear"),
    panel: document.getElementById("character-panel"),
    backdrop: document.getElementById("character-backdrop"),
    panelClose: document.getElementById("char-close"),
    panelName: document.getElementById("char-name"),
    panelKind: document.getElementById("char-kind"),
    panelSummary: document.getElementById("char-summary"),
    panelFacts: document.getElementById("char-facts"),
    panelMentions: document.getElementById("char-mentions"),
    panelDiff: document.getElementById("char-diff"),
    panelGallery: document.getElementById("char-gallery"),
    panelAvatar: document.getElementById("char-avatar"),
    panelMonogram: document.getElementById("char-monogram"),
    panelFocus: document.getElementById("char-focus-filter"),
    filterChips: Array.from(document.querySelectorAll("[data-filter-character]")),
  };

  const steps = Array.isArray(payload.steps) ? payload.steps : [];
  const characters = (payload.characters && payload.characters.by_name) || {};
  const entities = (payload.entities && payload.entities.by_id) || {};
  const totalSteps = Math.max(1, dom.cards.length || Number(payload.total_steps) || 1);
  state.currentStep = totalSteps;

  const clampStep = (value) => {
    const n = Number(value) || 1;
    return Math.max(1, Math.min(totalSteps, n));
  };

  const toLabel = (key) => String(key || "").replace(/_/g, " ");
  const initials = (name) =>
    String(name || "")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("") || "?";

  const hasToken = (tokenString, value) =>
    String(tokenString || "").includes(`|${value}|`);

  const stepData = (step) => {
    const idx = step - 1;
    return idx >= 0 && idx < steps.length ? steps[idx] : { scene: "-", world: "-" };
  };

  const updateFilterChips = () => {
    dom.filterChips.forEach((chip) => {
      const name = chip.getAttribute("data-filter-character") || "";
      chip.classList.toggle("active", !!state.filterCharacter && state.filterCharacter === name);
    });
  };

  const refreshPlaybackMeta = () => {
    const current = stepData(state.currentStep);
    const suffix = state.filterCharacter ? ` | Filter: ${state.filterCharacter}` : "";
    if (dom.indicator) dom.indicator.textContent = `Step ${state.currentStep} / ${totalSteps}${suffix}`;
    if (dom.sceneMeta) dom.sceneMeta.textContent = `Now: ${current.scene || "-"}`;
    if (dom.worldMeta) dom.worldMeta.textContent = `Context: ${current.world || "-"}`;
  };

  const applyCardVisibility = () => {
    let activeCard = null;
    dom.cards.forEach((card) => {
      const step = Number(card.getAttribute("data-step") || 0);
      const beforeStep = step <= state.currentStep;
      const passFilter =
        !state.filterCharacter ||
        hasToken(card.getAttribute("data-characters") || "", state.filterCharacter);
      const hiddenByStep = !beforeStep;
      const hiddenByFilter = beforeStep && !passFilter;

      card.classList.toggle("step-hidden", hiddenByStep);
      card.classList.toggle("card-filter-hidden", hiddenByFilter);
      card.classList.remove("step-active");

      if (!hiddenByStep && !hiddenByFilter && step <= state.currentStep) {
        activeCard = card;
      }
    });
    if (activeCard) activeCard.classList.add("step-active");
  };

  const setStep = (step) => {
    state.currentStep = clampStep(step);
    if (dom.slider) dom.slider.value = String(state.currentStep);
    applyCardVisibility();
    refreshPlaybackMeta();
  };

  const jumpToStep = (step, smooth = true) => {
    const target = clampStep(step);
    setStep(target);
    const card = document.getElementById(`step-${target}`);
    if (!card) return;
    card.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "center" });
    card.classList.add("step-flash");
    window.setTimeout(() => card.classList.remove("step-flash"), 700);
  };

  const stopPlayback = () => {
    if (state.timer) {
      window.clearInterval(state.timer);
      state.timer = null;
    }
    state.playing = false;
    if (dom.playToggle) dom.playToggle.textContent = "Play";
  };

  const startPlayback = () => {
    stopPlayback();
    state.playing = true;
    if (dom.playToggle) dom.playToggle.textContent = "Pause";
    state.timer = window.setInterval(() => {
      if (state.currentStep >= totalSteps) {
        stopPlayback();
        return;
      }
      setStep(state.currentStep + 1);
      jumpToStep(state.currentStep, true);
    }, 1700);
  };

  const setCharacterFilter = (name) => {
    if (state.filterCharacter === name) {
      state.filterCharacter = "";
    } else {
      state.filterCharacter = name;
    }
    updateFilterChips();
    applyCardVisibility();
    refreshPlaybackMeta();
  };

  const clearCharacterFilter = () => {
    state.filterCharacter = "";
    updateFilterChips();
    applyCardVisibility();
    refreshPlaybackMeta();
  };

  const openPanel = () => {
    if (!dom.panel || !dom.backdrop) return;
    dom.panel.classList.add("open");
    dom.panel.setAttribute("aria-hidden", "false");
    dom.backdrop.classList.add("open");
    dom.backdrop.setAttribute("aria-hidden", "false");
  };

  const closePanel = () => {
    if (!dom.panel || !dom.backdrop) return;
    dom.panel.classList.remove("open");
    dom.panel.setAttribute("aria-hidden", "true");
    dom.backdrop.classList.remove("open");
    dom.backdrop.setAttribute("aria-hidden", "true");
    state.panelCharacter = "";
  };

  const renderFacts = (facts) => {
    if (!dom.panelFacts) return;
    dom.panelFacts.innerHTML = "";
    const entries = Object.entries(facts || {});
    if (!entries.length) {
      const dt = document.createElement("dt");
      dt.textContent = "status";
      const dd = document.createElement("dd");
      dd.textContent = "No facts recorded.";
      dom.panelFacts.append(dt, dd);
      return;
    }
    entries.slice(0, 10).forEach(([key, value]) => {
      const dt = document.createElement("dt");
      dt.textContent = toLabel(key);
      const dd = document.createElement("dd");
      dd.textContent = String(value);
      dom.panelFacts.append(dt, dd);
    });
  };

  const renderMentions = (mentions) => {
    if (!dom.panelMentions) return;
    dom.panelMentions.innerHTML = "";
    if (!Array.isArray(mentions) || !mentions.length) {
      const li = document.createElement("li");
      li.textContent = "No mentions captured.";
      dom.panelMentions.appendChild(li);
      return;
    }
    mentions.slice(0, 16).forEach((entry) => {
      const li = document.createElement("li");
      const jump = document.createElement("button");
      jump.type = "button";
      jump.className = "jump-link";
      jump.setAttribute("data-jump-step", String(entry.step || 1));
      jump.textContent = `Step ${entry.step || 1}`;
      li.appendChild(jump);
      li.append(document.createTextNode(` ${entry.snippet || ""}`));
      dom.panelMentions.appendChild(li);
    });
  };

  const renderHistory = (history) => {
    if (!dom.panelDiff) return;
    dom.panelDiff.innerHTML = "";
    if (!Array.isArray(history) || !history.length) {
      const li = document.createElement("li");
      li.textContent = "No explicit changes captured.";
      dom.panelDiff.appendChild(li);
      return;
    }
    history.slice(0, 20).forEach((entry) => {
      const li = document.createElement("li");
      const jump = document.createElement("button");
      jump.type = "button";
      jump.className = "jump-link";
      jump.setAttribute("data-jump-step", String(entry.step || 1));
      jump.textContent = `Step ${entry.step || 1}`;
      li.appendChild(jump);
      const changes = Array.isArray(entry.changes) ? entry.changes.join(" | ") : "";
      li.append(document.createTextNode(` ${changes || "change recorded"}`));
      dom.panelDiff.appendChild(li);
    });
  };

  const renderGallery = (images) => {
    if (!dom.panelGallery) return;
    dom.panelGallery.innerHTML = "";
    const items = Array.isArray(images) ? images : [];
    items.slice(0, 6).forEach((image) => {
      if (!image || !image.url) return;
      const img = document.createElement("img");
      img.src = image.url;
      img.alt = `Step ${image.step || "-"} ${(image.reason || "").trim()}`.trim();
      img.loading = "lazy";
      dom.panelGallery.appendChild(img);
    });
    if (!dom.panelGallery.childElementCount) {
      const note = document.createElement("p");
      note.className = "muted";
      note.textContent = "No related generated images.";
      dom.panelGallery.appendChild(note);
    }
  };

  const renderAvatar = (name, avatarUrl, images) => {
    const fallback = (Array.isArray(images) && images[0] && images[0].url) || "";
    const resolved = avatarUrl || fallback;
    if (!dom.panelAvatar || !dom.panelMonogram) return;
    if (resolved) {
      dom.panelAvatar.src = resolved;
      dom.panelAvatar.hidden = false;
      dom.panelMonogram.hidden = true;
    } else {
      dom.panelAvatar.hidden = true;
      dom.panelMonogram.hidden = false;
      dom.panelMonogram.textContent = initials(name);
    }
  };

  const openCharacter = (name) => {
    const info = characters[name];
    if (!info) return;
    state.panelCharacter = name;
    if (dom.panelName) dom.panelName.textContent = info.name || name;
    if (dom.panelKind) dom.panelKind.textContent = "Character";
    const facts = info.facts || {};
    const summary = facts.role || facts.thoughts || facts.details || "No detailed profile yet.";
    if (dom.panelSummary) dom.panelSummary.textContent = summary;
    renderFacts(facts);
    renderMentions(info.mentions || []);
    renderHistory(info.history || []);
    renderGallery(info.images || []);
    renderAvatar(name, info.avatar_url || "", info.images || []);
    if (dom.panelFocus) {
      dom.panelFocus.hidden = false;
      dom.panelFocus.textContent =
        state.filterCharacter === name ? "Show all characters" : "Show only this character";
    }
    openPanel();
  };

  const openEntity = (entityId) => {
    const info = entities[entityId];
    if (!info) return;
    state.panelCharacter = "";
    if (dom.panelName) dom.panelName.textContent = info.name || entityId;
    if (dom.panelKind) dom.panelKind.textContent = `Glossary | ${info.kind || "entity"}`;
    if (dom.panelSummary) dom.panelSummary.textContent = info.description || "No description.";
    renderFacts(info.facts || {});
    renderMentions(info.mentions || []);
    renderHistory(info.history || []);
    renderGallery(info.images || []);
    renderAvatar(info.name || entityId, "", info.images || []);
    if (dom.panelFocus) dom.panelFocus.hidden = true;
    openPanel();
  };

  dom.slider?.addEventListener("input", (event) => {
    setStep(event.target.value);
    stopPlayback();
  });

  dom.playToggle?.addEventListener("click", () => {
    if (state.playing) stopPlayback();
    else startPlayback();
  });

  dom.clearFilter?.addEventListener("click", () => clearCharacterFilter());
  dom.panelClose?.addEventListener("click", () => closePanel());
  dom.backdrop?.addEventListener("click", () => closePanel());
  dom.panelFocus?.addEventListener("click", () => {
    if (!state.panelCharacter) return;
    setCharacterFilter(state.panelCharacter);
    openCharacter(state.panelCharacter);
  });

  document.addEventListener("click", (event) => {
    const jump = event.target.closest("[data-jump-step]");
    if (jump) {
      const step = jump.getAttribute("data-jump-step") || "1";
      jumpToStep(step, true);
      return;
    }

    const filterChip = event.target.closest("[data-filter-character]");
    if (filterChip) {
      const name = filterChip.getAttribute("data-filter-character") || "";
      if (name) setCharacterFilter(name);
      return;
    }

    const characterTrigger = event.target.closest("[data-character]");
    if (characterTrigger) {
      const name = characterTrigger.getAttribute("data-character") || "";
      if (name) openCharacter(name);
      return;
    }

    const entityTrigger = event.target.closest("[data-entity]");
    if (entityTrigger) {
      const entityId = entityTrigger.getAttribute("data-entity") || "";
      if (entityId) openEntity(entityId);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closePanel();
      return;
    }
    if (event.key === "ArrowRight") {
      setStep(state.currentStep + 1);
      return;
    }
    if (event.key === "ArrowLeft") {
      setStep(state.currentStep - 1);
    }
  });

  setStep(totalSteps);
  updateFilterChips();
})();

const toggle = document.querySelector("#menu-button");
if (toggle) {
  const menu = document.querySelector("#main-navigation");
  const mobile = window.matchMedia("(max-width: 900px)");
  function showMenu(open) {
    menu.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
  }
  function resizeMenu() {
    toggle.hidden = !mobile.matches;
    showMenu(!mobile.matches);
  }
  toggle.addEventListener("click", () => showMenu(menu.hidden));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && mobile.matches && !menu.hidden) {
      showMenu(false);
      toggle.focus();
    }
  });
  mobile.addEventListener("change", resizeMenu);
  resizeMenu();
}
const soundToggle = document.querySelector("#alert-sound-toggle");
const soundVolume = document.querySelector("#alert-sound-volume");
const soundStatus = document.querySelector("#sound-status");
const enableSoundsButton = document.querySelector("#enable-alert-sounds");
const testSoundButton = document.querySelector("#test-alert-sound");
const muteSoundButton = document.querySelector("#mute-current-alert");
let soundsEnabled = localStorage.getItem("schoolaid-alert-sounds") === "on";
let audioContext;
let activeTones = new Set();
let latestAlertId = null;
let hasInitialAlertState = false;
if (soundToggle && soundVolume && soundStatus) {
  soundToggle.checked = soundsEnabled;
  const savedVolume = Number(localStorage.getItem("schoolaid-alert-volume"));
  if (Number.isFinite(savedVolume) && savedVolume >= 0 && savedVolume <= 1) {
    soundVolume.value = String(savedVolume);
  }
  soundStatus.textContent = soundsEnabled
    ? "Alert sounds are on. New alerts play once."
    : "Alert sounds are off.";
}
function getAudioContext() {
  const AudioContextConstructor = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextConstructor) return null;
  if (!audioContext) audioContext = new AudioContextConstructor();
  return audioContext;
}
function playTonePattern(kind) {
  const context = getAudioContext();
  if (!context) {
    if (soundStatus) soundStatus.textContent = "This browser does not support alert sounds.";
    return;
  }
  const patterns = {
    sos: [[880, 0], [880, 0.2], [1100, 0.4]],
    report: [[660, 0], [880, 0.24]],
    success: [[880, 0]],
    test: [[660, 0], [880, 0.24]],
  };
  const volume = Number(soundVolume?.value || 0.5);
  for (const [frequency, offset] of patterns[kind] || patterns.report) {
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    const start = context.currentTime + offset;
    oscillator.type = "sine";
    oscillator.frequency.setValueAtTime(frequency, start);
    gain.gain.setValueAtTime(0, start);
    gain.gain.linearRampToValueAtTime(volume * 0.16, start + 0.025);
    gain.gain.setValueAtTime(volume * 0.16, start + 0.11);
    gain.gain.linearRampToValueAtTime(0, start + 0.16);
    oscillator.connect(gain);
    gain.connect(context.destination);
    activeTones.add(oscillator);
    oscillator.addEventListener("ended", () => {
      activeTones.delete(oscillator);
      oscillator.disconnect();
      gain.disconnect();
    }, {once: true});
    oscillator.start(start);
    oscillator.stop(start + 0.17);
  }
}
function playAlertSound(kind, force = false) {
  if (!force && !soundsEnabled) return;
  const context = getAudioContext();
  if (!context) {
    if (soundStatus) soundStatus.textContent = "This browser does not support alert sounds.";
    return;
  }
  if (context.state === "suspended") {
    context.resume().then(() => playTonePattern(kind)).catch(() => {
      if (soundStatus) soundStatus.textContent = "Select Enable alert sounds to allow audio.";
    });
    return;
  }
  playTonePattern(kind);
}
if (enableSoundsButton && soundToggle && soundStatus) {
  enableSoundsButton.addEventListener("click", () => {
    const context = getAudioContext();
    if (!context) {
      soundStatus.textContent = "This browser does not support alert sounds.";
      return;
    }
    context.resume().then(() => {
      soundsEnabled = true;
      soundToggle.checked = true;
      localStorage.setItem("schoolaid-alert-sounds", "on");
      soundStatus.textContent = "Alert sounds are on. New alerts play once.";
    }).catch(() => {
      soundStatus.textContent = "Alert sounds could not be enabled. Check your browser settings.";
    });
  });
}
if (soundToggle && soundStatus) {
  soundToggle.addEventListener("change", () => {
    if (!soundToggle.checked) {
      soundsEnabled = false;
      localStorage.setItem("schoolaid-alert-sounds", "off");
      soundStatus.textContent = "Alert sounds are off.";
      return;
    }
    const context = getAudioContext();
    if (!context) {
      soundToggle.checked = false;
      soundStatus.textContent = "This browser does not support alert sounds.";
      return;
    }
    context.resume().then(() => {
      soundsEnabled = true;
      localStorage.setItem("schoolaid-alert-sounds", "on");
      soundStatus.textContent = "Alert sounds are on. New alerts play once.";
    }).catch(() => {
      soundToggle.checked = false;
      soundsEnabled = false;
      soundStatus.textContent = "Select Enable alert sounds to allow audio.";
    });
  });
}
if (soundVolume) {
  soundVolume.addEventListener("input", () => {
    localStorage.setItem("schoolaid-alert-volume", soundVolume.value);
  });
}
if (testSoundButton) {
  testSoundButton.addEventListener("click", () => {
    const context = getAudioContext();
    if (!context) {
      if (soundStatus) soundStatus.textContent = "This browser does not support alert sounds.";
      return;
    }
    context.resume().then(() => playTonePattern("test")).catch(() => {
      if (soundStatus) soundStatus.textContent = "Test sound could not be played. Check your browser settings.";
    });
  });
}
if (muteSoundButton) {
  muteSoundButton.addEventListener("click", () => {
    for (const tone of activeTones) tone.stop();
    activeTones.clear();
    if (soundStatus) soundStatus.textContent = "Current alert muted. New alerts can still sound.";
  });
}
if (document.querySelector("[data-submission-success]")) playAlertSound("success");
const dashboardDate = document.querySelector("[data-dashboard-date]");
if (dashboardDate) {
  const dateFormat = new Intl.DateTimeFormat("en-US", {
    timeZone: dashboardDate.dataset.dashboardDate,
    dateStyle: "full",
  });
  let dateTimer;
  function refreshDate() {
    clearTimeout(dateTimer);
    if (document.hidden) return;
    const now = Date.now();
    const today = dateFormat.format(now);
    if (dashboardDate.textContent !== today) dashboardDate.textContent = today;
    dateTimer = setTimeout(refreshDate, 60000 - (now % 60000));
  }
  document.addEventListener("visibilitychange", refreshDate);
  window.addEventListener("pageshow", refreshDate);
  refreshDate();
}
if (document.querySelector("[data-waiting-since]")) {
  function updateWaitingTimes() {
    for (const element of document.querySelectorAll("[data-waiting-since]")) {
      const submittedAt = Date.parse(element.dataset.waitingSince);
      if (!Number.isFinite(submittedAt)) continue;
      const minutes = Math.max(0, Math.floor((Date.now() - submittedAt) / 60000));
      if (minutes < 1) element.textContent = "less than a minute";
      else if (minutes < 60) element.textContent = `${minutes} minute${minutes === 1 ? "" : "s"}`;
      else {
        const hours = Math.floor(minutes / 60);
        const remainingMinutes = minutes % 60;
        element.textContent = `${hours} hour${hours === 1 ? "" : "s"}` +
          (remainingMinutes ? ` ${remainingMinutes} minute${remainingMinutes === 1 ? "" : "s"}` : "");
      }
    }
  }
  updateWaitingTimes();
  setInterval(updateWaitingTimes, 60000);
}
const submission = document.querySelector("#report-submission");
if (submission) {
  const confirmation = document.querySelector("#sos-confirmation-dialog");
  if (confirmation && confirmation.showModal) {
    let confirmed = false;
    submission.addEventListener("submit", event => {
      if (confirmed) return;
      event.preventDefault();
      confirmation.showModal();
    });
    document.querySelector("#confirm-sos-send").addEventListener("click", () => {
      confirmed = true;
      confirmation.close();
      submission.requestSubmit();
    });
    document.querySelector("#cancel-sos-send").addEventListener("click", () => confirmation.close());
  }
  const buttons = [...submission.querySelectorAll("button[type=submit]")];
  const labels = buttons.map(button => button.textContent);
  let submitting = false;
  submission.addEventListener("submit", event => {
    if (submitting) {
      event.preventDefault();
      return;
    }
    submitting = true;
    submission.setAttribute("aria-busy", "true");
    for (const button of buttons) {
      button.disabled = true;
      button.textContent = "Submitting...";
    }
  });
  window.addEventListener("pageshow", () => {
    submitting = false;
    submission.setAttribute("aria-busy", "false");
    buttons.forEach((button, i) => {
      button.disabled = false;
      button.textContent = labels[i];
    });
  });
}
const filters = document.querySelector("#report-search");
const filterToggle = document.querySelector("#filter-toggle");
if (filters && filterToggle) {
  const narrow = window.matchMedia("(max-width: 720px)");
  function showFilters(open) {
    filters.hidden = !open;
    filterToggle.setAttribute("aria-expanded", String(open));
  }
  function resizeFilters() {
    filterToggle.hidden = !narrow.matches;
    const active = filters.querySelector(".has-error") ||
      [...filters.querySelectorAll("select, input:not([type=hidden])")].some(field => field.value);
    showFilters(!narrow.matches || active);
  }
  filterToggle.addEventListener("click", () => showFilters(filters.hidden));
  narrow.addEventListener("change", resizeFilters);
  resizeFilters();
}
const locationData = document.querySelector("#location-data");
if (locationData) {
  const directory = JSON.parse(locationData.textContent);
  const building = document.querySelector("#id_building");
  const floor = document.querySelector("#id_floor");
  const room = document.querySelector("#id_room");
  const search = document.querySelector("#place-search");
  const places = document.querySelector("#places");
  const levels = document.querySelector("#levels");
  const rooms = document.querySelector("#rooms");
  const summary = document.querySelector("#selection");
  const fallback = document.querySelector("#picker-fallback");
  const optional = submission.hasAttribute("data-sos");
  function choice(grid, label, selected, choose) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.setAttribute("aria-pressed", String(selected));
    button.addEventListener("click", choose);
    grid.append(button);
  }
  function showSummary() {
    const place = directory[building.value];
    const level = floor.value === "named" ? "Floor unconfirmed" : floor.value && "Floor " + floor.value;
    summary.querySelector("span").textContent = place
      ? [place.name, level, room.value.trim()].filter(Boolean).join(" / ")
      : optional ? "Location not provided" : "Choose a building or campus area";
  }
  function showPlaces() {
    places.replaceChildren();
    const query = search.value.trim().toLowerCase();
    for (const option of building.options) {
      const id = option.value;
      const place = directory[id];
      if (!place) continue;
      if (place.name.toLowerCase().includes(query)) {
        choice(places, place.name, building.value === id, () => {
          building.value = optional && building.value === id ? "" : id;
          floor.value = room.value = search.value = "";
          render(places);
        });
      }
      if (!query) continue;
      for (const [key, list] of Object.entries(place.floors)) {
        for (const name of list) {
          if (!name.toLowerCase().includes(query)) continue;
          const label = [place.name, key && "Floor " + key, name].filter(Boolean).join(" / ");
          choice(places, label, building.value === id && floor.value === (key || "named") && room.value === name, () => {
            building.value = id;
            floor.value = key || "named";
            room.value = name;
            search.value = "";
            render(rooms);
          });
        }
      }
    }
    document.querySelector("#no-places").hidden = !!places.childElementCount;
  }
  function render(focusGroup) {
    const place = directory[building.value];
    const floors = place?.floors || {};
    const keys = Object.keys(floors);
    if (!floor.value && room.value && floors[""]?.includes(room.value)) floor.value = "named";
    if (!keys.includes(floor.value === "named" ? "" : floor.value)) floor.value = "";
    const list = floor.value ? floors[floor.value === "named" ? "" : floor.value] : null;
    if (!list || (list.length && !list.includes(room.value))) room.value = "";
    showPlaces();
    levels.hidden = !keys.length;
    const floorGrid = levels.querySelector(".picker-grid");
    floorGrid.replaceChildren();
    for (const key of keys) {
      const value = key || "named";
      choice(floorGrid, key ? "Floor " + key : "Named rooms (floor unconfirmed)", floor.value === value, () => {
        floor.value = optional && floor.value === value ? "" : value;
        room.value = search.value = "";
        render(levels);
      });
    }
    rooms.hidden = !list?.length;
    const roomGrid = rooms.querySelector(".picker-grid");
    roomGrid.replaceChildren();
    for (const name of list || []) {
      choice(roomGrid, name, room.value === name, () => {
        room.value = optional && room.value === name ? "" : name;
        search.value = "";
        render(rooms);
      });
    }
    const manual = list?.length === 0;
    room.closest(".field").hidden = !manual;
    room.required = manual && !optional;
    document.querySelector("#manual-note").hidden = !manual;
    showSummary();
    if (focusGroup) {
      const target = focusGroup.querySelector('[aria-pressed="true"]') || focusGroup.querySelector("button");
      target?.focus({preventScroll: true});
    }
  }
  search.addEventListener("input", showPlaces);
  search.addEventListener("keydown", event => {
    if (event.key === "Enter") {
      event.preventDefault();
      if (places.childElementCount === 1) places.firstElementChild.click();
    }
  });
  room.addEventListener("input", showSummary);
  fallback.querySelectorAll('[role="alert"]').forEach(error => fallback.before(error));
  fallback.querySelector("a").hidden = true;
  building.required = false;
  building.closest(".field").hidden = floor.closest(".field").hidden = true;
  document.querySelector("#picker-controls").hidden = summary.hidden = false;
  render();
  window.addEventListener("pageshow", () => render());
}
document.querySelector(".locator-results")?.addEventListener("click", event => {
  const room = event.target.closest(".room-choice");
  if (!room) return;
  const card = room.closest(".location-card");
  const group = room.closest(".floor-group");
  const previous = document.querySelector('.room-choice[aria-pressed="true"]');
  if (previous) {
    previous.setAttribute("aria-pressed", "false");
    previous.closest(".floor-group").querySelector("output").textContent = "";
  }
  room.setAttribute("aria-pressed", "true");
  const floor = group.dataset.floor ? "Floor " + group.dataset.floor : "Floor unconfirmed";
  group.querySelector("output").textContent = [card.dataset.location, floor, room.textContent].join(" / ");
});
const shell = document.querySelector("[data-updates]");
if (shell) {
  let version;
  let timer;
  let checking = false;
  const bell = shell.querySelector(".bell");
  const queueLink = shell.querySelector("[data-queue]");
  const warning = document.querySelector("#update-warning");
  const options = {cache: "no-store", headers: {"X-SchoolAid-Poll": "1"}};
  const search = filters ? new FormData(filters) : null;
  if (search) search.set("page", document.querySelector("[data-page]").dataset.page);
  async function refreshContent(signal) {
    const region = shell.querySelector("[data-live]");
    if (!region) return;
    const response = await fetch(search ? filters.action : location.href, {
      ...options, signal, ...(search ? {method: "POST", body: search} : {}),
    });
    if (response.redirected || [401, 403, 404].includes(response.status)) {
      location.replace(shell.dataset.home);
      return;
    }
    if (!response.ok) throw new Error("Page unavailable");
    const doc = new DOMParser().parseFromString(await response.text(), "text/html");
    const next = doc.querySelector("[data-live]");
    if (doc.querySelector("[data-account]")?.dataset.account !== shell.dataset.account ||
        next?.dataset.live !== region.dataset.live) {
      location.replace(shell.dataset.home);
      return;
    }
    region.replaceWith(next);
  }
  async function checkUpdates() {
    clearTimeout(timer);
    if (document.hidden || checking) return;
    checking = true;
    const controller = new AbortController();
    const deadline = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(shell.dataset.updates, {...options, signal: controller.signal});
      if (response.redirected || [401, 403].includes(response.status)) {
        location.replace(shell.dataset.home);
        return;
      }
      if (!response.ok) throw new Error("Inbox unavailable");
      const state = await response.json();
      if (state.account !== shell.dataset.account || String(state.approved) !== shell.dataset.approved) {
        location.replace(shell.dataset.home);
        return;
      }
      const nextAlert = state.latest_alert;
      if (!hasInitialAlertState) {
        latestAlertId = nextAlert?.id ?? null;
        hasInitialAlertState = true;
      } else if (nextAlert && (latestAlertId === null || Number(nextAlert.id) > Number(latestAlertId))) {
        playAlertSound(nextAlert.priority === "sos" ? "sos" : "report");
        latestAlertId = nextAlert.id;
      }
      const current = JSON.stringify(state);
      if (current !== version) {
        const label = "Notifications, " + state.unread + " unread" +
          (state.urgent ? ", " + state.urgent + " urgent SOS" : "");
        bell.setAttribute("aria-label", label);
        bell.classList.toggle("has-sos", state.urgent > 0);
        bell.querySelector("span").textContent = state.unread;
        if (queueLink) {
          const text = queueLink.firstChild;
          text.nodeValue = text.nodeValue.replace(/[(][0-9]+[)]$/, "(" + state.pending + ")");
        }
        await refreshContent(controller.signal);
        version = current;
      }
      warning.hidden = true;
    } catch {
      warning.hidden = false;
    } finally {
      clearTimeout(deadline);
      checking = false;
      if (!document.hidden) timer = setTimeout(checkUpdates, 8000);
    }
  }
  document.addEventListener("visibilitychange", checkUpdates);
  window.addEventListener("online", checkUpdates);
  window.addEventListener("pageshow", event => { if (event.persisted) checkUpdates(); });
  checkUpdates();
}

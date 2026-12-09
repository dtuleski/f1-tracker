// F1 Tracker page. Holds no race logic: it shows what the server sends and
// sends back button presses and keys. All user text goes through textContent.
"use strict";

const TEAM_PRESETS = [
  ["McLaren", "#FF8000"], ["Red Bull", "#3671C6"], ["Ferrari", "#E8002D"], ["Mercedes", "#27F4D2"],
  ["Aston Martin", "#229971"], ["Alpine", "#0093CC"], ["Williams", "#64C4FF"], ["Racing Bulls", "#6692FF"],
  ["Sauber", "#52E252"], ["Haas", "#B6BABD"],
];

const ui = {
  screen: "home",
  server: null,        // latest state pushed by the server
  cars: [],
  defaults: null,
  grid: [],            // race setup grid order (car ids)
  stayHome: false,     // user chose Home while a session runs
};

const $ = (id) => document.getElementById(id);

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    if (key === "text") node.textContent = value;
    else if (key === "className") node.className = value;
    else if (key === "style") Object.assign(node.style, value);
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of [].concat(children)) if (child) node.appendChild(child);
  return node;
}

// ----- server calls ------------------------------------------------------

async function api(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    let message = data.error;
    if (!message && Array.isArray(data.detail)) message = "Please check the values entered.";
    throw new Error(message || `Request failed (${response.status})`);
  }
  return data;
}

async function act(method, path, body) {
  try {
    const data = await api(method, path, body);
    if (data && data.session !== undefined) applyState(data);
    return data;
  } catch (error) {
    toast(error.message);
    return null;
  }
}

let toastTimer = null;
function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.add("hidden"), 4000);
}

function confirmBox(text) {
  return new Promise((resolve) => {
    $("confirm-text").textContent = text;
    $("confirm").classList.remove("hidden");
    const done = (answer) => {
      $("confirm").classList.add("hidden");
      $("confirm-yes").onclick = $("confirm-no").onclick = null;
      resolve(answer);
    };
    $("confirm-yes").onclick = () => done(true);
    $("confirm-no").onclick = () => done(false);
  });
}

// ----- live updates (WebSocket with reconnect) --------------------------

function connect() {
  const ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onopen = () => $("connection").classList.add("hidden");
  ws.onmessage = (event) => applyState(JSON.parse(event.data));
  ws.onclose = () => {
    $("connection").classList.remove("hidden");
    setTimeout(connect, 1000);
  };
}

function applyState(state) {
  const previous = ui.server && ui.server.session;
  ui.server = state;
  hearCommentary(state.session);
  const session = state.session;
  if (session && !session.over && !ui.stayHome && !["timing"].includes(ui.screen)
      && (!previous || previous.session_id !== session.session_id || ui.screen === "results")) {
    show("timing");
  }
  if (!previous && session && session.over && session.classification) show("results");
  if (session && session.over && ui.screen === "timing") {
    if (session.status === "cancelled") {
      toast("Race cancelled before lights out. Nothing was saved.");
      act("POST", "/api/session/close");
      show("home");
    } else {
      show("results");
    }
  }
  render();
}

// ----- screens ----------------------------------------------------------

function show(name) {
  if (ui.screen === "camera" && name !== "camera") leaveCamera();
  if (ui.screen === "video" && name !== "video") leaveVideo();
  ui.screen = name;
  for (const screen of document.querySelectorAll(".screen")) screen.classList.add("hidden");
  $(`screen-${name}`).classList.remove("hidden");
  if (name === "garage") loadGarage();
  if (name === "qualifying" || name === "race") loadSetup(name);
  if (name === "home") { loadResults(); loadVoices(); }
  if (name === "camera") enterCamera();
  if (name === "video") enterVideo();
  render();
}

function render() {
  if (!ui.server) return;
  if (ui.screen === "home") renderHome();
  if (ui.screen === "timing") renderTiming();
  if (ui.screen === "results") renderResults();
}

// ----- home ---------------------------------------------------------------

function renderHome() {
  const state = ui.server;
  const session = state.session;
  $("resume-banner").classList.toggle("hidden", !(session && !session.over));
  const recovery = state.recovery || [];
  $("recovery-banner").classList.toggle("hidden", recovery.length === 0);
  const list = $("recovery-list");
  list.replaceChildren(...recovery.map((name, i) => el("button", {
    text: `Recover ${name.replace(".jsonl", "")}`,
    "data-testid": `home-recover-button-${i + 1}`,
    onclick: async () => {
      const data = await act("POST", `/api/recovery/${encodeURIComponent(name)}`);
      if (data) toast(data.result_file ? `Saved ${data.result_file}` : "Nothing to save: that session never started.");
      loadResults();
    },
  })));
  const source = state.source || {};
  const camera = state.camera;
  const running = Boolean(session && !session.over);
  $("source-kind").textContent = source.kind === "camera" ? "Camera" : "Simulation";
  $("sim-mode").value = source.mode || "keyboard";
  $("sim-mode").disabled = source.kind !== "sim";
  $("btn-source-sim").disabled = running || source.kind === "sim";
  $("btn-source-camera").disabled = running || source.kind === "camera" || !camera || camera.state !== "running";
  $("camera-home-note").textContent = !camera ? "" : camera.state === "running"
    ? "Camera is running." : "Open the camera in Camera setup to use it for timing.";
}

async function loadResults() {
  try {
    const files = await api("GET", "/api/results");
    $("results-list").replaceChildren(...(files.length ? files : ["No results yet."]).slice(0, 10)
      .map((name) => el("li", { text: name })));
  } catch (error) { /* shown on next action */ }
}

// ----- garage ---------------------------------------------------------------

async function loadGarage() {
  ui.cars = await api("GET", "/api/cars").catch(() => []);
  const rows = ui.cars.map((car, i) => el("tr", {}, [
    el("td", { text: String(car.number) }),
    el("td", {}, [el("span", { className: "stripe", style: { background: car.team_color } }), el("span", { text: car.driver_name })]),
    el("td", { text: car.driver_code }),
    el("td", { text: car.team }),
    el("td", { text: String(car.tag_id) }),
    el("td", {}, [
      el("button", { text: "Edit", className: "ghost", "data-testid": `garage-edit-button-${i + 1}`, onclick: () => editCar(car) }),
      el("button", {
        text: "Delete", className: "warn", "data-testid": `garage-delete-button-${i + 1}`,
        onclick: async () => {
          if (await confirmBox(`Delete ${car.driver_code} #${car.number}?`)) {
            await act("DELETE", `/api/cars/${encodeURIComponent(car.id)}`);
            loadGarage();
          }
        },
      }),
    ]),
  ]));
  $("car-list").replaceChildren(...(rows.length ? rows : [el("tr", {}, [el("td", { text: "No cars yet. Add one below.", colspan: "6" })])]));
  $("team-presets").replaceChildren(...TEAM_PRESETS.map(([team]) => el("option", { value: team })));
}

function editCar(car) {
  $("car-form-title").textContent = car ? `Edit ${car.driver_code}` : "Add a car";
  $("car-id").value = car ? car.id : "";
  $("car-number").value = car ? car.number : "";
  $("car-name").value = car ? car.driver_name : "";
  $("car-code").value = car ? car.driver_code : "";
  $("car-team").value = car ? car.team : "";
  $("car-color").value = car ? car.team_color.toLowerCase() : "#ff8000";
  $("car-tag").value = car ? car.tag_id : "";
  if (!car) api("GET", "/api/cars/suggest-tag").then((d) => { if (d.tag_id !== null && !$("car-id").value) $("car-tag").value = d.tag_id; }).catch(() => {});
}

$("car-team").addEventListener("change", () => {
  const preset = TEAM_PRESETS.find(([team]) => team.toLowerCase() === $("car-team").value.trim().toLowerCase());
  if (preset) $("car-color").value = preset[1].toLowerCase();
});

$("car-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = {
    id: $("car-id").value || null,
    number: Number($("car-number").value),
    driver_name: $("car-name").value,
    driver_code: $("car-code").value.toUpperCase(),
    team: $("car-team").value,
    team_color: $("car-color").value.toUpperCase(),
    tag_id: Number($("car-tag").value),
  };
  try {
    await api("POST", "/api/cars", body);
    editCar(null);
    loadGarage();
  } catch (error) { toast(error.message); }
});
$("car-clear").addEventListener("click", () => editCar(null));

// ----- qualifying and race setup -----------------------------------------

async function loadSetup(kind) {
  ui.cars = await api("GET", "/api/cars").catch(() => []);
  ui.defaults = await api("GET", "/api/defaults").catch(() => null);
  const d = ui.defaults || { laps: 10, qualifying_minutes: 3, jump_start_penalty_s: 5, min_lap_time_s: 5 };
  const picker = $(kind === "race" ? "race-cars" : "quali-cars");
  picker.replaceChildren(...(ui.cars.length ? ui.cars.map((car, i) => el("label", {}, [
    el("input", {
      type: "checkbox", value: car.id, checked: "checked", "data-testid": `${kind}-car-checkbox-${i + 1}`,
      onchange: () => kind === "race" && refreshGrid(),
    }),
    el("span", { className: "stripe", style: { background: car.team_color } }),
    el("span", { text: `#${car.number} ${car.driver_code}` }),
  ])) : [el("p", { className: "hint", text: "Add cars in the Garage first." })]));
  if (kind === "qualifying") {
    $("quali-minutes").value = d.qualifying_minutes;
    $("quali-minlap").value = d.min_lap_time_s;
    $("quali-length").value = d.track_length_m || 0;
  } else {
    $("race-laps").value = d.laps;
    $("race-penalty").value = d.jump_start_penalty_s;
    $("race-minlap").value = d.min_lap_time_s;
    $("race-length").value = d.track_length_m || 0;
    refreshGrid();
  }
}

function pickedCars(kind) {
  return [...$(kind === "race" ? "race-cars" : "quali-cars").querySelectorAll("input:checked")].map((i) => i.value);
}

async function refreshGrid() {
  const ids = pickedCars("race");
  const data = await api("POST", "/api/grid", { car_ids: ids }).catch(() => ({ grid_order: ids }));
  ui.grid = data.grid_order;
  renderGrid();
}

function renderGrid() {
  const byId = Object.fromEntries(ui.cars.map((c) => [c.id, c]));
  const move = (i, step) => {
    const j = i + step;
    if (j < 0 || j >= ui.grid.length) return;
    [ui.grid[i], ui.grid[j]] = [ui.grid[j], ui.grid[i]];
    renderGrid();
  };
  $("race-grid").replaceChildren(...ui.grid.map((id, i) => el("li", {}, [
    el("span", { className: "name", text: `#${byId[id].number} ${byId[id].driver_code}` }),
    el("button", { type: "button", className: "ghost", text: "▲", "data-testid": `race-grid-up-button-${i + 1}`, onclick: () => move(i, -1) }),
    el("button", { type: "button", className: "ghost", text: "▼", "data-testid": `race-grid-down-button-${i + 1}`, onclick: () => move(i, 1) }),
  ])));
}

async function saveDefaults(changes) {
  const d = Object.assign({}, ui.defaults || {}, changes);
  await api("PUT", "/api/defaults", d).catch(() => null);
}

$("quali-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const minutes = Number($("quali-minutes").value);
  const minLap = Number($("quali-minlap").value);
  const length = Number($("quali-length").value) || 0;
  ui.stayHome = false;
  const data = await act("POST", "/api/qualifying", {
    car_ids: pickedCars("qualifying"), minutes, min_lap_time_s: minLap, track_length_m: length,
  });
  if (data) {
    saveDefaults({ qualifying_minutes: minutes, min_lap_time_s: minLap, track_length_m: length });
    show("timing");
  }
});

$("race-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const laps = Number($("race-laps").value);
  const penalty = Number($("race-penalty").value);
  const minLap = Number($("race-minlap").value);
  const length = Number($("race-length").value) || 0;
  ui.stayHome = false;
  const data = await act("POST", "/api/race", {
    car_ids: pickedCars("race"), grid_order: ui.grid, laps, jump_start_penalty_s: penalty, min_lap_time_s: minLap,
    track_length_m: length,
  });
  if (data) {
    saveDefaults({ laps, jump_start_penalty_s: penalty, min_lap_time_s: minLap, track_length_m: length });
    show("timing");
  }
});

// ----- timing screen ------------------------------------------------------

function renderTiming() {
  const s = ui.server.session;
  if (!s) { show("home"); return; }
  const isRace = s.session_type === "race";
  $("screen-timing").classList.toggle("no-speed", !(s.track_length_m > 0));
  $("t-commentary").replaceChildren(...(s.commentary || []).slice(-2).map((l) => el("div", { className: `line ${l.speaker}` }, [
    el("span", { className: "who", text: l.speaker === "lead" ? "COMMENTARY" : "EXPERT" }),
    el("span", { text: l.text }),
  ])));
  $("t-session").textContent = isRace ? "Race" : "Qualifying";
  $("t-lap").textContent = s.lap_text;
  $("t-clock").textContent = s.clock;

  const showLights = isRace && (s.status === "ready" || s.status === "sequence");
  $("t-lights").classList.toggle("hidden", !showLights);
  [...$("t-lights").children].forEach((pod, i) => pod.classList.toggle("on", i < s.lights_on));
  $("t-final").classList.toggle("hidden", !s.final_lap);
  $("t-chequered").classList.toggle("hidden", !s.chequered);

  const camera = ui.server.camera;
  const cameraProblem = ui.server.source && ui.server.source.kind === "camera" && camera && camera.state !== "running";
  $("t-camera-warning").classList.toggle("hidden", !cameraProblem);
  $("t-camera-warning").textContent = cameraProblem ? `Camera ${camera.state}: ${camera.message || "no images"}. Add laps by hand with Shift+1-4.` : "";

  $("t-rows").replaceChildren(...s.rows.map((r) => {
    const driver = el("td", { className: "key" }, [el("span", { text: r.code })]);
    if (r.jump_start) driver.appendChild(el("span", { className: "badge jump", text: `JUMP ${r.penalty}` }));
    if (r.finished && !r.dnf && isRace) driver.appendChild(el("span", { className: "badge flag", text: "FINISHED" }));
    if (r.dnf) driver.appendChild(el("span", { className: "badge dnf", text: "DNF" }));
    const last = el("td", { text: r.last_lap, className: [r.last_lap_color === "none" ? "" : r.last_lap_color, r.last_lap_manual ? "manual" : ""].join(" ").trim() });
    return el("tr", { className: r.dnf ? "dnf" : "", "data-testid": `timing-row-${r.position}` }, [
      el("td", { className: "key", text: String(r.position) }),
      el("td", { className: "team", style: { background: r.color } }),
      el("td", { text: String(r.number) }),
      driver,
      el("td", { className: "key", text: String(r.laps) }),
      last,
      el("td", { text: r.best_lap, className: r.best_lap_purple ? "purple" : "" }),
      el("td", { className: "speed-col", text: r.lap_speed }),
      el("td", { className: "key", text: r.dnf ? "DNF" : r.gap }),
      el("td", { text: r.interval }),
    ]);
  }));
  $("t-fastest").textContent = s.fastest_lap ? `Fastest lap: ${s.fastest_lap.code} ${s.fastest_lap.time}` : "";

  const running = ["running", "chequered", "overtime"].includes(s.status);
  $("t-slots").replaceChildren(...s.controls.map((c) => el("div", { className: "slot" }, [
    el("span", { className: "label", text: `${c.slot} ${c.code}` }),
    el("button", { text: "+1", "data-testid": `timing-slot${c.slot}-plus-button`, disabled: running ? null : "disabled", onclick: () => correct(c.car_id, 1) }),
    el("button", { text: "-1", className: "ghost", "data-testid": `timing-slot${c.slot}-minus-button`, disabled: running ? null : "disabled", onclick: () => correct(c.car_id, -1) }),
    el("button", { text: "DNF", className: "warn", "data-testid": `timing-slot${c.slot}-dnf-button`, disabled: s.over ? "disabled" : null, onclick: () => dnf(c) }),
  ])));

  $("btn-start").classList.toggle("hidden", s.status !== "ready");
  $("btn-abort").classList.toggle("hidden", s.status !== "sequence");
  $("btn-end").classList.toggle("hidden", s.over);
  const sim = ui.server.source && ui.server.source.kind === "sim" && ui.server.source.mode === "keyboard";
  $("sim-hint").classList.toggle("hidden", !sim);
}

function correct(carId, delta) { act("POST", "/api/session/correct", { car_id: carId, delta }); }

async function dnf(control) {
  if (await confirmBox(`Retire ${control.code} (DNF)?`)) act("POST", "/api/session/dnf", { car_id: control.car_id });
}

async function endSession() {
  if (await confirmBox("End the session now?")) act("POST", "/api/session/end");
}

$("btn-start").addEventListener("click", () => act("POST", "/api/session/start"));
$("btn-abort").addEventListener("click", () => act("POST", "/api/session/abort"));
$("btn-end").addEventListener("click", endSession);
$("btn-timing-home").addEventListener("click", () => { ui.stayHome = true; show("home"); });

// Keyboard shortcuts (NFR-U4).
document.addEventListener("keydown", (event) => {
  if (ui.screen !== "timing" || !ui.server || !ui.server.session) return;
  if (!$("confirm").classList.contains("hidden")) return;
  const s = ui.server.session;
  if (event.code === "Space") {
    event.preventDefault();
    if (s.status === "ready") act("POST", "/api/session/start");
    return;
  }
  if (event.code === "Escape") {
    if (s.status === "sequence") act("POST", "/api/session/abort");
    return;
  }
  if (event.code === "KeyC" && !event.metaKey && !event.ctrlKey) {
    toggleVoice();
    return;
  }
  const match = /^Digit([1-4])$/.exec(event.code);
  if (!match) return;
  event.preventDefault();
  const slot = Number(match[1]);
  const control = s.controls.find((c) => c.slot === slot);
  if (!control) return;
  if (event.shiftKey) correct(control.car_id, 1);
  else if (event.altKey) correct(control.car_id, -1);
  else if (ui.server.source.kind === "sim" && ui.server.source.mode === "keyboard") act("POST", "/api/sim/key", { slot });
});

// ----- camera setup ---------------------------------------------------------

const cam = { timer: null, settings: null, pending: [], cars: [], learning: null, drag: null, dragged: false };

async function enterCamera() {
  cam.cars = await api("GET", "/api/cars").catch(() => []);
  cam.settings = await api("GET", "/api/camera/settings").catch(() => null);
  cam.pending = [];
  if (cam.settings) {
    $("camera-device").value = String(cam.settings.device_index);
    $("camera-margin").value = cam.settings.roi_margin_px;
    $("camera-id-mode").value = cam.settings.id_mode || "tag";
  }
  renderIdHint();
  $("camera-preview").src = `/api/camera/preview.mjpg?t=${Date.now()}`;
  renderCameraLine();
  loadColors();
  pollCamera();
  cam.timer = setInterval(pollCamera, 1000);
}

function leaveCamera() {
  stopLearning();
  clearInterval(cam.timer);
  cam.timer = null;
  $("camera-preview").removeAttribute("src");
}

function renderCameraLine() {
  const s = cam.settings;
  const fmt = (p) => `(${Math.round(p[0] * 100)}%, ${Math.round(p[1] * 100)}%)`;
  let text = s && s.line_start ? `Saved line ${fmt(s.line_start)} to ${fmt(s.line_end)}, direction ${s.direction > 0 ? "+1" : "-1"} (red arrow points where cars go).` : "No line saved yet.";
  if (cam.pending.length === 1) text = `New line: start ${fmt(cam.pending[0])}. Now click the end.`;
  if (cam.pending.length === 2) text = `New line ${fmt(cam.pending[0])} to ${fmt(cam.pending[1])}. Press Save line.`;
  $("camera-line-text").textContent = text;
}

async function pollCamera() {
  const s = await api("GET", "/api/camera/status").catch(() => null);
  if (!s) return;
  const lines = [
    `State: ${s.state}${s.message ? " (" + s.message + ")" : ""}`,
    s.width ? `Image: ${s.width}x${s.height} ${s.fourcc || ""}` : "",
    `Frame rate: ${s.fps_measured} fps`,
    s.processing_ms !== null ? `Detection: ${s.processing_ms} ms per frame` : "",
    `Identifying cars by: ${{ color: "color", gate: "light gate" }[s.id_mode] || "AprilTag"}`,
    s.mode_message || "",
    s.has_line ? "" : "No line yet: tags are searched in the whole image and no laps are counted.",
  ].filter(Boolean);
  $("camera-status").replaceChildren(...lines.map((t) => el("div", { text: t })));
  const seen = new Set(s.seen_tags);
  $("camera-seen").replaceChildren(...(cam.cars.length ? cam.cars.map((car) => {
    const frames = s.last_pass_frames[String(car.tag_id)];
    return el("li", {}, [
      el("span", { text: `#${car.number} ${car.driver_code} (tag ${car.tag_id}): ` }),
      el("span", { className: seen.has(car.tag_id) ? "seen" : "not-seen", text: seen.has(car.tag_id) ? "seen" : "not seen" }),
      el("span", { text: frames !== undefined ? `, last pass ${frames} frames` : "" }),
    ]);
  }) : [el("li", { text: "No cars in the garage." })]));
  const known = new Set(cam.cars.map((c) => c.tag_id));
  const unknown = s.seen_tags.filter((t) => !known.has(t));
  $("camera-unknown").textContent = unknown.length ? `Tags seen that no car uses: ${unknown.join(", ")}` : "";
  if (s.state === "running" && !$("camera-preview").getAttribute("src")) $("camera-preview").src = `/api/camera/preview.mjpg?t=${Date.now()}`;
}

$("camera-preview").addEventListener("click", (event) => {
  if (cam.learning || cam.dragged) { cam.dragged = false; return; }  // that was a box for learning colors
  const img = event.currentTarget;
  const point = [event.offsetX / img.clientWidth, event.offsetY / img.clientHeight];
  cam.pending = cam.pending.length >= 2 ? [point] : cam.pending.concat([point]);
  renderCameraLine();
});

$("btn-camera-direction").addEventListener("click", () => {
  if (!cam.settings) return;
  cam.settings.direction = -cam.settings.direction;
  renderCameraLine();
  saveCamera(false);
});

async function saveCamera(useNewLine = true) {
  const s = cam.settings || { direction: 1, roi_margin_px: 150, tag_size_mm: 15, id_mode: "tag" };
  const line = useNewLine && cam.pending.length === 2 ? cam.pending : [s.line_start, s.line_end];
  if (useNewLine && cam.pending.length === 1) { toast("Click the end of the line first."); return; }
  const body = {
    line_start: line[0], line_end: line[1], direction: s.direction,
    roi_margin_px: Number($("camera-margin").value), tag_size_mm: s.tag_size_mm,
    id_mode: $("camera-id-mode").value,
  };
  try {
    cam.settings = await api("PUT", "/api/camera/settings", body);
    cam.pending = [];
    renderCameraLine();
  } catch (error) {
    toast(error.message);
    if (cam.settings) $("camera-id-mode").value = cam.settings.id_mode || "tag";
  }
  renderIdHint();
}

function renderIdHint() {
  const mode = $("camera-id-mode").value;
  $("camera-id-hint").textContent = {
    gate: "Like a timing beam: anything new on the track near the line is a car, timed when its nose reaches the line, then named by its colors. Take the empty track, then teach each car with a box around the WHOLE car. Put the line across the middle of the image.",
    color: "Cars are found by the colors taught under Car colors (a box around the part that differs most, such as the rear wing). Put the line across the middle of the image, ending at the track edges.",
    tag: "Cars are found by the AprilTag on top. Print tags from the Garage.",
  }[mode] || "";
}

$("camera-id-mode").addEventListener("change", async () => { await saveCamera(false); loadColors(); });

function renderColors(data) {
  const list = data.cars;
  $("camera-empty-text").textContent = data.empty_track
    ? `Empty track taken at ${data.empty_track}.` : "Empty track not taken yet.";
  $("camera-colors").replaceChildren(...(list.length ? list.map((c) => el("li", {}, [
    el("span", { text: `${c.code}: ` }),
    el("span", { className: c.learned ? "seen" : "not-seen", text: c.learned ? "learned" : "not learned" }),
    el("span", { text: c.looks_like.length ? ` (looks like ${c.looks_like.join(", ")}: race only one of them)` : " " }),
    el("button", {
      className: "ghost", "data-testid": `camera-learn-${c.code}-button`, text: `Learn ${c.code}`,
      onclick: () => {
        if (!data.empty_track) { toast("Take the empty track first: remove the cars and press Empty track."); return; }
        cam.learning = { car_id: c.car_id, code: c.code };
        const what = data.mode === "gate" ? "the whole car" : "the part that differs most (such as the rear wing)";
        $("camera-click-hint").textContent = `Drag a box around ${what} of ${c.code} on the image. Esc cancels.`;
      },
    }),
  ])) : [el("li", { text: "No cars in the garage." })]));
}

function stopLearning() {
  cam.learning = null;
  cam.drag = null;
  $("camera-box").classList.add("hidden");
  $("camera-click-hint").textContent = "Click the start of the line on the image, then the end.";
}

function previewPoint(event) {
  const r = $("camera-preview").getBoundingClientRect();
  const clamp = (v) => Math.min(1, Math.max(0, v));
  return [clamp((event.clientX - r.left) / r.width), clamp((event.clientY - r.top) / r.height)];
}

function drawBox(a, b) {
  const box = $("camera-box");
  const img = $("camera-preview");
  box.style.left = `${Math.min(a[0], b[0]) * img.clientWidth}px`;
  box.style.top = `${Math.min(a[1], b[1]) * img.clientHeight}px`;
  box.style.width = `${Math.abs(a[0] - b[0]) * img.clientWidth}px`;
  box.style.height = `${Math.abs(a[1] - b[1]) * img.clientHeight}px`;
  box.classList.remove("hidden");
}

$("camera-preview").addEventListener("mousedown", (event) => {
  if (!cam.learning) return;
  event.preventDefault();
  cam.drag = { start: previewPoint(event) };
  drawBox(cam.drag.start, cam.drag.start);
});
window.addEventListener("mousemove", (event) => {
  if (cam.drag) drawBox(cam.drag.start, previewPoint(event));
});
window.addEventListener("mouseup", async (event) => {
  if (!cam.drag || !cam.learning) return;
  const a = cam.drag.start, b = previewPoint(event), car = cam.learning;
  cam.drag = null;
  cam.dragged = true;
  if (Math.abs(a[0] - b[0]) < 0.01 || Math.abs(a[1] - b[1]) < 0.01) { toast("Drag a box around the car."); return; }
  try {
    renderColors(await api("POST", `/api/camera/colors/${car.car_id}`, { box: [a[0], a[1], b[0], b[1]] }));
    toast(`Learned ${car.code}'s colors.`);
  } catch (error) { toast(error.message); }
  stopLearning();
});
window.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && cam.learning) stopLearning();
});

$("btn-camera-empty").addEventListener("click", async () => {
  try { renderColors(await api("POST", "/api/camera/empty-track")); toast("Empty track taken."); }
  catch (error) { toast(error.message); }
});

async function loadColors() {
  const list = await api("GET", "/api/camera/colors").catch(() => null);
  if (list) renderColors(list);
}

$("btn-camera-save").addEventListener("click", () => saveCamera(true));
$("btn-camera-open").addEventListener("click", async () => {
  await act("POST", "/api/camera/open", { device_index: Number($("camera-device").value) });
  setTimeout(() => { $("camera-preview").src = `/api/camera/preview.mjpg?t=${Date.now()}`; }, 800);
  pollCamera();
});
$("btn-camera-close").addEventListener("click", async () => { await act("POST", "/api/camera/close"); leaveCamera(); enterCamera(); });
// ----- slow-motion video test (VT-01 to VT-10) ---------------------------------

const vid = { timer: null, status: null, line: [], direction: 1, cars: [], settings: null };

async function enterVideo() {
  vid.cars = await api("GET", "/api/cars").catch(() => []);
  vid.settings = await api("GET", "/api/camera/settings").catch(() => null);
  $("video-id-mode").value = (vid.settings && vid.settings.id_mode) || "tag";
  renderVideoMode();
  await pollVideo();
}

function renderVideoMode() {
  $("video-tag-size-label").classList.toggle("hidden", $("video-id-mode").value !== "tag");
}

$("video-id-mode").addEventListener("change", async () => {
  // Same setting as Camera setup (CC-10), so the choice is saved for the live camera too.
  const s = vid.settings;
  const mode = $("video-id-mode").value;
  renderVideoMode();
  if (!s) return;
  try {
    vid.settings = await api("PUT", "/api/camera/settings", {
      line_start: s.line_start, line_end: s.line_end, direction: s.direction,
      roi_margin_px: s.roi_margin_px, tag_size_mm: s.tag_size_mm, id_mode: mode,
    });
  } catch (error) {
    toast(error.message);
    $("video-id-mode").value = s.id_mode || "tag";
    renderVideoMode();
  }
});

function leaveVideo() {
  clearInterval(vid.timer);
  vid.timer = null;
}

function renderVideoLine() {
  const fmt = (p) => `(${Math.round(p[0] * 100)}%, ${Math.round(p[1] * 100)}%)`;
  let text = "No line yet. Click the start of the line on the image, then the end.";
  if (vid.line.length === 1) text = `Start ${fmt(vid.line[0])}. Now click the end.`;
  if (vid.line.length === 2) text = `Line ${fmt(vid.line[0])} to ${fmt(vid.line[1])}. The red arrow points where the cars go.`;
  $("video-line-text").textContent = text;
  const img = $("video-image");
  const svg = $("video-overlay");
  const w = img.clientWidth, h = img.clientHeight;
  svg.setAttribute("viewBox", `0 0 ${w || 1} ${h || 1}`);
  const ns = "http://www.w3.org/2000/svg";
  const shape = (tag, attrs) => {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    return node;
  };
  const parts = [];
  const pts = vid.line.map((p) => [p[0] * w, p[1] * h]);
  for (const [x, y] of pts) parts.push(shape("circle", { cx: x, cy: y, r: 5, fill: "#e10600" }));
  if (pts.length === 2) {
    const [[ax, ay], [bx, by]] = pts;
    parts.push(shape("line", { x1: ax, y1: ay, x2: bx, y2: by, stroke: "#e10600", "stroke-width": 3 }));
    const len = Math.hypot(bx - ax, by - ay) || 1;
    const nx = (-(by - ay) / len) * vid.direction, ny = ((bx - ax) / len) * vid.direction;
    const mx = (ax + bx) / 2, my = (ay + by) / 2, tipX = mx + nx * 50, tipY = my + ny * 50;
    parts.push(shape("line", { x1: mx, y1: my, x2: tipX, y2: tipY, stroke: "#e10600", "stroke-width": 3 }));
    const ux = -nx, uy = -ny, px = -uy, py = ux;
    parts.push(shape("polygon", {
      points: `${tipX},${tipY} ${tipX + ux * 14 + px * 8},${tipY + uy * 14 + py * 8} ${tipX + ux * 14 - px * 8},${tipY + uy * 14 - py * 8}`,
      fill: "#e10600",
    }));
  }
  svg.replaceChildren(...parts);
}

function carName(tagId) {
  const car = vid.cars.find((c) => c.tag_id === tagId);
  return car ? `#${car.number} ${car.driver_code}` : `tag ${tagId}`;
}

function renderVideo() {
  const s = vid.status;
  if (!s) return;
  const v = s.video;
  $("video-info").replaceChildren(...(v ? [
    `File: ${s.file}`,
    `Image: ${v.width}x${v.height}`,
    `Frame rate: ${v.fps} fps${v.slow_motion ? " (slow motion)" : ""}`,
    `Length: ${v.duration_s} s, ${v.frames} frames`,
  ] : ["No video yet."]).map((t) => el("div", { text: t })));
  $("video-warning").textContent = v ? v.warning : "";
  $("video-warning").classList.toggle("hidden", !(v && v.warning));
  let progress = "";
  if (s.state === "running") {
    const pct = s.frames_total ? Math.min(100, Math.round((100 * s.frames_done) / s.frames_total)) : 0;
    progress = `Testing: frame ${s.frames_done} of ${s.frames_total || "?"} (${pct}%)`;
  } else if (s.state === "error") progress = s.message;
  else if (s.state === "done") progress = `Done: ${s.report.frames_processed} frames tested by ${{ color: "color", gate: "light gate" }[s.id_mode] || "AprilTag"}.`;
  $("video-progress").textContent = progress;
  $("btn-video-run").disabled = !v || s.state === "running";
  const r = s.state === "done" ? s.report : null;
  $("video-report").classList.toggle("hidden", !r);
  if (!r) return;
  $("video-summary").textContent = r.passes.length
    ? `${r.passes_counted} of ${r.passes.length} passes counted`
    : "No tags were read in this video.";
  $("video-rows").replaceChildren(...r.passes.map((p) => el("tr", {}, [
    el("td", { text: carName(p.tag_id) }),
    el("td", { text: `${p.start_s.toFixed(2)} to ${p.end_s.toFixed(2)}` }),
    el("td", { className: p.counted ? "seen" : "not-seen", text: p.counted ? "yes" : "no" }),
    el("td", { text: `${p.frames_read} of ${p.frames_spanned} (${p.read_pct}%)` }),
    el("td", { text: `${p.longest_gap_frames} frames` }),
    el("td", { text: p.tag_px === null ? "" : `${p.tag_px} px` }),
    el("td", { text: p.fastest_read_m_s === null ? "" : `${p.fastest_read_m_s} m/s` }),
  ])));
}

async function pollVideo() {
  const s = await api("GET", "/api/video-test/status").catch(() => null);
  if (!s) return;
  const hadVideo = vid.status && vid.status.video;
  vid.status = s;
  if (s.video && (!hadVideo || !$("video-image").getAttribute("src"))) {
    $("video-image").src = `/api/video-test/frame.jpg?t=${Date.now()}`;
  }
  if (!s.video) $("video-image").removeAttribute("src");
  renderVideo();
  renderVideoLine();
  if (s.state === "running" && !vid.timer) vid.timer = setInterval(pollVideo, 500);
  if (s.state !== "running" && vid.timer) { clearInterval(vid.timer); vid.timer = null; }
}

$("video-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  $("video-progress").textContent = `Copying ${file.name} (${Math.round(file.size / 1e6)} MB) ...`;
  $("btn-video-run").disabled = true;
  try {
    const response = await fetch(`/api/video-test/upload?name=${encodeURIComponent(file.name)}`, {
      method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || `Upload failed (${response.status})`);
    vid.status = null;
    vid.line = [];
    $("video-image").removeAttribute("src");
  } catch (error) {
    toast(error.message);
  }
  event.target.value = "";
  await pollVideo();
});

$("video-image").addEventListener("load", renderVideoLine);
window.addEventListener("resize", () => { if (ui.screen === "video") renderVideoLine(); });

$("video-image").addEventListener("click", (event) => {
  if (!(vid.status && vid.status.video)) return;
  const img = event.currentTarget;
  const point = [event.offsetX / img.clientWidth, event.offsetY / img.clientHeight];
  vid.line = vid.line.length >= 2 ? [point] : vid.line.concat([point]);
  renderVideoLine();
});

$("btn-video-direction").addEventListener("click", () => {
  vid.direction = -vid.direction;
  renderVideoLine();
});

$("btn-video-run").addEventListener("click", async () => {
  if (vid.line.length !== 2) { toast("Click the start and the end of the line on the image first."); return; }
  const data = await act("POST", "/api/video-test/run", {
    line_start: vid.line[0], line_end: vid.line[1], direction: vid.direction,
    tag_size_mm: Number($("video-tag-size").value), id_mode: $("video-id-mode").value,
  });
  if (data) await pollVideo();
});

$("btn-source-sim").addEventListener("click", () => act("POST", "/api/source", { kind: "sim" }));
$("btn-source-camera").addEventListener("click", () => act("POST", "/api/source", { kind: "camera" }));

// ----- results --------------------------------------------------------------

function renderResults() {
  const s = ui.server.session;
  if (!s || !s.classification) return;
  const c = s.classification;
  const isRace = s.session_type === "race";
  $("r-title").textContent = isRace ? "Race results" : "Qualifying results";
  $("r-winner").replaceChildren(c.winner
    ? el("div", {}, [
      el("span", { className: "small", text: isRace ? "WINNER" : "POLE POSITION" }),
      el("span", { className: "stripe", style: { background: c.winner.color } }),
      el("span", { text: `#${c.winner.number} ${c.winner.name}` }),
    ])
    : el("span", { text: "No classified finishers." }));
  $("screen-results").classList.toggle("no-speed", !(s.track_length_m > 0));
  $("r-rows").replaceChildren(...c.rows.map((r) => el("tr", { "data-testid": `results-row-${r.position}` }, [
    el("td", { text: String(r.position) }),
    el("td", { text: String(r.number) }),
    el("td", {}, [el("span", { className: "stripe", style: { background: r.color } }), el("span", { text: r.code })]),
    el("td", { text: r.team }),
    el("td", { text: String(r.laps) }),
    el("td", { text: r.total_time }),
    el("td", { text: r.gap }),
    el("td", { text: r.penalty }),
    el("td", { text: r.best_lap }),
    el("td", { className: "speed-col", text: r.best_speed }),
  ])));
  $("r-fastest").textContent = c.fastest_lap ? `Fastest lap: ${c.fastest_lap.name} ${c.fastest_lap.time} (lap ${c.fastest_lap.lap})` : "";
  $("r-file").textContent = s.result_file ? `Saved as ${s.result_file}` : "";
}

async function leaveResults(next) {
  await act("POST", "/api/session/close");
  show(next);
}
$("btn-results-home").addEventListener("click", () => leaveResults("home"));
$("btn-results-race").addEventListener("click", () => leaveResults("race"));

// ----- navigation and start-up --------------------------------------------

for (const button of document.querySelectorAll("[data-go]")) {
  button.addEventListener("click", () => show(button.dataset.go));
}
$("btn-resume").addEventListener("click", () => { ui.stayHome = false; show("timing"); });
$("btn-fullscreen").addEventListener("click", () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
  else document.exitFullscreen();
});
$("sim-mode").addEventListener("change", () => act("POST", "/api/sim", { mode: $("sim-mode").value }));

show("home");
connect();

// ----- commentary voice (RC-10 to RC-13) --------------------------------------
// Two voices from the browser's own speech (free, offline). Lines are spoken one at a time;
// a line that has waited too long is dropped, because an old gap update is worse than silence.

const talk = { on: localStorage.getItem("f1-voice") !== "off", sessionId: null, lastId: 0, queue: [], speaking: false, voices: {}, guard: null };
const MAX_WAIT_S = { 3: 12, 2: 7, 1: 4.5, 0: 3 };

// macOS ships joke voices (Bubbles, Zarvox...) among the English ones; never use those.
const NOVELTY_VOICES = /^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Deranged|Fred|Good News|Hysterical|Jester|Junior|Kathy|Organ|Pipe Organ|Princess|Ralph|Superstar|Trinoids|Whisper|Wobble|Zarvox)\b/i;
const LEAD_VOICES = ["Daniel", "Arthur", "Oliver", "Jamie", "Serena", "Kate"];
const EXPERT_VOICES = ["Karen", "Moira", "Samantha", "Tessa", "Rishi", "Alex", "Fiona", "Lee", "Tom", "Allison", "Ava"];
// Voices that sound far less robotic (Edge's Natural voices, the Mac's Premium and Enhanced ones).
const BETTER_VOICES = /\b(Natural|Neural|Premium|Enhanced)\b/i;
const TEST_LINES = {
  lead: "Lights out and away we go! Norris leads into the first corner.",
  expert: "That was a superb start. Verstappen will be looking for a way past.",
};

// The browser's English voices, one per name: the better ones first, joke voices last.
function browserVoices() {
  if (!window.speechSynthesis) return [];
  const seen = new Set();
  const rank = (v) => (BETTER_VOICES.test(v.name) ? 0 : 1) + (NOVELTY_VOICES.test(v.name) ? 2 : 0);
  return speechSynthesis.getVoices()
    .filter((v) => (v.lang || "").toLowerCase().startsWith("en") && !seen.has(v.name) && seen.add(v.name))
    .sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name));
}

// A voice chosen on Home is kept in this browser; otherwise the best one is picked automatically.
function pickVoices() {
  if (!window.speechSynthesis) return;
  const all = browserVoices();
  const english = all.filter((v) => !NOVELTY_VOICES.test(v.name));
  const local = english.filter((v) => v.localService);
  const pool = local.length ? local : english;
  const byName = (names, not) => {
    for (const n of names) {
      const v = pool.find((x) => x !== not && x.name.startsWith(n));
      if (v) return v;
    }
    return null;
  };
  const saved = (key) => all.find((v) => v.name === localStorage.getItem(`f1-voice-${key}`)) || null;
  const lead = saved("lead") || byName(LEAD_VOICES) || pool.find((v) => /en[-_]GB/i.test(v.lang)) || pool[0] || null;
  const expert = saved("expert") || byName(EXPERT_VOICES, lead) || pool.find((v) => v !== lead) || lead;
  talk.voices = { lead, expert };
}
if (window.speechSynthesis) {
  pickVoices();
  speechSynthesis.addEventListener("voiceschanged", pickVoices);
}

function macSpeaks() {
  return Boolean(ui.server && ui.server.voice && ui.server.voice.engine === "mac");
}

function hearCommentary(s) {
  renderVoiceButton();
  if (!s) return;
  const list = s.commentary || [];
  if (talk.sessionId !== s.session_id) {
    // A new session in this tab is spoken from its first line; one already under way
    // (page reloaded mid-race) starts from now.
    talk.sessionId = s.session_id;
    talk.queue = [];
    talk.lastId = s.status === "ready" ? 0 : Math.max(0, ...list.map((l) => l.id));
  }
  const fresh = list.filter((l) => l.id > talk.lastId);
  if (!fresh.length) return;
  talk.lastId = Math.max(...fresh.map((l) => l.id));
  if (macSpeaks()) return;  // RC-16: the Mac speaks these itself
  const now = performance.now();
  for (const l of fresh) talk.queue.push({ ...l, at: now });
  speakNext();
}

function speakNext() {
  if (!talk.on || !window.speechSynthesis || talk.speaking) return;
  const now = performance.now();
  talk.queue = talk.queue.filter((l) => (now - l.at) / 1000 <= (MAX_WAIT_S[l.priority] ?? 4));
  if (!talk.queue.length) return;
  const big = talk.queue.findIndex((l) => l.priority >= 3);
  const next = talk.queue.splice(big >= 0 ? big : 0, 1)[0];
  const u = new SpeechSynthesisUtterance(next.text);
  const voice = talk.voices[next.speaker] || null;
  if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = "en-GB"; }
  const sameVoice = talk.voices.lead === talk.voices.expert;
  u.rate = next.speaker === "lead" ? 1.12 : 1.0;
  u.pitch = next.speaker === "lead" ? 1.05 : (sameVoice ? 0.7 : 0.95);
  talk.speaking = true;
  const done = () => {
    if (!talk.speaking) return;
    talk.speaking = false;
    clearTimeout(talk.guard);
    speakNext();
  };
  u.onend = done;
  u.onerror = done;
  talk.guard = setTimeout(() => { speechSynthesis.cancel(); done(); }, 15000);
  speechSynthesis.speak(u);
}

function voiceOn() {
  return macSpeaks() ? ui.server.voice.on : talk.on;
}

function renderVoiceButton() {
  $("btn-voice").textContent = `Commentary voice: ${voiceOn() ? "on" : "off"} (C)`;
}

async function toggleVoice() {
  if (macSpeaks()) {
    const v = ui.server.voice;
    const saved = (voices.data && voices.data.saved) || {};
    const data = await act("PUT", "/api/voice", { on: !v.on, lead: saved.lead || null, expert: saved.expert || null });
    if (data) { voices.data = data; ui.server.voice = { engine: "mac", on: data.on, lead: data.lead, expert: data.expert }; }
    renderVoiceButton();
    return;
  }
  talk.on = !talk.on;
  localStorage.setItem("f1-voice", talk.on ? "on" : "off");
  if (!talk.on && window.speechSynthesis) {
    talk.queue = [];
    speechSynthesis.cancel();
  }
  renderVoiceButton();
}

$("btn-voice").addEventListener("click", toggleVoice);
renderVoiceButton();

// ----- commentary voices on Home (RC-17 to RC-21) ----------------------------------

const voices = { data: null };

async function loadVoices(refresh = false) {
  const data = await api("GET", `/api/voice${refresh ? "?refresh=1" : ""}`).catch(() => null);
  if (!data) return;
  voices.data = data;
  renderVoices();
}

// Mac: the server's voices, saved in settings.json. Any other computer: the browser's voices,
// saved in this browser. Both appear the same way on Home.
function voiceOptions(d) {
  if (d.engine === "mac") {
    return (d.voices || []).map((v) => ({ name: v.name, star: v.quality > 0, text: v.label }));
  }
  return browserVoices().map((v) => ({
    name: v.name,
    star: BETTER_VOICES.test(v.name),
    text: v.localService || /online/i.test(v.name) ? v.name : `${v.name} (online)`,
  }));
}

function voiceHint(mac, options) {
  const star = options.some((o) => o.star);
  if (mac) {
    return star
      ? "Premium and Enhanced voices are marked with a star. The best ones are picked automatically."
      : "For far less robotic voices: System Settings, Accessibility, Spoken Content, System Voice, Manage Voices. Download an English (Premium) voice for each commentator, such as Jamie (UK) and Matilda (Australia), then press Look for new voices.";
  }
  if (!window.speechSynthesis) return "This browser can't speak. Open the app in Chrome or Edge to hear the commentary.";
  if (!options.length) return "This browser has no English voices yet. Add one to the computer's speech settings, then restart the browser.";
  return star
    ? "These are this browser's voices. The ones marked with a star sound the most natural; online voices need the internet."
    : "These are this browser's voices. Microsoft Edge has far less robotic ones, marked Natural (they need the internet). Voices added to the computer appear after restarting the browser.";
}

function renderVoices() {
  const d = voices.data;
  if (!d) return;
  const mac = d.engine === "mac";
  $("commentary-level").value = d.level || "normal";
  const options = voiceOptions(d);
  $("voice-hint").textContent = voiceHint(mac, options);
  for (const key of ["lead", "expert"]) {
    const select = $(`voice-${key}`);
    const saved = (mac ? d.saved && d.saved[key] : localStorage.getItem(`f1-voice-${key}`)) || "";
    const chosen = mac ? d[key] : talk.voices[key] && talk.voices[key].name;
    select.disabled = !options.length;
    select.replaceChildren(
      el("option", { value: "", text: `Best available${chosen ? ` (${chosen})` : ""}` }),
      ...options.map((o) => el("option", { value: o.name, text: `${o.star ? "★ " : ""}${o.text}` })),
    );
    select.value = options.some((o) => o.name === saved) ? saved : "";
  }
  $("btn-voice-test").disabled = !mac && !options.length;
  $("btn-voice-refresh").disabled = !mac && !window.speechSynthesis;
}

async function saveVoices() {
  const d = voices.data;
  if (!d) return;
  if (d.engine !== "mac") {
    for (const key of ["lead", "expert"]) {
      const name = $(`voice-${key}`).value;
      if (name) localStorage.setItem(`f1-voice-${key}`, name);
      else localStorage.removeItem(`f1-voice-${key}`);
    }
    pickVoices();
    renderVoices();
    return;
  }
  const data = await act("PUT", "/api/voice", { on: d.on, lead: $("voice-lead").value || null, expert: $("voice-expert").value || null });
  if (data) { voices.data = data; renderVoices(); }
}

// RC-20 in the browser: one line from each commentator, through the same queue as the commentary.
function testBrowserVoices() {
  const at = performance.now();
  talk.queue.push(
    { id: -1, speaker: "lead", text: TEST_LINES.lead, priority: 3, at },
    { id: -2, speaker: "expert", text: TEST_LINES.expert, priority: 3, at },
  );
  speakNext();
}

if (window.speechSynthesis) {
  speechSynthesis.addEventListener("voiceschanged", () => {
    if (voices.data && voices.data.engine !== "mac") renderVoices();
  });
}

$("commentary-level").addEventListener("change", async () => {
  const data = await act("PUT", "/api/commentary", { level: $("commentary-level").value });
  if (data) { voices.data = data; renderVoices(); }
});
$("voice-lead").addEventListener("change", saveVoices);
$("voice-expert").addEventListener("change", saveVoices);
$("btn-voice-test").addEventListener("click", () => {
  if (voices.data && voices.data.engine === "mac") act("POST", "/api/voice/test");
  else testBrowserVoices();
});
$("btn-voice-refresh").addEventListener("click", async () => {
  pickVoices();
  await loadVoices(true);
  toast("Voice list updated.");
});

/** Modo de clips: duración mm:ss, rango opcional y conteo exacto desde el backend. */
import { api } from "../api.js";
import { state } from "../state.js";

const label = document.querySelector("#clip-estimate");
const range = document.querySelector("#custom-range");
const startInput = document.querySelector("#start-min");
const endInput = document.querySelector("#end-min");
const lenInput = document.querySelector("#clip-len");
const lenLabel = document.querySelector("#clip-len-label");
const defaultPanel = document.querySelector("#default-panel");
const smartPanel = document.querySelector("#smart-panel");
const smartN = document.querySelector("#smart-n");

let timer = null;
let sequence = 0;

function formatClock(seconds) {
  const total = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

function parseClock(value) {
  const parts = String(value || "").trim().split(":");
  if (parts.length < 2 || parts.length > 3) return null;
  const numbers = parts.map(Number);
  if (numbers.some((n) => !Number.isFinite(n) || n < 0)) return null;
  return parts.length === 2 ? numbers[0] * 60 + numbers[1]
    : numbers[0] * 3600 + numbers[1] * 60 + numbers[2];
}

function scheduleEstimate() {
  clearTimeout(timer);
  timer = setTimeout(estimate, 180);
}

export function applyStrategy() {
  const smart = state.settings.strategy === "intelligent";
  for (const el of document.querySelectorAll("#strategy-seg [data-strategy]"))
    el.classList.toggle("active", el.dataset.strategy === state.settings.strategy);
  defaultPanel.classList.toggle("hidden", smart);
  smartPanel.classList.toggle("hidden", !smart);
  lenLabel.textContent = smart ? "Duración objetivo (mm:ss)" : "Duración de cada clip (mm:ss)";
  scheduleEstimate();
}

async function estimate() {
  const id = ++sequence;
  const duration = Number(state.video?.dur || 0);
  const clipSeconds = parseClock(lenInput.value);
  if (!duration) {
    label.textContent = "Carga un video para calcular la cantidad de clips.";
    return;
  }
  if (clipSeconds === null || clipSeconds < 1) {
    label.textContent = "Escribe la duración en mm:ss (por ejemplo 01:30).";
    return;
  }
  state.settings.clip_len_s = clipSeconds;
  state.settings.clip_len = clipSeconds / 60;

  let start = 0;
  let end = duration;
  if (state.settings.use_range) {
    start = parseClock(startInput.value);
    end = parseClock(endInput.value);
    if (start === null || end === null || end <= start || end > duration + 0.5) {
      label.textContent = `Usa mm:ss (por ejemplo 01:30). El rango va de 00:00 hasta ${formatClock(duration)}.`;
      return;
    }
    state.settings.start_s = start;
    state.settings.end_s = end;
  } else {
    state.settings.start_s = 0;
    state.settings.end_s = duration;
  }

  const span = end - start;
  const payload = {
    dur: duration,
    strategy: state.settings.strategy,
    tail: state.settings.tail === "uniform" ? "uniform" : "short_last",
    clip_len_s: clipSeconds,
    range_start_s: start,
    range_end_s: end,
    n: state.settings.strategy === "intelligent"
      ? Math.max(1, Number(smartN.value) || 1) : undefined
  };
  try {
    const plan = await api.plan(payload);
    if (id !== sequence) return;
    const where = state.settings.use_range
      ? ` entre ${formatClock(start)} y ${formatClock(end)}` : "";
    const note = state.settings.tail === "uniform"
      ? " con el resto repartido" : "";
    const strategy = state.settings.strategy === "intelligent"
      ? " · el sistema elige los mejores momentos" : "";
    label.textContent = `${plan.count} clips de ${formatClock(clipSeconds)}${where}${note}${strategy}.`;
  } catch (error) {
    if (id === sequence) label.textContent = error.message;
  }
}

export function mountClips() {
  for (const option of document.querySelectorAll("#strategy-seg [data-strategy]")) {
    option.addEventListener("click", () => {
      state.settings.strategy = option.dataset.strategy;
      applyStrategy();
    });
  }
  smartN.addEventListener("input", () => {
    state.settings.smart_n = Number(smartN.value) || 1;
    scheduleEstimate();
  });

  const useRange = document.querySelector("#use-range");
  useRange.addEventListener("change", () => {
    state.settings.use_range = useRange.checked;
    range.classList.toggle("hidden", !useRange.checked);
    scheduleEstimate();
  });

  const uniform = document.querySelector("#uniform-tail");
  uniform.addEventListener("change", () => {
    state.settings.tail = uniform.checked ? "uniform" : "short_last";
    scheduleEstimate();
  });

  lenInput.addEventListener("input", scheduleEstimate);
  startInput.addEventListener("input", scheduleEstimate);
  endInput.addEventListener("input", scheduleEstimate);

  document.addEventListener("video-loaded", () => {
    const seconds = Number(state.video?.dur || 0);
    startInput.value = "00:00";
    endInput.value = seconds ? formatClock(seconds) : "00:00";
    state.settings.start_s = 0;
    state.settings.end_s = seconds;
    scheduleEstimate();
  });

  const bind = (id, key, read = (el) => el.value) => {
    const el = document.querySelector(`#${id}`);
    if (el) state.settings[key] = read(el);
    el?.addEventListener("input", () => {
      state.settings[key] = read(el);
      scheduleEstimate();
    });
  };
  bind("subs", "subs", (el) => el.checked);
  bind("model", "model");
  bind("lang", "lang");
  bind("gpu", "gpu", (el) => el.checked);
  bind("translate", "translate", (el) => el.checked);
  bind("track_face", "track_face", (el) => el.checked);
  applyStrategy();
}

/** Modo de clips: duración en minutos, rango personalizado y estimación previa. */
import { state } from "../state.js";

const label = document.querySelector("#clip-estimate");
const range = document.querySelector("#custom-range");
const startInput = document.querySelector("#start-min");
const endInput = document.querySelector("#end-min");

function clock(seconds) {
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

function minutes() {
  return Number(document.querySelector("#clip-len").value);
}

function estimate() {
  const mode = state.settings.mode;
  const duration = Number(state.video?.dur || 0);
  const min = minutes();
  state.settings.clip_len = min;
  const lenLabel = document.querySelector("#clip-len-label");
  lenLabel.textContent = mode === "Automático" ? "Duración objetivo (min)"
    : mode === "Partes iguales" ? "Duración de cada parte (min)"
    : "Duración de cada clip (min)";

  if (!duration) {
    label.textContent = "Carga un video para calcular la cantidad de clips.";
    return;
  }
  let from = 0, to = duration / 60;
  if (mode === "Personalizado") {
    const start = parseClock(startInput.value);
    const end = parseClock(endInput.value);
    if (start === null || end === null || end <= start || end > duration + 0.5) {
      label.textContent = `Usa mm:ss (por ejemplo 01:30). El rango va de 00:00 hasta ${clock(duration)}.`;
      return;
    }
    state.settings.start_s = start;
    state.settings.end_s = end;
    from = start / 60;
    to = end / 60;
  }
  const count = Math.max(1, Math.ceil((to - from) / min));
  let message;
  if (mode === "Automático") {
    message = `Automático: se estiman hasta ${count} clips de ${min} min según la duración del video; el sistema elegirá los mejores momentos.`;
  } else if (mode === "Partes iguales") {
    message = `Se crearán ${count} clips de ${min} min en partes iguales; el último puede quedar más corto.`;
  } else if (mode === "Personalizado") {
    message = `Se crearán ${count} clips de ${min} min desde ${clock(from * 60)} hasta ${clock(to * 60)}.`;
  } else {
    message = `Se crearán ${count} clips de ${min} min según la duración del video.`;
  }
  label.textContent = message;
  label.classList.toggle("notice", mode === "Automático" || mode === "Partes iguales");
}

export function mountClips() {
  const select = document.querySelector("#clip-len");
  for (const option of document.querySelectorAll("#mode-seg [data-mode]")) {
    option.addEventListener("click", () => {
      state.settings.mode = option.dataset.mode;
      for (const el of document.querySelectorAll("#mode-seg [data-mode]"))
        el.classList.toggle("active", el === option);
      const custom = state.settings.mode === "Personalizado";
      range.classList.toggle("hidden", !custom);
      estimate();
    });
  }
  select.addEventListener("input", estimate);
  startInput.addEventListener("input", estimate);
  endInput.addEventListener("input", estimate);
  document.addEventListener("video-loaded", () => {
    const seconds = Number(state.video?.dur || 0);
    startInput.value = "00:00";
    endInput.value = seconds ? clock(seconds) : "00:00";
    state.settings.start_s = 0;
    state.settings.end_s = seconds;
    estimate();
  });

  const bind = (id, key, read = (el) => el.value) => {
    const el = document.querySelector(`#${id}`);
    if (el) state.settings[key] = read(el);
    el?.addEventListener("input", () => { state.settings[key] = read(el); });
  };
  bind("subs", "subs", (el) => el.checked);
  bind("model", "model");
  bind("lang", "lang");
  bind("gpu", "gpu", (el) => el.checked);
  bind("translate", "translate", (el) => el.checked);
  bind("track_face", "track_face", (el) => el.checked);
  estimate();
}

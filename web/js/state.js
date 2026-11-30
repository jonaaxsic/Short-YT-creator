/** Única fuente de verdad del frontend, con ajustes persistidos en localStorage. */
const listeners = new Set();
const KEY = "shorts-settings";

const LEGACY_MODES = {
  "Por duración fija": { strategy: "sequential", tail: "drop" },
  "Partes iguales": { strategy: "sequential", tail: "uniform" },
  "Personalizado": { strategy: "sequential", tail: "short_last", use_range: true },
  "Automático": { strategy: "intelligent", tail: "short_last" }
};

function stored() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    return {};
  }
}

/** Migra ajustes guardados con los cuatro modos antiguos sin perderlos. */
function migrate(saved) {
  const settings = { ...(saved.settings || {}) };
  if (LEGACY_MODES[settings.mode]) Object.assign(settings, LEGACY_MODES[settings.mode]);
  if (settings.clip_len && !settings.clip_len_s) settings.clip_len_s = settings.clip_len * 60;
  return settings;
}

const saved = stored();

export const state = {
  src: "url",
  video: null,
  job: null,
  settings: {
    strategy: "sequential", tail: "short_last", clip_len_s: 120, smart_n: 8,
    use_range: false, start_s: 0, end_s: 0,
    subs: true, fast: false, gpu: false, model: "tiny", lang: "auto",
    translate: false, track_face: false,
    layout: "overlay", share: 45, cx: 0, cy: 60, cw: 28,
    ...migrate(saved)
  }
};

export function subscribe(listener) {
  listeners.add(listener);
  listener(state);
  return () => listeners.delete(listener);
}

export function update(patch) {
  Object.assign(state, patch);
  try {
    localStorage.setItem(KEY, JSON.stringify({ settings: state.settings }));
  } catch {
    /* almacenamiento bloqueado: la app sigue funcionando */
  }
  for (const listener of listeners) listener(state);
}

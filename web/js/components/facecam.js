/** Único recuadro verde: recorte real de la facecam sobre el video. */
import { api } from "../api.js";
import { state } from "../state.js";

const IDS = ["share", "cw", "cx", "cy"];

function even(value) {
  return Math.max(2, Math.floor(value / 2) * 2);
}

// Misma fórmula que app/services/clips.py:facecam_crop.
function faceBox(W, H, o) {
  const ow = even(Math.min(1080, Math.min(W, H)));
  const oh = even(Math.floor(ow * 16 / 9));
  const camH = even(Math.floor(oh * o.share / 100));
  const aspect = o.layout === "split" ? ow / camH : 1;
  const width = o.cw * o.share / 45;
  const fw = even(Math.min(Math.floor(W * width / 100), W));
  const fh = even(Math.min(Math.floor(fw / aspect), H));
  return {
    x: Math.min(Math.max(Math.floor(W * o.cx / 100), 0), W - fw),
    y: Math.min(Math.max(Math.floor(H * o.cy / 100), 0), H - fh),
    w: fw, h: fh
  };
}

export function mountFacecam() {
  const overlay = document.querySelector("#facecam-overlay");
  const video = document.querySelector("#preview-video");
  const face = overlay.querySelector(".cam-face");

  for (const style of document.querySelectorAll("#style-seg [data-style]")) {
    style.addEventListener("click", () => {
      state.settings.layout = style.dataset.style;
      for (const el of document.querySelectorAll("#style-seg [data-style]"))
        el.classList.toggle("active", el === style);
      paint();
    });
  }

  for (const id of IDS) {
    const slider = document.querySelector(`#${id}`);
    const output = slider.closest(".slider").querySelector("output");
    slider.style.setProperty("--attr-min", slider.min);
    slider.style.setProperty("--attr-max", slider.max);
    const sync = () => {
      slider.style.setProperty("--control-value", slider.value);
      const value = Number(slider.value);
      output.textContent = `${id === "cx" || id === "cy" ? value.toFixed(2) : value} %`;
      paint();
    };
    slider.addEventListener("input", () => {
      state.settings[id] = Number(slider.value);
      sync();
    });
    sync();
  }

  document.addEventListener("video-loaded", () => {
    paint();
    autoFrame();
  });
  video.addEventListener("loadedmetadata", paint);
  video.addEventListener("loadeddata", paint);
  window.addEventListener("resize", paint);

  async function autoFrame() {
    try {
      const box = await api.detectFacecam();
      if (!box?.found) return;
      for (const id of ["cw", "cx", "cy"]) {
        const slider = document.querySelector(`#${id}`);
        slider.value = box[id];
        slider.dispatchEvent(new Event("input"));
      }
    } catch {
      /* sin detección, el usuario ajusta a mano */
    }
  }

  function paint() {
    const W = Number(video?.videoWidth || state.video?.W || 0);
    const H = Number(video?.videoHeight || state.video?.H || 0);
    if (!W || !H || W <= H) {
      face.style.display = "none";
      return;
    }
    const bounds = overlay.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const scale = Math.min(bounds.width / W, bounds.height / H);
    const offsetX = (bounds.width - W * scale) / 2;
    const offsetY = (bounds.height - H * scale) / 2;
    const options = {
      cw: Number(state.settings.cw), cx: Number(state.settings.cx),
      cy: Number(state.settings.cy), share: Number(state.settings.share),
      layout: state.settings.layout
    };
    const crop = faceBox(W, H, options);
    face.style.left = `${offsetX + crop.x * scale}px`;
    face.style.top = `${offsetY + crop.y * scale}px`;
    face.style.width = `${crop.w * scale}px`;
    face.style.height = `${crop.h * scale}px`;
    face.style.aspectRatio = "auto";
    face.style.display = "block";
  }
}

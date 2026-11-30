/** Sliders del encuadre y superposición del recorte real sobre el video. */
import { state } from "../state.js";

const IDS = ["share", "cw", "cx", "cy"];

function even(value) {
  return Math.max(2, Math.floor(value / 2) * 2);
}

// Las mismas fórmulas que app/services/clips.py. Si cambian allí, cambian aquí.
function faceBox(W, H, o) {
  const fw = even(Math.min(Math.floor(W * o.cw / 100), Math.min(W, H)));
  return {
    x: Math.min(Math.max(Math.floor(W * o.cx / 100), 0), W - fw),
    y: Math.min(Math.max(Math.floor(H * o.cy / 100), 0), H - fw),
    w: fw, h: fw
  };
}

function gameBox(W, H, o) {
  const ow = even(Math.min(1080, Math.min(W, H)));
  const oh = even(Math.floor(ow * 16 / 9));
  const share = even(Math.floor(oh * o.share / 100));
  const gameH = o.layout === "split" ? oh - share : oh;
  const aspect = ow / gameH;
  let gw, gh;
  if (W / H > aspect) {
    gh = H; gw = Math.floor(H * aspect);
  } else {
    gw = W; gh = Math.floor(W / aspect);
  }
  gw = even(gw); gh = even(gh);
  return { x: Math.floor((W - gw) / 2), y: Math.floor((H - gh) / 2), w: gw, h: gh };
}

export function mountFacecam() {
  const overlay = document.querySelector("#facecam-overlay");
  const video = document.querySelector("#preview-video");
  const face = overlay.querySelector(".cam-face");
  const rect = overlay.querySelector(".cam-rect");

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
      state.settings[id] = value;
      output.textContent = `${id === "cx" || id === "cy" ? value.toFixed(2) : value} %`;
      paint();
    };
    slider.addEventListener("input", sync);
    sync();
  }

  document.addEventListener("video-loaded", paint);
  window.addEventListener("resize", paint);

  function place(element, box, offsetX, offsetY, scale) {
    element.style.left = `${offsetX + box.x * scale}px`;
    element.style.top = `${offsetY + box.y * scale}px`;
    element.style.width = `${box.w * scale}px`;
    element.style.height = `${box.h * scale}px`;
    element.style.aspectRatio = "auto";
    element.style.display = "block";
  }

  function paint() {
    const W = Number(video?.videoWidth || state.video?.W || 0);
    const H = Number(video?.videoHeight || state.video?.H || 0);
    if (!W || !H || W <= H) {
      face.style.display = "none";
      rect.style.display = "none";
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
    place(face, faceBox(W, H, options), offsetX, offsetY, scale);
    place(rect, gameBox(W, H, options), offsetX, offsetY, scale);
  }
}

/** Origen del video: URL o un único control de Archivo, con progreso de subida. */
import { api } from "../api.js";
import { state, update } from "../state.js";

export function mountSource() {
  const text = document.querySelector("#source-input");
  const file = document.querySelector("#file-input");
  const fileDrop = document.querySelector("#file-drop");
  const fileName = document.querySelector("#file-name");
  const localPath = document.querySelector("#local-path");
  const localInput = document.querySelector("#local-path-input");
  const quality = document.querySelector("#quality");
  const button = document.querySelector("#load-btn");
  const message = document.querySelector("#load-msg");
  const progressBox = document.querySelector("#load-progress");
  const fill = document.querySelector("#load-bar-fill");
  const progressText = document.querySelector("#load-progress-text");
  const cancelLoad = document.querySelector("#cancel-load-btn");
  let timer = null;
  let chosen = null;

  function showSrc(src) {
    update({ src });
    for (const el of document.querySelectorAll("#src-seg [data-src]"))
      el.classList.toggle("active", el.dataset.src === src);
    text.classList.toggle("hidden", src !== "url");
    fileDrop.classList.toggle("hidden", src !== "file");
    localPath.classList.toggle("hidden", src !== "file");
    quality.disabled = src !== "url";
  }

  function chooseFile(selected) {
    if (!selected) return;
    chosen = selected;
    fileName.textContent = selected.name;
  }

  for (const option of document.querySelectorAll("#src-seg [data-src]")) {
    option.addEventListener("click", () => showSrc(option.dataset.src));
  }
  file.addEventListener("change", () => chooseFile(file.files[0]));
  for (const event of ["dragenter", "dragover"]) {
    fileDrop.addEventListener(event, (e) => {
      e.preventDefault();
      fileDrop.classList.add("over");
    });
  }
  for (const event of ["dragleave", "drop"]) {
    fileDrop.addEventListener(event, (e) => {
      e.preventDefault();
      fileDrop.classList.remove("over");
    });
  }
  fileDrop.addEventListener("drop", (e) => chooseFile(e.dataTransfer.files[0]));

  async function poll() {
    try {
      const info = await api.loadProgress();
      if (!info.active) return;
      fill.style.width = `${info.percent}%`;
      progressText.textContent = info.message;
    } catch {
      /* una lectura fallida no debe romper la carga */
    }
  }

  cancelLoad.addEventListener("click", async () => {
    await api.cancelLoad();
    progressText.textContent = "Cancelando...";
  });

  button.addEventListener("click", async () => {
    message.textContent = "";
    button.disabled = true;
    progressBox.classList.remove("hidden");
    fill.style.width = "0%";
    progressText.textContent = "Preparando...";
    if (state.src === "url") timer = setInterval(poll, 400);
    try {
      let data;
      if (state.src === "url") {
        data = await api.load("url", text.value.trim(), quality.value);
      } else if (localPath.open && localInput.value.trim()) {
        data = await api.load("path", localInput.value.trim());
      } else {
        if (!chosen) throw new Error("Selecciona un archivo o usa una ruta local.");
        const uploaded = await api.uploadWithProgress(chosen, (percent) => {
          fill.style.width = `${percent}%`;
          progressText.textContent = `Subiendo ${percent}%`;
        });
        data = await api.load("path", uploaded.path);
      }
      update({ video: data });
      message.textContent = `${data.name} · ${data.quality}`;
      document.dispatchEvent(new Event("video-loaded"));
    } catch (error) {
      message.textContent = error.message;
    } finally {
      clearInterval(timer);
      timer = null;
      progressBox.classList.add("hidden");
      button.disabled = false;
    }
  });

  showSrc(state.src);
}

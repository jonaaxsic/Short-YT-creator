# Changelog

## Unreleased — refactor compatible

- **Antes de tocar nada**: tests de caracterización del planificador, del
  despacho de `jobs.generate`, de la huella de caché y del recorte de la facecam.
- **Seguridad**: `safe_join` en subida y reproducción, guard de `Host`/`Origin`,
  esquema validado de ajustes, límites de subida, rangos HTTP completos (incluido
  `bytes=-N`, 416 y MIME real) y logging a archivo rotativo. Streamlit eliminado.
- **Modos**: los cuatro modos pasan a ser alias compatibles de dos ejes:
  rango (mm:ss) y duración de clip (mm:ss, hasta 5 min), con estrategia
  Secuencial/Inteligente. `POST /api/plan` devuelve el conteo exacto.
- **Comportamiento visible**: el último tramo se incluye en vez de descartarse;
  `track_face` viene desactivado para no sobrescribir el encuadre manual.
- **Facecam**: el preview dibuja el recorte real en píxeles del video y el
  recorte se calcula en una sola función compartida con el render.
- **Subtítulos**: en pantalla dividida se renderizan en una franja delgada
  centrada en la unión, con caja semitransparente para no tapar ninguna mitad.
- **Calidad**: CI con `ruff` + `pytest`, README único en español y textos de la
  interfaz actualizados.

### Compatibilidad

`jobs.generate(job_id, s)` conserva su firma y acepta `mode`, `clip_len` en
segundos, `n`, `start_s`/`end_s`, `fast`/`expres`. Ningún endpoint se eliminó.
Los ajustes guardados con los modos antiguos se migran automáticamente.

### Diferido

Migración a FastAPI, contrato `/api/sources`, SQLite, SSE, rewrite del store
frontend y cambio del motor de traducción.

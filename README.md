# Generador de Shorts 9:16

Convierte un video largo en clips verticales listos para publicar, con facecam,
subtítulos animados y render local con ffmpeg. Sin build de frontend: Python y
módulos ES nativos.

## Uso

1. En Windows, haz doble clic en `iniciar.bat`. Crea el entorno la primera vez,
   arranca el servidor y abre `http://127.0.0.1:8502` en el navegador.
2. Carga el video desde **URL**, **Archivo** (ruta local) o **Subir**.
   Calidades: 2160p, 1440p, 1080p, 720p o **Mejor disponible**.
3. Elige la estrategia:
   - **Secuencial**: recorre el video (o el rango) en orden.
   - **Inteligente**: elige los mejores momentos con la curva de audio.
4. Escribe la duración de cada clip en `mm:ss` (presets de 15 s a 5 min) y, si
   quieres, marca **Usar solo un rango del video** e indica `Desde` / `Hasta`.
   El número de clips que ves lo calcula el backend, no la interfaz.
5. Ajusta la facecam con los sliders. El recuadro verde es el recorte real;
   el azul muestra la región que termina en la pantalla de juego.
6. Pulsa **Generar clips**. Reproduce o descarga cada resultado desde la rejilla.

Los clips quedan en `salida/`. El modo inactividad detiene la API tras 10 min
sin uso; la página ofrece **Reactivar servicio**.

### Opciones avanzadas

- **Repartir el resto entre todos los clips**: en vez de añadir un último clip
  corto, divide el sobrante entre todos (antes se llamaba "Partes iguales").
- **Seguir el rostro del streamer**: desactivado por defecto para que tu ajuste
  manual no se sobrescriba. Si lo activas, el detector corre por clip.
- **Traducir subtítulos al español**: usa un servicio de terceros; actívalo solo
  si aceptas enviar el texto fuera de tu equipo.

## Requisitos

- Python 3.11 o superior.
- Node.js 22 recomendado para algunas descargas de YouTube con yt-dlp.
- ffmpeg se resuelve automáticamente vía `imageio-ffmpeg` si no está en el PATH.

## Desarrollo

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check
```

Los tests de caracterización fijan el comportamiento del planificador y del
render antes de cualquier refactor. La configuración de lint está en `ruff.toml`.

## Seguridad y uso responsable

El servidor escucha en `127.0.0.1` por defecto y solo acepta peticiones de hosts
locales. Las rutas de archivo locales están desactivadas en Docker
(`ALLOW_LOCAL_PATH=0`). Descarga solo contenido propio o con permiso: la
responsabilidad de uso de yt-dlp es del usuario.

## Cambios recientes

Ver `CHANGELOG.md`.

# Lumbre para Omarchy

Lumbre es el proyecto. Astra es el nombre predeterminado de la asistente. El comando principal es `lumbre`. Usa `lumbre --help` para ver sus opciones. El código se instala como plugin de barra con el identificador `lumbre.assistant`.

## Instalación

Se necesita Omarchy con Quickshell y Hyprland Lua, Voxtype instalado y activo, PipeWire, Python 3.11 o posterior con PyGObject, GTK 4 y gtk4-layer-shell, webrtc-audio-processing-1, curl y uv o venv con pip. La visión utiliza grim y slurp. Instala y autentica una CLI compatible antes de elegirla. El plugin no gestiona credenciales.

En el gestor de plugins de Omarchy, añade la URL Git del repositorio, activa Lumbre y elige una posición en la barra. Para instalar desde una copia Git local, ejecuta desde la raíz del proyecto:

```bash
omarchy plugin add "$PWD" --enable
```

Al activar el widget se abre la bienvenida. Elige nombre, frase, idioma, proveedor, modelo y atajos. Guardar descarga Vosk y el modelo local seleccionado si faltan, crea el servicio de usuario y añade las combinaciones a un bloque propio de `~/.config/hypr/bindings.lua`. Los atajos admiten modificadores y una letra, número o F1–F12. Comprueba que estén libres. El instalador comprueba las asignaciones literales del archivo personal. La actualización conserva los ajustes y los modelos fuera del plugin.

El idioma controla la activación y la preferencia de respuesta en español o inglés. Configura la transcripción del micrófono en Voxtype. La interfaz de ajustes sigue el idioma del sistema en español o inglés.

## Uso

**Ctrl + Alt + A** inicia y termina una consulta. **Ctrl + Alt + C** abre la conversación continua. Espera al indicador de escucha antes de hablar. Despídete o repite el atajo para salir.

## Prueba estas frases

- «Mira este error en pantalla y explícame por dónde empezar». Arrastra para seleccionar la zona que enviarás al proveedor configurado. Esc cancela. La selección se elimina después del análisis. La respuesta visual solo ofrece texto.
- «Baja el brillo al 40 % y pausa la música». El brillo depende del monitor y el reproductor debe admitir MPRIS.
- «Mueve la ventana al escritorio dos». También puedes cambiar el foco por dirección o alternar la pantalla completa.
- «Recuerda que prefiero respuestas cortas y que me tutees». «¿Qué preferencias tienes guardadas?». «Borra todas mis preferencias».
- «Guarda una rutina llamada estudio que abra Chrome y deje el volumen al 20 %». «Activa estudio». «Elimina la rutina estudio». Una rutina admite hasta seis controles de escritorio o aperturas de aplicaciones.
- «Añade revisar el informe a mis tareas». «¿Qué tengo pendiente?». «Marca como hecha la tarea del informe».
- «Recuérdame estirar en 30 minutos». Omarchy envía una notificación puntual. Los temporizadores duran hasta siete días como máximo y pueden perderse al cerrar sesión o reiniciar. Puedes consultarlos con `omarchy reminder show`.

## Datos y servicios

El dictado se transcribe con Voxtype. Cada petición envía al proveedor configurado el texto, el historial reciente (12 turnos, caduca tras 30 minutos sin actividad), catálogo de aplicaciones, fecha, preferencias, tareas y rutinas. El perfil se guarda en `~/.local/state/astra/profile.json` y el historial temporal en `$XDG_RUNTIME_DIR/astra/conversation.json`. Evita guardar secretos o seleccionar información privada. La respuesta al análisis de pantalla puede figurar en el historial.

## Activación por voz

El servicio de usuario `astra-wake.service` arranca con la sesión gráfica. Espera la frase con Vosk local. Di «Oye, Astra», espera al panel y habla. Al despedirte vuelve a esperar la frase. Bloquear la pantalla suspende el detector. El reconocimiento puede producir falsas activaciones.

Pulsa la llama de la barra para pausar o reanudar la activación por voz. La pausa se guarda entre sesiones. Los atajos manuales siguen disponibles. Un signo de exclamación indica que el detector necesita atención. Pasa el ratón por encima para consultar el estado.

## Configuración

Haz clic derecho en la llama o abre `lumbre settings`. Para ajustes avanzados, edita `~/.config/lumbre/config.toml` o usa estos ejemplos de forma individual.

```bash
lumbre name Pepito
lumbre phrase "Hola, {name}"
lumbre provider claude
lumbre provider gemini
lumbre provider codex
lumbre model ""
lumbre check
lumbre status
lumbre pause
lumbre resume
```

El patrón predeterminado es `Oye, {name}`. El detector vuelve a leerlo en reposo. El panel adopta el nombre al abrirse y las consultas leen el proveedor al empezar cada turno. Para recuperar el nombre y patrón originales usa `lumbre name Astra` y `lumbre phrase "Oye, {name}"`. Vosk necesita de dos a seis palabras conocidas por el modelo elegido. Si tu nombre no figura en su vocabulario, especifica frases completas de sonido parecido en `aliases`.

Cada proveedor usa su propia CLI instalada y autenticada. Configura su ruta en `[executables]` si hace falta. `model = ""` usa el modelo por defecto de cada CLI. Si eliges uno concreto, revisa su compatibilidad al cambiar de proveedor. Si necesitas una versión de Gemini con mise, añade `mise_version` en la sección `[gemini]`. El proveedor elegido recibe también el contexto de turnos anteriores y las preferencias. Su política de retención puede variar. No hay reenvío automático a otro proveedor.

La síntesis de voz sigue apagada. En el TOML, `voice = "off"` mantiene el texto. El valor `"edge"` envía las respuestas individuales a Microsoft para sintetizarlas con Edge TTS. El valor `"local"` usa el motor Piper o espeak-ng. La conversación continua siempre responde por escrito.

## Diagnóstico

Comprueba la configuración con `lumbre check` y el detector con `lumbre status`. El estado `legacy` significa que otra instancia tiene el bloqueo. Ciérrala con Ctrl+C. El registro del servicio se consulta con `journalctl --user -u astra-wake.service -n 25`. Para ejecutar las pruebas desde la raíz usa `python -B -m unittest discover -s tests`. Valida el manifiesto con `omarchy plugin validate .`.

## Actualización y retirada

Usa `omarchy plugin update lumbre.assistant` para actualizar desde el repositorio de origen. Para una retirada limpia, ejecuta primero `lumbre uninstall` y luego elimina el plugin desde Omarchy. El primer paso retira los atajos, el enlace del comando y el servicio. El segundo elimina el código. Los ajustes, el perfil y los modelos se conservan. Si solo retiras el widget, el detector sale al comprobar la barra y quedan los archivos de integración. Para reactivar después de desinstalar, abre los ajustes con clic derecho y guarda de nuevo.

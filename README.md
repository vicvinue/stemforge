# StemForge

**Separa cualquier canción en sus pistas —voz, batería, bajo, guitarra, piano…— y practica con ellas.**
Incluye un mezclador multipista con volumen y paneo por pista, BPM, metrónomo con cuenta previa, cambio de tono y exportación de la mezcla. Gratis, para
**Mac con Apple Silicon** y **Windows 10/11**. Todo se procesa en tu computador: tus canciones no se suben a
ningún sitio.

**[⬇ Descargar la última versión](https://github.com/vicvinue/stemforge/releases/latest)** (por torrent) · versión 0.5.1

![StemForge: cola de trabajos con una canción separándose y otra lista](docs/screenshots/cola.png)

<p align="center"><em>Elige el tipo de separación a la izquierda y sigue el progreso de cada canción a la derecha.</em></p>

![StemForge: el mezclador multipista con las pistas separadas, la cuenta previa, el metrónomo y la voz dividida en dos clips](docs/screenshots/mezclador.png)

<p align="center"><em>El mezclador: cada pista en su carril, con volumen, paneo, BPM, cuenta previa y edición en clips.</em></p>

<sub>Capturas hechas con una canción de demostración sintética.</sub>

## Descargar e instalar

Los instaladores se descargan **por torrent**. En la [página de descargas](https://github.com/vicvinue/stemforge/releases/latest)
elige el de tu equipo y abre su **enlace magnet** o su archivo **`.torrent`** con un programa de torrents
(por ejemplo [qBittorrent](https://www.qbittorrent.org) o [Transmission](https://transmissionbt.com), gratis):

| Tu equipo | Torrent |
|---|---|
| Mac con Apple Silicon (M1, M2, M3, M4…) | `StemForge-<versión>.dmg` |
| Windows con tarjeta gráfica NVIDIA compatible ([¿cuáles?](#gpu-nvidia-compatibles-windows)) | carpeta `StemForge-<versión>-CUDA` (trae el `.exe` y el `.bin`) |
| Cualquier otro Windows | `StemForge-<versión>-Setup.exe` |

Las notas de cada versión traen también el SHA-256 de cada archivo, por si quieres comprobarlo.

### Mac

1. Abre el `.dmg` y arrastra **StemForge** a la carpeta **Aplicaciones**.
2. La primera vez, macOS dirá que no puede comprobar el desarrollador (la app no está notarizada por Apple).
   Ve a **Ajustes del Sistema → Privacidad y seguridad** y pulsa **Abrir igualmente**. Solo hace falta una vez.

Requiere macOS 13 o posterior en un Mac con Apple Silicon (no funciona en Mac con Intel). Usa la GPU del Mac.

### Windows

1. Ejecuta el instalador. No pide permisos de administrador.
2. La primera vez, Windows SmartScreen puede avisar porque el instalador no está firmado:
   pulsa **Más información → Ejecutar de todas formas**.
3. Abre **StemForge** desde el menú Inicio.

**Versión NVIDIA (CUDA):** el torrent trae una carpeta con dos archivos (`.exe` y `.bin`); ejecuta el
`.exe` desde esa carpeta, sin separarlos. Solo necesita el driver de NVIDIA al día. La versión normal funciona en cualquier PC,
pero es más lenta.

Requiere Windows 10 (versión 1809 o posterior) u 11, de 64 bits.

> **La primera vez que uses cada tipo de separación** StemForge descarga sus modelos de inteligencia
> artificial (entre 0,5 y 0,7 GB cada uno, aprox.). Necesitas conexión a internet y algo de paciencia esa
> primera vez; después ya no se vuelven a descargar.

## Cómo se usa

1. **Arrastra una o varias canciones** a la ventana (o haz clic en el recuadro para elegirlas).
   Acepta MP3, WAV, FLAC, M4A, AAC, OGG, AIFF, OPUS, WMA y MP4.
2. **Elige el tipo de separación** (de menor a mayor calidad):

   | Tipo | Pistas que obtienes | Tiempo aprox. por canción de 4 min* |
   |---|---|---|
   | 6 Stems · Demucs 6s | Voz, Batería, Bajo, Guitarra, Piano, Otros, Instrumental | ≈ 1 min |
   | 4 Stems · Rápido | Voz, Batería, Bajo, Otros, Instrumental | < 1 min |
   | 6 Stems · Guitarra y Piano | Voz, Batería, Bajo, Guitarra, Piano, Otros, Instrumental | ≈ 3 min |
   | 4 Stems · Alta calidad | Voz, Batería, Bajo, Otros, Instrumental | ≈ 5 min |
   | Instrumental + Voz | Voz, Instrumental (la mejor calidad para karaoke) | ≈ 8 min |
   | Ultra · Ensemble | Voz, Batería, Bajo, Guitarra, Piano, Otros, Instrumental | ≈ 20 min |

   <sub>* En un Mac M1 Pro con calidad *Equilibrada*. En Windows sin GPU NVIDIA puede tardar varias veces más.</sub>

3. **Elige qué extraer:** «Todo» o solo las pistas que necesites (por ejemplo, solo Voz y Bajo; así es más
   rápido). Opcionalmente:
   - **Batería por piezas:** divide la batería en Bombo, Caja, Toms, Hi-Hat, Ride y Crash.
   - **Mezclar la selección:** además de cada pista por separado, crea un archivo con las pistas elegidas
     sumadas, por ejemplo `Canción - Mezcla (Voz + Bajo).wav`.
4. **Opciones:**
   - **Calidad:** *Equilibrada* (recomendada) o *Máxima* (algo mejor, pero tarda el doble).
   - **Formato:** WAV o FLAC (máxima calidad) o MP3 (archivos más livianos).
   - **Carpeta de salida:** dónde se guardan los resultados (por defecto, *Música › StemForge*).
5. Pulsa **«Agregar a la cola y separar»**. Las canciones se procesan de a una; puedes seguir agregando más
   o cancelar cualquiera.
6. Cuando una canción esté lista: **Abrir en el mezclador** la carga en el mezclador, **Abrir en Finder / en
   el Explorador** muestra los archivos y **Descargar ZIP** los entrega todos juntos.

## El mezclador

Está en su propia pestaña, **Mezclador** (arriba, junto a **Separador**), y ocupa toda la ventana, como una
sesión multipista de un editor de audio: cada pista en su carril con su forma de onda, una regla con compases y
tiempo, y el cursor de reproducción recorriendo todas a la vez. Sin nada abierto, muestra las canciones
separadas en esta sesión y el botón **Abrir carpeta con pistas…** para cargar una sesión anterior (también las
versiones guardadas en otro tono).

- **Transporte:** ir al inicio, detener (si ya está detenido, vuelve al inicio) y reproducir/pausa. El display
  muestra la posición, el compás y pulso, y el BPM. Haz clic o arrastra en la regla, o haz clic en un carril,
  para mover el cursor.
- **Cada pista** tiene **M** (silenciar), **S** (solo), **volumen** en dB (de −∞ a +3,5 dB) y **paneo** de
  izquierda a derecha. Doble clic en un control lo devuelve a su valor inicial.
- **Zoom:** botones **− / Todo / +** o **⌘/Ctrl + rueda** (pellizco en el trackpad), hasta ver la forma de onda
  muestra a muestra (¼ ms por píxel). Con zoom, desplázate con la barra inferior o deslizando de lado, y la vista
  sigue al cursor mientras suena.
- **Editar en clips (como en un DAW):** cada pista empieza como un clip con la canción entera, y se edita
  sin tocar los archivos de audio.
  - **Seleccionar:** clic en un clip. **⌘/Ctrl + clic** o **⇧ + clic** agrega o quita clips de la selección.
    Clic en el nombre de la pista selecciona todos sus clips. **⌘/Ctrl + A** selecciona todo y **Esc** quita la
    selección.
  - **Mover / calzar al compás:** arrastra un clip seleccionado y se mueven todos los seleccionados. Con el
    **imán** (botón junto al zoom), el punto que agarras se pega al pulso, al compás o, con zoom, a la
    semicorchea. Mantén **⌥/Alt** para moverlo libre. **←** / **→** lo afinan 10 ms (con **⇧**, 1 ms).
  - **Dividir** (tijera o **⌘/Ctrl + K**): corta en el cursor los clips seleccionados o, si no hay selección,
    todas las pistas.
  - **Eliminar** (papelera, **Supr** o **⌫**): quita los clips seleccionados y deja silencio en su lugar.
  - **Deshacer / Rehacer:** **⌘/Ctrl + Z** y **⇧⌘/Ctrl + Z** (o los botones ↶ ↷).
  - Una pista editada muestra una etiqueta en su cabecera (por ejemplo `+12 ms` o `3 clips`). Un clic en ella
    la deja otra vez entera y sin mover. **Volver a 0** (en la barra de estado) devuelve a su lugar los clips
    seleccionados.
  - La edición se guarda en la carpeta de la canción (`stemforge.json`): al abrirla de nuevo sigue igual. Se
    aplica al reproducir, a la mezcla exportada y a las versiones guardadas en otro tono.
- **Cuenta previa (Cuenta 2):** la sesión empieza con **2 compases de cuenta (8 clics)** al tempo de la
  canción, y la música entra en el pulso siguiente. Se ve al comienzo de la pista del metrónomo y en la regla
  (compases −2 y −1), y **se incluye al exportar la mezcla**. Suena aunque el metrónomo esté silenciado (con su
  volumen y paneo). Si empiezas a reproducir a mitad de canción, también cuenta 2 compases antes de entrar. Se
  activa o desactiva con el botón. Los archivos de las pistas no cambian.
- **Tempo:** el BPM y los pulsos se detectan automáticamente; los compases de la regla se cuentan en 4/4 desde
  el primer pulso.
- **Metrónomo:** una pista más, con un clic en cada pulso de la canción (sigue sus cambios de tempo).
  Aparece silenciado: pulsa **M** para oírlo. También se guarda como archivo junto a las demás pistas
  (`Canción - Metrónomo.wav`), listo para usar en tu programa de música.
- **Tono:** sube o baja hasta **5 semitonos** con **−** y **+**, sin cambiar la velocidad. La batería y el
  metrónomo no se transponen. Si te gusta cómo quedó, **Guardar versión** guarda todas las pistas con ese
  tono en una carpeta nueva dentro del proyecto (por ejemplo `Tono +2 semitonos`).
- **Exportar mezcla:** guarda en la carpeta de la canción un archivo con la mezcla **tal como suena**: volumen
  y paneo de cada pista, las silenciadas (**M**) quedan fuera, con **S** solo entran las pistas en solo, y en
  el tono elegido, con la cuenta previa al comienzo si está activada. Se llama, por ejemplo,
  `Canción - Mezcla con cuenta (Voz + Bajo).wav` (en el mismo formato que las pistas) y nunca reemplaza una mezcla anterior. Si la suma satura, el volumen general se
  baja lo justo. **Mostrar** la señala en el Finder o el Explorador.

## Dónde quedan los archivos

Cada canción tiene su propia carpeta dentro de la carpeta de salida (por defecto *Música › StemForge*):

```
Música/StemForge/
  Mi canción [4 Stems · Alta calidad]/
    Mi canción - Voz.wav
    Mi canción - Batería.wav
    Mi canción - Bajo.wav
    Mi canción - Otros.wav
    Mi canción - Instrumental.wav
    Mi canción - Metrónomo.wav
    Mi canción - Mezcla (Voz + Bajo).wav   ← solo si exportaste una mezcla desde el mezclador
    stemforge.json               ← datos de la separación (BPM, ajustes…): no lo borres
    Tono +2 semitonos/           ← solo si guardaste una versión en otro tono
```

## Actualizaciones

StemForge avisa cuando hay una versión nueva. Pulsa **Actualizar** y luego **Reiniciar ahora**: normalmente
se descarga menos de 1 MB y se conserva todo (modelos, ajustes y canciones). También puedes buscar a mano con
**Buscar actualizaciones**, en el pie de la ventana; la casilla **«al abrir»** activa o desactiva la búsqueda
automática. Nunca se instala nada mientras haya canciones procesándose.

Si una versión nueva necesita reinstalar la app completa (pasa pocas veces), el aviso lo dice y **Novedades**
abre la página con sus torrents. Si tienes una versión anterior a la 0.3.0, instala la última a mano una vez;
desde ahí se actualiza sola.

### GPU NVIDIA compatibles (Windows)

La versión CUDA de Windows aprovecha la tarjeta gráfica NVIDIA y es mucho más rápida. **Solo necesita el
driver de NVIDIA** (serie 580 o posterior); no hay que instalar nada más.

| Tarjeta gráfica | ¿Se acelera? |
|---|---|
| GeForce RTX 50xx, 40xx, 30xx y 20xx | ✅ Sí |
| GeForce GTX 16xx (p. ej. GTX 1650 o 1660) | ✅ Sí |
| Profesionales: Quadro RTX, RTX A-series, RTX Ada, RTX PRO | ✅ Sí |
| GeForce GTX 10xx, GTX 9xx y anteriores, Titan V | ❌ No: usa la versión normal |
| AMD Radeon, Intel Arc o gráficos integrados | ❌ No: usa la versión normal |

Arriba a la derecha, la app muestra qué está usando: **«GPU NVIDIA (CUDA) ✓»** si aprovecha la tarjeta.
Si dice **«CPU · versión sin CUDA»**, tienes una NVIDIA pero instalaste la versión normal; si dice
**«CPU · GPU NVIDIA no disponible»**, actualiza el driver (pasa el ratón por encima para ver el motivo).
En un PC sin NVIDIA compatible conviene la versión normal: pesa ≈ 270 MB en vez de ≈ 2 GB.

## Preguntas frecuentes

**¿Mis canciones se suben a internet?**
No. Todo se procesa en tu computador. StemForge solo se conecta para descargar los modelos (la primera vez)
y para buscar actualizaciones.

**La primera separación tarda mucho y la barra se ve con rayas amarillas.**
Dice «Descargando modelo…»: está bajando los modelos de ese tipo de separación. Pasa una sola vez.

**¿Qué tipo de separación elijo?**
Para practicar un instrumento, *4 Stems · Alta calidad* o *6 Stems · Guitarra y Piano*. Para karaoke o
para quitar la voz, *Instrumental + Voz*. Si tienes prisa, *4 Stems · Rápido*.

**El BPM no coincide con el que conozco.**
Es una estimación automática. En canciones con cambios de tempo puede variar, y a veces sale al doble o a la
mitad del valor «oficial». El metrónomo igual sigue los pulsos reales de la canción.

**¿Cómo desinstalo StemForge?**
En Mac, arrastra StemForge desde Aplicaciones a la papelera; los modelos y ajustes quedan en
`~/Library/Application Support/StemForge` por si quieres borrarlos también. En Windows, desinstálalo desde
*Configuración › Aplicaciones*; te preguntará si quieres borrar también los modelos. Tus canciones separadas
nunca se borran.

**¿Puedo compartir StemForge con otras personas?**
Sí: comparte el enlace a la [página de descargas](https://github.com/vicvinue/stemforge/releases/latest).
Seguir sembrando el torrent después de descargarlo ayuda a que otros lo bajen más rápido. No subas los
instaladores ni la app a otros sitios, y no la vendas: la [licencia](LICENSE) no lo permite.

**Encontré un problema.**
Cuéntalo en [Issues](https://github.com/vicvinue/stemforge/issues) y, si puedes, adjunta el registro de la
app: `~/Library/Logs/StemForge.log` (Mac) o `%LOCALAPPDATA%\StemForge\logs\StemForge.log` (Windows).

## Créditos y licencias

StemForge es obra de [vicvinue](https://github.com/vicvinue). Puedes usarlo gratis, también con fines
profesionales, pero no redistribuirlo, venderlo ni publicar versiones modificadas: ver la [licencia](LICENSE).

Usa estos proyectos y modelos de código abierto, cada uno con su propia licencia:

- [python-audio-separator](https://github.com/nomadkaraoke/python-audio-separator) (MIT) — motor de inferencia de modelos UVR.
- [Demucs](https://github.com/facebookresearch/demucs) (MIT) — Meta AI.
- [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) (MIT) — modelos MDX/VR.
- Pesos de modelos: BS-Roformer (viperx), MelBand Roformer (Kimberley Jensen), MelBand Big Beta 4 (unwa),
  BS-Roformer (Gabox), BS-Roformer SW (jarredou), MDX23C DrumSep (aufr33 & jarredou).
  Cada modelo tiene su propia licencia; revísalas antes de cualquier uso que no sea personal.

---

¿Quieres reportar un problema o proponer mejoras? Mira [cómo contribuir](CONTRIBUTING.md).

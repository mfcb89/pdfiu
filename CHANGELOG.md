# Historial de cambios / Changelog

Todos los cambios relevantes de PDFiu se documentan en este archivo.
El formato se basa en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa versionado semántico (`MAJOR.MINOR.PATCH`).

## [1.1.0] - 2026-12-26

### Añadido / Added
- **Detectar datos privados automáticamente** (en Proteger → Censurar datos y en el panel de búsqueda): localiza sin conexión 21 tipos de datos y 96 clases por país, idioma o documento. Una sola ventana agrupa cada dato con las veces que sale, muestra cada aparición en su página y recuerda los tipos que no quieres censurar. También encuentra las formas abreviadas de un nombre, lee las páginas escaneadas y permite añadir un texto que falte.
- **Comprobación de la copia censurada:** al guardarla, PDFiu busca los textos marcados y avisa si alguno aún se puede leer.
- **Censurar un texto en todo el documento:** marca un nombre en todas las páginas donde aparece. Un clic sobre una marca la quita.
- **Resumir con IA** en un panel junto al documento, con enlaces a cada página, y ayuda de la IA al buscar datos privados. Son opcionales y funcionan con el servicio que configures: OpenAI, OpenRouter, NVIDIA, OpenCode Zen, Ollama o cualquier otro compatible. La clave se guarda en el almacén de credenciales del sistema.
- **Novedades:** tras una actualización importante, PDFiu enseña una vez lo nuevo en tarjetas con capturas. También está en Ayuda → Novedades….
- **Visita guiada:** el anexo de ejemplo es ahora un contrato con datos inventados para probar la censura. La visita y la guía incluyen también Resumir con IA.
- Tutorial para usar la IA sin internet con Ollama, enlazado desde Configurar IA.
- **Aviso de texto oculto** al resumir: PDFiu indica si el PDF contiene texto que no se ve en la página y que podría manipular la respuesta de la IA.

### Cambiado / Changed
- Al guardar una copia (censurada, protegida, comprimida, firmada, PDF/A, impresa o con páginas extraídas), PDFiu la abre en su pestaña y lo indica con un cartel durante unos segundos.
- «Preparar copia para compartir» pasa a llamarse **Guardar copia para enviar**. La documentación decía que quitaba los metadatos, pero nunca lo hizo: guarda una copia igual y la deja en el portapapeles.

### Corregido / Fixed
- **Seguridad:** la copia censurada elimina la copia oculta del texto que llevan algunos PDF, como los burofaxes de Correos. Antes seguía dentro del archivo y otros lectores la dibujaban como manchas en el margen.
- La búsqueda de datos privados ya no une un nombre en inglés con la palabra de la línea siguiente.
- La búsqueda de datos privados reconoce las direcciones españolas partidas entre dos líneas, como «Calle del / Almendro, 14».
- Buscar y copiar ya no devuelven dos veces el texto de esos PDF.

## [1.0.5] - 2026-12-25

### Añadido / Added
- Aviso al iniciar, como máximo una vez por semana, si PDFiu no es el lector de PDF predeterminado de Windows. Abre la página de Configuración de PDFiu y se puede desactivar en Preferencias.

### Corregido / Fixed
- **Seguridad:** la copia censurada podía conservar dentro del archivo imágenes de la página censurada cuando varias páginas compartían recursos. Conviene repetir las censuras hechas con versiones anteriores sobre PDF con imágenes.
- Manchas de letras en el margen izquierdo en PDF que esconden una copia del texto con anchura cero (por ejemplo, burofaxes de Correos).
- Cierres inesperados al usar otra ventana durante OCR, búsqueda o compresión.
- Doble página: ya se puede avanzar más allá de la primera pareja de páginas, y con varias páginas en pantalla «siguiente» ya no salta ninguna.
- La pestaña de un PDF recién abierto aparece y se marca al momento.
- Un TIFF de varias páginas se convertía repitiendo la última.
- Un PDF abierto en PDFiu (hasta 64 MB) ya no impide que otro programa lo sobrescriba.
- Eliminar anotaciones o superficies en PDF firmados o protegidos, cerrar un PDF con una segunda vista abierta y mantener el orden de las pestañas.
- Extraer, dividir, proteger o comprimir un PDF firmado ya no copia firmas rotas.
- Reordenar, girar o borrar páginas conserva capas y adjuntos.
- Firma visual derecha en páginas giradas, unión de formularios con campos iguales, respuestas fijadas en su sitio y colores CMYK al comprimir.
- Las copias de recuperación ya recuperadas se borran del disco.

### Rendimiento / Performance
- El zoom con la rueda dibuja una sola vez al terminar, y los planos grandes no se vuelven a leer en cada tesela ni en cada banda de impresión.
- Cambiar de página ya no relee el formulario, los enlaces ni reconstruye las pestañas.

## [1.0.4] - 2026-12-15

### Corregido / Fixed
- Soporte para firmar PDFs con secciones de referencias cruzadas híbridas (`/XRefStm`) y tablas `xref` no estrictas (como generaciones huérfanas o entradas libres con generación `0`), tanto en 1 página como en múltiples páginas y lotes: los PDFs sin firmar se normalizan automáticamente para validación PAdES estricta y los PDFs híbridos ya firmados se contrafirman sin invalidar las firmas previas.

## [1.0.3] - 2026-12-12

### Añadido / Added
- Comprobación semanal de actualizaciones en segundo plano (`updates.json`) con barra superior no bloqueante, aislamiento completo del paquete de Microsoft Store y pruebas automatizadas (`test_release_info.py`, `test_startup.py`, `test_updates.py`).

### Cambiado / Changed
- Arranque más rápido mediante `pdfiu_bootstrap.py`, pantalla inicial temprana, tema aplicado antes de construir widgets, iconos SVG según el escalado real de pantalla e importaciones diferidas.
- Soporte SSL con `certifi` y mejoras de compatibilidad en macOS.

## [1.0.2] - 2026-12-12

### Corregido / Fixed
- Corrección integral del copiado de texto con `Ctrl+C` (limpieza de caracteres invisibles, marcadores `U+FFFE` en palabras partidas por guion, saltos de línea sueltos, viñetas PUA, ligaduras y normalización NFC), selección por arrastre/doble y triple clic/páginas rotadas, aislamiento del foco en campos de texto y escritura fiable en el portapapeles de Windows.

## [1.0.1] - 2026-12-11

### Añadido / Added
- Conversión directa de imágenes a PDF mediante arrastrar y soltar, «Abrir con» y menú contextual del Explorador de Windows.

### Corregido / Fixed
- Manejo de botones de radio y casillas AcroForm, cierres inesperados en editores en línea, fluidez al rellenar formularios, alineación vertical y descarte permanente de sesiones de recuperación rechazadas.

## [1.0.0] - 2026-12-03

### Añadido / Added
- Soporte para PDFs grandes de GIS/CAD con rasterización vectorial/por teselas y flujos limpios de copia.
- Cuadro de diálogo buscable de atajos de teclado y ratón, selección estándar de texto tipo oficina, gestos, menú contextual de página y búsqueda/selección en memoria sobre campos de formulario sin aplanar.

## [0.12.2] - 2026-11-27

### Añadido / Added
- Firma visual con imagen (`PNG`/`JPG`/`WebP`) o PDF, indicador de página en pie de ventana, asociación de archivos PDF en macOS, guía visual bilingüe y capturas localizadas para Microsoft Store.

### Corregido / Fixed
- Estampado de firma visual, arrastre y reordenación en cuadrícula de páginas («Organizar páginas»), estado de firmas con certificados caducados y ajuste de cuadros de diálogo.

## [0.12.1] - 2026-11-24

### Añadido / Added
- **Compresión PDF mejorada** con 3 niveles sencillos (*Baja · Alta calidad*, *Recomendada · Equilibrada* y *Extrema · Menor peso*) y sección plegable **Opciones avanzadas** (sin pérdida en imágenes, calidad JPEG, resolución máxima, escala de grises, eliminación de datos privados de edición `/PieceInfo`, miniaturas `/Thumb` y metadatos XMP).
- Soporte de compresión y remuestreo para imágenes **`/ICCBased`**, **`CMYK`**, **`JPEG2000` (`/JPXDecode`)** y transparencias **`/SMask`** manteniendo el canal alfa.
- **Panel lateral izquierdo redimensionable** arrastrando su borde (`QSplitter`) para **Páginas**, **Marcadores**, **Firmas**, **Archivos** y **Capas**.
- **Panel de Firmas rediseñado** con tarjetas por estado/color (*Íntegra · Vigente*, *Caducada*, *Alterada*), filtro por firmante o campo, divisor vertical arrastrable entre la lista y los detalles y botón *Ocultar/Ver detalles*.
- **Política de privacidad** bilingüe en [PRIVACY.md](PRIVACY.md) y 30 pruebas automatizadas.

### Cambiado / Changed
- **Panel de herramientas simplificado:** `Documento` ordenado por frecuencia real de uso (7 acciones claras), `PDF/A (archivo)…` y `Copiar página como imagen` en `Exportar`, y `Preparar copia para compartir…` accesible en `Proteger`.
- **Pantalla de bienvenida y diálogos modernizados:** tarjeta inicial más ancha con márgenes cómodos, logotipo adaptado al modo oscuro, controles modernos (`QCheckBox`, `QRadioButton`, `QDoubleSpinBox`, tarjetas `dialogCard`) y anchos mínimos en todos los diálogos.

## [0.12.0] - 2026-11-23

### Añadido / Added
- **Vista de doble página** (`Vista → Doble página`, botón de tamaño del lateral y atajo `Ctrl+2`).
- **Pestañas de documentos** encima del visor con botón de cierre Fluent UI, indicador `•` de cambios sin guardar, menú contextual y **arrastrar pestaña fuera para abrirla en una nueva ventana**.
- **Barra de búsqueda superior compacta** (`Ctrl+F`) con contador en vivo (`3 / 16`), salto rápido (`↑`/`↓`), botón de tildes y acceso al panel completo.
- **Organizar páginas en cuadrícula** (miniaturas arrastrables con deslizador de tamaño, giro de 90° y borrado en lote).
- **Dividir PDF** cada *N* páginas con vista previa del número de archivos a crear.
- **Soporte de certificados ECDSA (P-256 / P-384)** además de RSA en el almacén de Windows (`windows_cert.ps1` y `pdf_sign.py`).
- Pruebas automáticas reales de firma `.pfx` (RSA y ECDSA), censura irreversible, compresión, división de PDF y arranque de interfaz (26 tests en total).
- Página web estática en [docs/index.html](docs/index.html) lista para GitHub Pages con información del modelo de distribución y sección de cumplimiento LGPLv3.

### Cambiado / Changed
- Todos los iconos SVG se adaptan automáticamente al **tema oscuro** y se actualizan en vivo al cambiar de tema en Preferencias.
- Guardado directo (`Ctrl+S`) sin confirmación repetitiva sobre archivos ya guardados (manteniendo la protección de originales firmados).

## [0.11.0] - 2026-11-23

### Añadido / Added
- Panel de anotaciones rediseñado con tarjetas por tipo/color, buscador de texto y filtro por categoría.
- Paleta de comandos (`Ctrl+K`) para buscar y lanzar cualquier herramienta o acción al instante.
- Filtro de búsqueda en el panel de **Marcadores** conservando los nodos padres de contexto.
- Tema oscuro instantáneo en **Preferencias** (**Tema del sistema**, **Claro** y **Oscuro**).
- Registro local de errores en `%LOCALAPPDATA%\PDFiu\logs\pdfiu.log` (cero telemetría) con acceso en **Ayuda → Abrir carpeta de registros…**.
- Canal de actualizaciones activo por defecto con [updates.json](updates.json), soporte opcional de notas (`notes`) y huella `sha256`, comprobación opcional al iniciar y botón «Omitir esta versión».
- Política de marca y logotipos en [TRADEMARKS.md](TRADEMARKS.md) separando el código MIT de los activos de marca.
- Diálogo «Acerca de PDFiu» ampliado con información de licencia MIT, aviso LGPLv3 de Qt/PySide6, acceso a los avisos de terceros y cuadro «Acerca de Qt».
- Metadatos de editor y licencia en el instalador de Windows ([packaging/windows.iss](packaging/windows.iss)).
- Política de seguridad ([SECURITY.md](SECURITY.md)), plantillas de incidencias/PRs en `.github/` y 21 pruebas automatizadas en `tests/`.

### Cambiado / Changed
- Modularización de [pdfiu.py](pdfiu.py) extrayendo [pdfiu_views.py](pdfiu_views.py) y [pdfiu_dialogs.py](pdfiu_dialogs.py).
- Atajo de **Preferencias** unificado en `Ctrl+,` para liberar `Ctrl+K` para la **Paleta de comandos**.
- Manual de usuario ([LEEME.md](LEEME.md)) reorganizado con índice, secciones temáticas y tabla de atajos.

## [0.10.39] - 2026-11-22

### Cambiado / Changed
- Documentación unificada en español e inglés y consolidación de la identidad de marca PDFiu.

## [0.10.38] - 2026-11-22

### Añadido / Added
- Primera publicación pública del código fuente de PDFiu.

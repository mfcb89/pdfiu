# Política de privacidad de PDFiu

**Español** · [English](#privacy-policy)

PDFiu es una aplicación de escritorio diseñada para procesar documentos PDF **de forma local en tu equipo**. La única excepción son las funciones de IA, que son opcionales y están desactivadas hasta que configuras un servicio.

## Datos que recopila PDFiu

- **Ningún documento ni dato personal sale de tu equipo, salvo que uses la IA.** Los archivos PDF, formularios, anotaciones, mediciones, texto reconocido por OCR, contraseñas y certificados digitales se procesan exclusivamente en tu ordenador.
- **Sin cuentas ni telemetría.** PDFiu no requiere registro, no incluye rastreadores, analítica ni publicidad, y no envía estadísticas de uso ni informes de fallos a servidores externos.
- **Almacenamiento local.** Las preferencias de usuario, los archivos temporales de recuperación y los registros locales de errores se guardan únicamente en tu equipo (`%LOCALAPPDATA%\PDFiu`) y se eliminan al desinstalar la aplicación.

## Conexiones de red

- **Funciones de IA (opcionales):** al usar **Resumir con IA** o **Buscar también con IA**, en la ventana de datos privados, PDFiu envía el texto de las páginas elegidas, o de todo el documento, directamente al servicio que hayas configurado, junto con tu clave. PDFiu no tiene servidores intermedios. Ese servicio trata el texto según sus propias condiciones. La clave se guarda en el almacén de credenciales del sistema. Sin ese botón, **Detectar datos privados automáticamente** funciona sin conexión.
- **Versión de Microsoft Store:** salvo esas funciones, PDFiu no realiza conexiones de red por iniciativa propia. Microsoft Store gestiona las actualizaciones. Puedes abrir la ficha de PDFiu en Microsoft Store desde el menú Ayuda.
- **Compilaciones independientes y desde código fuente:** PDFiu consulta mediante HTTPS el manifiesto público de versiones (`updates.json`) cuando seleccionas **Ayuda → Buscar actualizaciones…** o al iniciar si está activa la comprobación semanal en **Preferencias** (activada por defecto fuera de Microsoft Store; puedes desactivarla en cualquier momento). Tras una consulta correcta, PDFiu espera siete días antes de volver a comprobar automáticamente. Si la consulta falla, puede volver a intentarlo en el siguiente inicio. La solicitud incluye el nombre y la versión de PDFiu. No se envían documentos ni su contenido. PDFiu no descarga ni instala actualizaciones automáticamente.

## Contacto

Si tienes preguntas sobre esta política de privacidad, puedes abrir una consulta en [github.com/mfcb89/pdfiu/issues](https://github.com/mfcb89/pdfiu/issues).

---

## Privacy Policy

PDFiu is a desktop application designed to process PDF documents **locally on your computer**. The only exception is the AI features, which are optional and stay off until you set up a service.

### Data collected by PDFiu

- **No documents or personal data leave your device unless you use AI.** PDF files, form values, annotations, measurements, OCR text, passwords, and digital certificates are processed exclusively on your machine.
- **No accounts and no telemetry.** PDFiu requires no sign-in, contains no trackers, analytics, or ads, and never transmits usage statistics or crash reports to external servers.
- **Local storage only.** Preferences, crash-recovery temporary copies, and local error logs are stored only on your computer (`%LOCALAPPDATA%\PDFiu`) and removed upon uninstallation.

### Network connections

- **AI features (optional):** when you use **Summarize with AI** or **Search with AI too**, in the private data window, PDFiu sends the text of the chosen pages, or of the whole document, directly to the service you set up, together with your key. PDFiu has no intermediate servers. That service handles the text under its own terms. The key is stored in the system credential store. Without that button, **Detect private data automatically** works offline.
- **Microsoft Store version:** apart from those features, PDFiu makes no network connections on its own. Microsoft Store manages updates. You can open PDFiu’s Microsoft Store listing from the Help menu.
- **Standalone and source builds:** PDFiu checks the public HTTPS release manifest (`updates.json`) when you select **Help → Check for updates…** or at startup when weekly checking is enabled in **Preferences** (enabled by default outside Microsoft Store; you can disable it at any time). After a successful check, PDFiu waits seven days before checking automatically again. If a check fails, PDFiu may retry at the next launch. The request includes PDFiu’s name and version. No documents or document contents are sent. PDFiu does not automatically download or install updates.

### Contact

If you have questions about this privacy policy, please open an inquiry at [github.com/mfcb89/pdfiu/issues](https://github.com/mfcb89/pdfiu/issues).

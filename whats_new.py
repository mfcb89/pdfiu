"""The news cards shown once after an update, and always in Help.

Add a release here only when it brings something people should learn to use. Releases without an entry show nothing.
The pictures come from packaging/create_news_shots.py, which uses invented names and documents.
"""

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

import pdfiu_ui
from pdfiu_views import button, icon_button
from release_info import APP_NAME, is_newer_version
from translations import current_language, tr


PICTURES = Path(__file__).resolve().parent / "assets" / "novedades"
RATIO = 9 / 16


def releases():
    """Return (version, ((picture, title, explanation), ...)), newest first."""
    return (
        ("1.1.0", (
            ("datos", tr("Encuentra los datos privados de un PDF"),
             tr("PDFiu busca nombres, direcciones, documentos y cuentas sin conexión. Tú decides qué se censura. "
                "Está en Proteger → Censurar datos.")),
            ("censura", tr("Censura y comprueba la copia"),
             tr("PDFiu verifica que lo marcado ya no se puede leer. También elimina el texto oculto de algunos PDF, "
                "así que repite las censuras hechas con versiones anteriores.")),
            ("resumen", tr("Resume un documento con IA, si quieres"),
             tr("Conecta tu proveedor en Preferencias → Configurar IA… y cada dato enlazará con su página. "
                "El texto se envía al servicio que elijas.")),
            ("copias", tr("Las copias se abren solas"),
             tr("Al guardar una copia, PDFiu la abre en su pestaña y te avisa. El original no cambia.")),
        )),
    )


def news_since(seen):
    """Return the releases with news after the version that the user saw last."""
    return tuple(release for release in releases() if is_newer_version(release[0], seen))


def picture_path(version, name, language, theme):
    return PICTURES / version / f"{name}-{language}-{theme}.webp"


class Picture(QWidget):
    """The captures of all the cards in a row. The position says which one is in view, and half of one is 0.5."""

    def __init__(self, paths):
        super().__init__()
        self.pictures = [QPixmap(str(path)) for path in paths]
        self.frames = {}
        self.position = 0.0

    def move_to(self, position):
        self.position = position
        self.update()

    def resizeEvent(self, event):
        self.frames.clear()

    def frame(self, index):
        """Return the capture with its shadow at the size of the window, because scaling it in every step is slow."""
        if index not in self.frames:
            ratio = self.devicePixelRatioF()
            frame = QPixmap((QSizeF(self.size()) * ratio).toSize())
            frame.setDevicePixelRatio(ratio)
            frame.fill(Qt.GlobalColor.transparent)
            with QPainter(frame) as painter:
                painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
                self.draw(painter, self.pictures[index], QRectF(self.rect()))
            self.frames[index] = frame
        return self.frames[index]

    def paintEvent(self, event):
        area = QRectF(self.rect())
        outline = QPainterPath()
        outline.addRoundedRect(area.adjusted(0, 0, 0, 20), 15, 15)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setClipPath(outline)
            stage = QLinearGradient(area.topLeft(), area.bottomRight())
            dark = pdfiu_ui._active_theme == "dark"
            stage.setColorAt(0, QColor("#1d4a42" if dark else "#bfe6d8"))
            stage.setColorAt(1, QColor("#16303f" if dark else "#d5e4f3"))
            painter.fillRect(area, stage)
            for index in range(len(self.pictures)):
                if abs(index - self.position) < 1:
                    painter.drawPixmap(QPointF((index - self.position) * area.width(), 0), self.frame(index))

    @staticmethod
    def draw(painter, pixmap, area):
        margin = area.width() / 18
        frame = area.adjusted(margin, margin * RATIO, -margin, -margin * RATIO)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(12, 30, 40, 5))
        for spread in range(1, 13):
            painter.drawRoundedRect(frame.adjusted(-spread, 4 - spread, spread, 6 + spread), 10 + spread, 10 + spread)
        shape = QPainterPath()
        shape.addRoundedRect(frame, 10, 10)
        painter.setClipPath(shape)
        painter.drawPixmap(frame, pixmap, QRectF(pixmap.rect()))


class Dots(QWidget):
    def __init__(self, count):
        super().__init__()
        self.count, self.position = count, 0.0
        self.setFixedSize(QSize(count * 16 + 12, 12))

    def move_to(self, position):
        self.position = position
        self.update()

    def paintEvent(self, event):
        dark = pdfiu_ui._active_theme == "dark"
        idle, chosen = (QColor("#3c4858"), QColor("#4fb39d")) if dark else (QColor("#cbd8d2"), QColor("#317f72"))
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            x = 0.0
            for index in range(self.count):
                near = max(0.0, 1 - abs(index - self.position))
                painter.setBrush(QColor.fromRgbF(*(start + (end - start) * near for start, end in zip(idle.getRgbF(), chosen.getRgbF()))))
                painter.drawRoundedRect(QRectF(x, 2, 8 + 12 * near, 8), 4, 4)
                x += 16 + 12 * near


class NewsCards(QDialog):
    """Cards over the dimmed app window. A dialog without frame keeps the keyboard inside and closes with Esc."""

    def __init__(self, news, parent):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(tr("Novedades de {0}").format(APP_NAME))
        self.cards = [(version, *card) for version, cards in news for card in cards]
        self.position = 0
        self.closing = None

        self.card = QFrame(self, objectName="newsCard")
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(1, 1, 1, 22)
        layout.setSpacing(0)
        self.picture = Picture([picture_path(version, name, current_language(), pdfiu_ui._active_theme)
                                for version, name, _, _ in self.cards])
        layout.addWidget(self.picture)
        words = QWidget(objectName="newsWords")
        body = QVBoxLayout(words)
        body.setContentsMargins(30, 20, 30, 0)
        body.setSpacing(6)
        self.version = QLabel(objectName="newsVersion")
        self.version.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.title = QLabel(objectName="newsTitle")
        self.explanation = QLabel(objectName="newsText")
        for label in (self.title, self.explanation):
            label.setWordWrap(True)
        self.explanation.setAlignment(Qt.AlignmentFlag.AlignTop)
        body.addWidget(self.version)
        body.addWidget(self.title)
        body.addWidget(self.explanation, 1)
        self.fade = QGraphicsOpacityEffect(words, opacity=1.0)
        words.setGraphicsEffect(self.fade)
        layout.addWidget(words, 1)
        steps = QHBoxLayout()
        steps.setContentsMargins(30, 14, 30, 0)
        steps.setSpacing(8)
        self.dots = Dots(len(self.cards))
        self.skip = button("Saltar", self.reject)
        self.skip.setProperty("role", "flat")
        self.back = button("Anterior", lambda: self.go(-1))
        self.next = button("Siguiente", lambda: self.go(1), primary=True)
        self.next.setDefault(True)
        steps.addWidget(self.dots)
        steps.addSpacing(8)
        steps.addWidget(self.skip)  # Away from the other two, so no button moves when one of them hides.
        steps.addStretch(1)
        for control in (self.back, self.next):
            steps.addWidget(control)
        for control in (self.skip, self.back, self.next):
            control.setToolTip("")
        layout.addLayout(steps)
        self.close_button = icon_button(tr("Cerrar"), "close", self.reject, size=28, glyph_size=16)
        self.close_button.setParent(self.card)
        self.close_button.setObjectName("newsClose")

        self.slide = QVariantAnimation(self, duration=380, easingCurve=QEasingCurve.Type.OutCubic)
        self.slide.valueChanged.connect(self.place_cards)
        self.appear = QVariantAnimation(self, easingCurve=QEasingCurve.Type.OutCubic)
        self.appear.valueChanged.connect(self.place_window)
        self.appear.finished.connect(self.finish_closing)
        self.shown = 0.0
        parent.installEventFilter(self)
        self.cover_parent()
        self.write_card(0)
        self.update_steps()
        self.next.setFocus()

    def go(self, step):
        if self.closing is not None:
            return
        if self.position + step == len(self.cards):
            self.accept()
        elif self.position + step >= 0:
            self.position += step
            self.update_steps()
            # Start from where the picture is now, so quick clicks do not make it jump.
            self.animate(self.slide, self.picture.position, float(self.position))

    @staticmethod
    def animate(animation, start, end):
        animation.stop()
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.start()

    def place_cards(self, position):
        self.picture.move_to(position)
        self.dots.move_to(position)
        nearest = min(max(round(position), 0), len(self.cards) - 1)
        if nearest != self.written:
            self.write_card(nearest)
        # The text goes out and the next one comes in halfway, while the picture passes.
        self.fade.setOpacity(max(0.0, 1 - 2 * abs(position - nearest)))

    def write_card(self, index):
        self.written = index
        version, _, title, explanation = self.cards[index]
        self.version.setText(f"{APP_NAME} {version}")
        self.title.setText(title)
        self.explanation.setText(explanation)
        self.setAccessibleDescription(f"{title}. {explanation}")

    def update_steps(self):
        last = self.position == len(self.cards) - 1
        self.back.setVisible(self.position > 0)
        self.skip.setVisible(not last)
        self.next.setText(tr("Empezar") if last else tr("Siguiente"))

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous():
            self.place_window(0.0)
            self.appear.setDuration(260)
            self.animate(self.appear, 0.0, 1.0)

    def place_window(self, shown):
        self.shown = shown
        self.setWindowOpacity(shown)
        self.place_card()

    def done(self, result):
        if self.closing is None and self.isVisible():
            self.closing = result
            self.appear.setDuration(150)
            self.animate(self.appear, self.shown, 0.0)
        elif not self.isVisible():
            super().done(result)

    def finish_closing(self):
        if self.closing is not None:
            super().done(self.closing)

    def cover_parent(self):
        parent = self.parentWidget()
        self.setGeometry(QRect(parent.mapToGlobal(QPoint()), parent.size()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place_card()

    def place_card(self):
        words = 226
        width = int(min(780, self.width() - 48, (self.height() - 48 - words) / RATIO))
        height = int(width * RATIO) + words
        self.picture.setFixedHeight(height - words)
        rise = round(18 * (1 - self.shown))
        self.card.setGeometry((self.width() - width) // 2, (self.height() - height) // 2 + rise, width, height)
        self.close_button.move(width - self.close_button.width() - 8, 8)
        self.close_button.raise_()

    def paintEvent(self, event):
        # A translucent window does not draw the background of its style sheet.
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor(4, 8, 12, 175) if pdfiu_ui._active_theme == "dark" else QColor(14, 26, 38, 150))

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self.cover_parent()
        return False

    def keyPressEvent(self, event):
        step = {Qt.Key.Key_Right: 1, Qt.Key.Key_Left: -1}.get(event.key())
        if step is None:
            super().keyPressEvent(event)
        elif 0 <= self.position + step < len(self.cards):
            self.go(step)

    def mousePressEvent(self, event):
        if not self.card.geometry().contains(event.position().toPoint()):
            self.reject()

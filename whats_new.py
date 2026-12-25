"""The news cards shown once after an update, and always in Help.

Add a release here only when it brings something people should learn to use. Releases without an entry show nothing.
The pictures come from packaging/create_news_shots.py, which uses invented names and documents.
"""

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QRect, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

import pdfiu_ui
from pdfiu_views import button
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
    """The capture at the top of the card. A new one slides in from the side you are moving to."""

    def __init__(self):
        super().__init__()
        self.current = self.leaving = QPixmap()
        self.direction = 1
        self.slide = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=260)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide.valueChanged.connect(lambda _: self.update())

    def show_picture(self, pixmap, direction):
        self.leaving, self.current, self.direction = self.current, pixmap, direction
        self.slide.stop()
        if self.isVisible() and not self.leaving.isNull():
            self.slide.start()
        self.update()

    def paintEvent(self, event):
        area = QRectF(self.rect())
        outline = QPainterPath()
        outline.addRoundedRect(area.adjusted(0, 0, 0, 20), 15, 15)
        moving = self.slide.state() == QVariantAnimation.State.Running
        offset = (1 - self.slide.currentValue()) * area.width() * self.direction if moving else 0
        with QPainter(self) as painter:
            painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            painter.setClipPath(outline)
            stage = QLinearGradient(area.topLeft(), area.bottomRight())
            dark = pdfiu_ui._active_theme == "dark"
            stage.setColorAt(0, QColor("#1d4a42" if dark else "#bfe6d8"))
            stage.setColorAt(1, QColor("#16303f" if dark else "#d5e4f3"))
            painter.fillRect(area, stage)
            if moving:
                self.draw(painter, self.leaving, area.translated(offset - area.width() * self.direction, 0))
            self.draw(painter, self.current, area.translated(offset, 0))

    @staticmethod
    def draw(painter, pixmap, area):
        margin = area.width() / 18
        frame = area.adjusted(margin, margin * RATIO, -margin, -margin * RATIO)
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(12, 30, 40, 5))
        for spread in range(1, 13):
            painter.drawRoundedRect(frame.adjusted(-spread, 4 - spread, spread, 6 + spread), 10 + spread, 10 + spread)
        shape = QPainterPath()
        shape.addRoundedRect(frame, 10, 10)
        painter.setClipPath(shape, Qt.ClipOperation.IntersectClip)
        painter.drawPixmap(frame, pixmap, QRectF(pixmap.rect()))
        painter.restore()


class Dots(QWidget):
    def __init__(self, count):
        super().__init__()
        self.count, self.current = count, 0
        self.setFixedSize(QSize(count * 16 + 12, 12))

    def paintEvent(self, event):
        dark = pdfiu_ui._active_theme == "dark"
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            x = 0
            for index in range(self.count):
                chosen = index == self.current
                painter.setBrush(QColor("#4fb39d" if chosen else "#3c4858") if dark else QColor("#317f72" if chosen else "#cbd8d2"))
                painter.drawRoundedRect(QRectF(x, 2, 20 if chosen else 8, 8), 4, 4)
                x += 28 if chosen else 16


class NewsCards(QDialog):
    """Cards over the dimmed app window. A dialog without frame keeps the keyboard inside and closes with Esc."""

    def __init__(self, news, parent):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(tr("Novedades de {0}").format(APP_NAME))
        self.cards = [(version, *card) for version, cards in news for card in cards]
        self.position = 0

        self.card = QFrame(self, objectName="newsCard")
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(1, 1, 1, 22)
        layout.setSpacing(0)
        self.picture = Picture()
        layout.addWidget(self.picture)
        body = QVBoxLayout()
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
        layout.addLayout(body, 1)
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
        steps.addStretch(1)
        for control in (self.skip, self.back, self.next):
            control.setToolTip("")
            steps.addWidget(control)
        layout.addLayout(steps)
        parent.installEventFilter(self)
        self.cover_parent()
        self.show_card(1)
        self.next.setFocus()

    def go(self, step):
        if self.position + step == len(self.cards):
            self.accept()
        elif self.position + step >= 0:
            self.position += step
            self.show_card(step)

    def show_card(self, direction):
        version, name, title, explanation = self.cards[self.position]
        path = picture_path(version, name, current_language(), pdfiu_ui._active_theme)
        self.picture.show_picture(QPixmap(str(path)), direction)
        self.version.setText(f"{APP_NAME} {version}")
        self.title.setText(title)
        self.explanation.setText(explanation)
        self.dots.current = self.position
        self.dots.update()
        last = self.position == len(self.cards) - 1
        self.back.setVisible(self.position > 0)
        self.skip.setVisible(not last)
        self.next.setText(tr("Empezar") if last else tr("Siguiente"))
        self.setAccessibleDescription(f"{title}. {explanation}")

    def cover_parent(self):
        parent = self.parentWidget()
        self.setGeometry(QRect(parent.mapToGlobal(QPoint()), parent.size()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        words = 226
        width = int(min(780, self.width() - 48, (self.height() - 48 - words) / RATIO))
        self.picture.setFixedHeight(int(width * RATIO))
        height = self.picture.height() + words
        self.card.setGeometry((self.width() - width) // 2, (self.height() - height) // 2, width, height)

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

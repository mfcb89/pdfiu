"""Dialogs for private data review, AI settings, and document summaries."""

from dataclasses import dataclass, field
import logging
import re
import unicodedata

from PySide6.QtCore import QEvent, QPointF, QRectF, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QVBoxLayout, QWidget,
)

from ai_client import AIConfig, PROVIDERS, SUGGESTED_MODELS, list_models, load_key, save_key, service_url
from pdfiu_views import as_qimage, button
from private_data_catalog import DEFAULT_CODES, KIND_LABELS, KINDS, VARIANTS
from translations import current_language, tr


KIND_ROLE = Qt.ItemDataRole.UserRole + 1
VARIANT_LABELS = {variant.code: variant.label for variant in VARIANTS}


def kind_label(kind):
    return tr(KIND_LABELS[kind]) if kind in KIND_LABELS else tr("Otros datos")


def plain_text(text):
    return "".join(char for char in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(char))


def same_value(match):
    """Return a key shared by the ways of writing one value: "12.345.678-Z", "Oca Gil, Ana" and "ANA OCA GIL"."""
    words = re.findall(r"\w+", plain_text(match.text))
    return " ".join(sorted(words)) if match.kind == "person" else "".join(words)


def stored_ai_config(preferences):
    """Return the saved service, or None while the user has not set one up."""
    provider = preferences.value("ia/proveedor", "")
    url, model = preferences.value("ia/url", ""), preferences.value("ia/modelo", "")
    if provider not in PROVIDERS or not url or not model:
        return None
    return AIConfig(service_url(url), model, load_key(provider))


class AISettingsDialog(QDialog):
    def __init__(self, preferences, parent=None):
        super().__init__(parent)
        self.preferences = preferences
        self.setWindowTitle(tr("Configurar IA"))
        self.setMinimumWidth(500)
        layout = QFormLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        self.provider = QComboBox()
        for code, (name, _) in PROVIDERS.items():
            self.provider.addItem(name or tr("Personalizado"), code)
        layout.addRow(tr("Servicio"), self.provider)
        self.url = QLineEdit()
        layout.addRow(tr("Dirección"), self.url)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow(tr("Clave (API key)"), self.key)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.model.completer().setCompletionMode(self.model.completer().CompletionMode.PopupCompletion)
        row = QHBoxLayout()
        row.addWidget(self.model, 1)
        row.addWidget(button("Cargar modelos", self.load_models))
        layout.addRow(tr("Modelo"), row)
        notice = QLabel(tr("Al usar la IA, el texto del documento se enviará al servicio que configures. "
                           "La clave se guarda en el almacén de credenciales del sistema."), objectName="muted")
        notice.setWordWrap(True)
        layout.addRow(notice)
        self.ollama_help = QLabel(f'<a href="https://mfcb89.github.io/pdfiu/guide.html?lang={current_language()}#ollama">' + tr("Cómo usar Ollama paso a paso") + "</a>")
        self.ollama_help.setOpenExternalLinks(True)
        layout.addRow(self.ollama_help)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr("Guardar"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        saved = preferences.value("ia/proveedor", "openai")
        with QSignalBlocker(self.provider):
            self.provider.setCurrentIndex(max(0, self.provider.findData(saved)))
        self.show_provider()
        self.url.setText(preferences.value("ia/url", "") or self.url.text())
        self.model.setEditText(preferences.value("ia/modelo", "") or self.model.currentText())
        self.provider.currentIndexChanged.connect(self.show_provider)

    def show_provider(self):
        code = self.provider.currentData()
        self.url.setText(PROVIDERS[code][1])
        self.url.setReadOnly(code not in ("ollama", "custom"))
        self.ollama_help.setVisible(code == "ollama")
        self.model.clear()
        self.model.setEditText(SUGGESTED_MODELS.get(code, ""))
        try:
            self.key.setText(load_key(code))
        except Exception as error:
            self.key.clear()
            self.warn(error)

    def warn(self, error):
        QMessageBox.warning(self, self.windowTitle(), str(error) or type(error).__name__)

    def load_models(self):
        chosen = self.model.currentText()
        # ponytail: blocks the dialog for up to 15 s, move it to a Job if slow services become common.
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            models = list_models(AIConfig(self.url.text(), "", self.key.text().strip()))
        except Exception as error:
            QApplication.restoreOverrideCursor()
            self.warn(error)
            return
        QApplication.restoreOverrideCursor()
        self.model.clear()
        self.model.addItems(models)
        self.model.setEditText(chosen)
        if not chosen:
            self.model.showPopup()

    def save(self):
        model = self.model.currentText().strip()
        try:
            url = service_url(self.url.text())
            if not model:
                raise ValueError(tr("Elige o escribe un modelo."))
            save_key(self.provider.currentData(), self.key.text().strip())
        except Exception as error:
            self.warn(error)
            return
        self.preferences.setValue("ia/proveedor", self.provider.currentData())
        self.preferences.setValue("ia/url", url)
        self.preferences.setValue("ia/modelo", model)
        self.preferences.sync()
        self.accept()


def page_list(pages):
    """Write [0, 1, 2, 6] as "1-3, 7"."""
    spans = []
    for page in sorted(set(pages)):
        if spans and page == spans[-1][1] + 1:
            spans[-1][1] = page
        else:
            spans.append([page, page])
    return ", ".join(str(first + 1) if first == last else f"{first + 1}-{last + 1}" for first, last in spans)


class MatchPreview(QWidget):
    """Draw the part of the page around one match."""

    def __init__(self, render, parent=None):
        super().__init__(parent)
        self.render_match = render
        self.match = self.drawn = self.image = None
        self.marks = ()
        self.setMinimumSize(300, 220)

    def show_match(self, match):
        self.match = match
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().alternateBase())
        ratio = self.devicePixelRatioF()
        wanted = (self.match, self.width(), self.height(), ratio)
        if self.match is not None and self.match.boxes and wanted != self.drawn:
            self.drawn = wanted
            try:
                image, self.marks = self.render_match(self.match, round(self.width() * ratio), round(self.height() * ratio), ratio)
                self.image = as_qimage(image)
                self.image.setDevicePixelRatio(ratio)
            except Exception:
                logging.getLogger(__name__).exception("Could not draw the match preview")
                self.image = None
        if self.match is None or not self.match.boxes or self.image is None:
            text = tr("Elige un dato para verlo en su página.") if self.match is None else tr("No se puede mostrar este dato.")
            painter.drawText(self.rect().adjusted(20, 20, -20, -20), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
            return
        size = self.image.deviceIndependentSize()
        painter.translate((self.width() - size.width()) / 2, (self.height() - size.height()) / 2)
        painter.drawImage(QPointF(0, 0), self.image)
        painter.setPen(QPen(QColor("#ac591d"), 1.5))
        painter.setBrush(QColor(255, 176, 32, 70))
        for x1, y1, x2, y2 in self.marks:
            painter.drawRect(QRectF(QPointF(x1 / ratio, y1 / ratio), QPointF(x2 / ratio, y2 / ratio)))
        painter.setPen(QColor(128, 144, 138, 120))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(0, 0, size.width() - 1, size.height() - 1))


@dataclass
class PrivateDataReview:
    """What a review keeps when it closes to read scanned pages or to ask the AI."""

    matches: list
    unread: list = field(default_factory=list)
    notices: list = field(default_factory=list)
    extra: list = field(default_factory=list)  # (kind, text) from the AI or written by the user.
    kept: set = field(default_factory=set)  # Appearances the user does not want to redact.
    scanned: object = None  # Copy with the text of the scanned pages.
    only_text: bool = False
    asked_ai: bool = False


def value_groups(matches):
    """Group appearances as {kind: [[match, ...], ...]}, with the short forms of a name under the full one."""
    groups = {}
    for match in matches:
        groups.setdefault(match.kind, {}).setdefault(same_value(match), []).append(match)
    people = groups.get("person", {})
    words = {key: set(key.split()) for key in people}
    for key in sorted(people, key=lambda key: len(words[key])):
        longer = [other for other in people if words[key] < words[other]]
        # "Prado Gil" stays apart when it can be two different people.
        longest = [other for other in longer if all(words[one] <= words[other] for one in longer)]
        if longest:
            people[longest[0]] += people.pop(key)
    result = {}
    for kind in sorted(groups, key=(*KINDS, "other").index):
        values = []
        for found in groups[kind].values():
            title = max(found, key=lambda match: len(match.text.split()))
            values.append([title, *sorted((match for match in found if match is not title), key=lambda match: match.page)])
        result[kind] = sorted(values, key=lambda found: (-len(found), min(match.page for match in found)))
    return result


def class_of(matches):
    return next((match.code for match in matches if match.code), matches[0].kind)


class PrivateDataDialog(QDialog):
    """Choose what to redact among everything found. Nothing is marked until the user accepts."""

    ASK_AI, READ_SCANNED = 2, 3

    def __init__(self, review, render, find_text, preferences, parent=None):
        super().__init__(parent)
        self.review, self.find_text, self.preferences = review, find_text, preferences
        self.setWindowTitle(tr("Datos privados encontrados"))
        room = (parent.screen() if parent else self.screen()).availableSize()
        self.resize(min(1280, room.width() - 40), min(780, room.height() - 80))
        self.occurrences, self.position = [], 0
        saved = preferences.value("censura/excluidos", None)
        usual = {variant.code for variant in VARIANTS} - DEFAULT_CODES
        self.left_out = usual if saved is None else set(saved.split(" ")) - {""}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(10)
        self.heading = QLabel(objectName="resultHeading")
        layout.addWidget(self.heading)
        self.notices = QLabel(objectName="muted")
        self.notices.setWordWrap(True)
        self.notices.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.notices)

        filters = QHBoxLayout()
        self.text_filter = QLineEdit()
        self.text_filter.setPlaceholderText(tr("Filtra la lista o escribe un texto que falte"))
        self.text_filter.setAccessibleName(self.text_filter.placeholderText())
        self.text_filter.setClearButtonEnabled(True)
        self.text_filter.textChanged.connect(self.apply_filter)
        self.text_filter.returnPressed.connect(self.add_text)
        self.add_button = button("Añadir texto", self.add_text)
        filters.addWidget(self.text_filter, 1)
        filters.addWidget(self.add_button)
        filters.addWidget(button("Marcar todos", lambda: self.check_visible(Qt.CheckState.Checked)))
        filters.addWidget(button("Quitar todos", lambda: self.check_visible(Qt.CheckState.Unchecked)))
        layout.addLayout(filters)

        self.classes = self.make_tree(tr("Tipos de datos"), [tr("Tipo"), tr("Datos")], [54])
        self.tree = self.make_tree(tr("Datos privados encontrados"), [tr("Dato"), tr("Veces"), tr("Páginas")], [58, 80])
        self.tree.currentItemChanged.connect(self.show_item)

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        steps = QHBoxLayout()
        self.place = QLabel(objectName="panelLabel")
        self.previous = button("Anterior", lambda: self.step(-1))
        self.next = button("Siguiente", lambda: self.step(1))
        steps.addWidget(self.place, 1)
        steps.addWidget(self.previous)
        steps.addWidget(self.next)
        side_layout.addLayout(steps)
        self.preview = MatchPreview(render)
        side_layout.addWidget(self.preview, 1)
        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(12)
        for widget in (self.classes, self.tree, side):
            splitter.addWidget(widget)
        splitter.setSizes([310, 500, 430])
        layout.addWidget(splitter, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.accept_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.accept_button.setObjectName("primary")
        self.accept_button.setAutoDefault(False)
        self.accept_button.setDefault(False)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        for widget in self.findChildren(QPushButton):
            widget.setAutoDefault(False)
        self.scan_button = self.ai_button = None
        if review.unread and review.scanned is None and not review.only_text:
            self.scan_button = button("Leer páginas escaneadas", lambda: self.pause(self.READ_SCANNED), primary=True)
            buttons.addButton(self.scan_button, QDialogButtonBox.ButtonRole.ResetRole)
        if not review.asked_ai and not review.only_text:
            self.ai_button = button("Buscar también con IA", lambda: self.pause(self.ASK_AI))
            self.ai_button.setToolTip(tr("Puede encontrar más, pero tarda y envía el texto a tu servicio."))
            buttons.addButton(self.ai_button, QDialogButtonBox.ButtonRole.ResetRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        # Checking a group changes every row under it, so count once after the last change.
        self.count_timer = QTimer(self)
        self.count_timer.setSingleShot(True)
        self.count_timer.timeout.connect(self.update_button)
        self.fill()
        self.classes.itemChanged.connect(self.classes_changed)
        self.classes.itemClicked.connect(self.scroll_to_class)
        self.tree.itemChanged.connect(lambda *_: self.count_timer.start(0))
        self.tree.setFocus()

    @staticmethod
    def make_tree(name, labels, widths):
        tree = QTreeWidget(objectName="privateData")
        tree.setAccessibleName(name)
        tree.setHeaderLabels(labels)
        tree.setUniformRowHeights(True)
        header = tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, header.ResizeMode.Stretch)
        for column, width in enumerate(widths, 1):
            header.setSectionResizeMode(column, header.ResizeMode.Interactive)
            header.resizeSection(column, width)
        tree.headerItem().setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
        return tree

    def fill(self):
        groups = value_groups(self.review.matches)
        with QSignalBlocker(self.classes), QSignalBlocker(self.tree):
            self.classes.clear()
            self.tree.clear()
            for kind, values in groups.items():
                self.add_kind(kind, values)
            self.add_missing_classes({class_of(found) for values in groups.values() for found in values})
        self.notices.setText("\n".join([tr("Desmarca lo que quieras conservar. La búsqueda puede pasar datos por alto, "
                                           "así que revisa el documento antes de compartirlo."), *self.review.notices]))
        self.apply_filter()
        self.update_button()
        first = next((value for _, value in self.values() if not value.isHidden()), None)
        self.preview.show_match(None)
        self.place.setText("")
        self.previous.setEnabled(False)
        self.next.setEnabled(False)
        if first is not None:
            self.tree.setCurrentItem(first)
            self.show_item(first)

    @staticmethod
    def emphasize(item):
        font = item.font(0)
        font.setBold(True)
        for column in range(item.columnCount()):
            item.setFont(column, font)

    def add_kind(self, kind, values):
        group = self.row(self.tree, kind_label(kind), [match for value in values for match in value])
        group.setText(2, "")
        group.setData(0, KIND_ROLE, kind)
        self.emphasize(group)
        counts = {}
        for found in values:
            code = class_of(found)
            counts[code] = counts.get(code, 0) + 1
            value = self.row(group, found[0].text, found)
            value.setData(0, KIND_ROLE, code)
            # The language of a name is a guess, so it is not worth showing.
            if code in VARIANT_LABELS and kind != "person":
                value.setToolTip(0, f"{found[0].text}\n{tr(VARIANT_LABELS[code])}")
            for match in found if len(found) > 1 else ():
                self.row(value, match.text, [match])
        group.setExpanded(True)

        head = QTreeWidgetItem(self.classes, [kind_label(kind), str(len(values))])
        head.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
        head.setData(0, KIND_ROLE, kind)
        self.emphasize(head)
        codes = sorted(counts, key=lambda code: -counts[code])
        head.setData(0, Qt.ItemDataRole.UserRole, codes[0] if len(codes) == 1 or kind == "person" else None)
        rows = [head] if len(codes) == 1 or kind == "person" else []
        for code in codes if not rows else ():
            row = QTreeWidgetItem(head, [tr(VARIANT_LABELS[code]) if code in VARIANT_LABELS else tr("Otros datos"), str(counts[code])])
            row.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
            row.setData(0, Qt.ItemDataRole.UserRole, code)
            row.setData(0, KIND_ROLE, kind)
            rows.append(row)
        head.setFlags(head.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
        for row in rows:
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            code = kind if kind == "person" else row.data(0, Qt.ItemDataRole.UserRole)
            row.setData(0, Qt.ItemDataRole.UserRole, code)
            row.setCheckState(0, Qt.CheckState.Unchecked if code in self.left_out else Qt.CheckState.Checked)
            if len(rows) == 1 and code in VARIANT_LABELS:
                row.setToolTip(0, tr(VARIANT_LABELS[code]))
        head.setExpanded(True)

    def add_missing_classes(self, found):
        """List what was looked for without result, with an example, so nobody has to guess what the search covers."""
        if self.review.only_text:
            return
        missing = [variant for variant in VARIANTS if variant.code not in found]
        top = QTreeWidgetItem(self.classes, [tr("Buscado y no encontrado"), str(len(missing))])
        top.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
        kinds = {}
        for variant in missing:
            if variant.kind not in kinds:
                kinds[variant.kind] = QTreeWidgetItem(top, [kind_label(variant.kind)])
            row = QTreeWidgetItem(kinds[variant.kind], [f"{tr(variant.label)} · {variant.example}"])
            row.setToolTip(0, f"{tr(variant.label)}\n{variant.example}")

    def row(self, parent, text, matches):
        located = [match for match in matches if match.boxes]
        item = QTreeWidgetItem(parent, [text, str(len(matches)), page_list(match.page for match in matches)])
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
        item.setToolTip(0, text)
        item.setToolTip(2, item.text(2))
        item.setData(0, Qt.ItemDataRole.UserRole, matches)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
        checked = any((match.page, match.boxes) not in self.review.kept for match in located)
        item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        if not located:
            item.setText(0, text + tr(" · márcalo a mano"))
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
        return item

    def values(self):
        for index in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(index)
            for child in range(group.childCount()):
                yield group, group.child(child)

    def is_left_out(self, value):
        code = value.data(0, KIND_ROLE)
        return (value.parent().data(0, KIND_ROLE) if value.parent().data(0, KIND_ROLE) == "person" else code) in self.left_out

    def classes_changed(self, *_):
        found = QTreeWidgetItemIterator(self.classes, QTreeWidgetItemIterator.IteratorFlag.All)
        while found.value():
            code = found.value().data(0, Qt.ItemDataRole.UserRole)
            if code:
                (self.left_out.add if found.value().checkState(0) == Qt.CheckState.Unchecked else self.left_out.discard)(code)
            found += 1
        self.apply_filter()
        self.count_timer.start(0)

    def scroll_to_class(self, item):
        kind, code = item.data(0, KIND_ROLE), item.data(0, Qt.ItemDataRole.UserRole)
        for group, value in self.values():
            if group.data(0, KIND_ROLE) == kind and code in (None, kind, value.data(0, KIND_ROLE)) and not value.isHidden():
                self.tree.setCurrentItem(value)
                self.tree.scrollToItem(value, QTreeWidget.ScrollHint.PositionAtCenter)
                return

    def apply_filter(self, *_):
        needle = plain_text(self.text_filter.text().strip())
        shown = set()
        for group, value in self.values():
            visible = not self.is_left_out(value) and any(
                needle in plain_text(match.text) for match in value.data(0, Qt.ItemDataRole.UserRole))
            value.setHidden(not visible)
            if visible:
                shown.add(group.data(0, KIND_ROLE))
        for index in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(index)
            group.setHidden(group.data(0, KIND_ROLE) not in shown)
        self.add_button.setEnabled(len(needle) > 1)

    def add_text(self):
        """Redact a text that the search did not find, wherever it is written."""
        text = " ".join(self.text_filter.text().split())
        if len(text) < 2:
            return
        self.remember()
        found = self.find_text(text)
        known = {(match.page, box) for match in self.review.matches for box in match.boxes}
        new = [match for match in found if not match.boxes or any((match.page, box) not in known for box in match.boxes)]
        if not new:
            self.place.setText(tr("Ese texto ya está en la lista.") if found else tr("Ese texto no aparece en el documento."))
            return
        self.review.extra.append(("other", text))
        self.review.matches = [*self.review.matches, *new]
        self.text_filter.clear()
        self.fill()
        for _, value in self.values():
            if value.data(0, Qt.ItemDataRole.UserRole)[0] in new:
                self.tree.setCurrentItem(value)

    def check_visible(self, state):
        for _, value in self.values():
            if not value.isHidden() and value.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                value.setCheckState(0, state)

    def show_item(self, item, _previous=None):
        if item is None:
            return
        matches = item.data(0, Qt.ItemDataRole.UserRole)
        self.occurrences, self.position = matches, 0
        parent = item.parent()
        if parent is not None and parent.parent() is not None:
            self.occurrences, self.position = parent.data(0, Qt.ItemDataRole.UserRole), parent.indexOfChild(item)
        self.step(0)

    def step(self, change):
        self.position += change
        match = self.occurrences[self.position]
        self.place.setText(tr("Aparición {0} de {1} · pág. {2}").format(self.position + 1, len(self.occurrences), match.page + 1))
        self.previous.setEnabled(self.position > 0)
        self.next.setEnabled(self.position < len(self.occurrences) - 1)
        self.preview.show_match(match)

    def update_button(self):
        count, total = len(self.selected()), len(self.review.matches)
        self.heading.setText(tr("Se censurarán {0} de {1} apariciones").format(count, total) if total
                             else tr("No se ha encontrado ningún dato"))
        self.accept_button.setText(tr("Marcar para censurar ({0})").format(count))
        self.accept_button.setEnabled(count > 0)

    def leaves(self):
        for _, value in self.values():
            for item in [value.child(child) for child in range(value.childCount())] or [value]:
                match, = item.data(0, Qt.ItemDataRole.UserRole)
                yield value, match, item.checkState(0) == Qt.CheckState.Checked

    def selected(self):
        """Return the appearances to redact, including those hidden by the text filter."""
        return [match for value, match, checked in self.leaves() if checked and match.boxes and not self.is_left_out(value)]

    def whole_values(self):
        """Texts redacted in every place where they were found, so none of them may be left in the copy."""
        chosen = set(map(id, self.selected()))
        left = {" ".join(plain_text(match.text).split()) for match in self.review.matches if id(match) not in chosen}
        return sorted({match.text for match in self.selected() if " ".join(plain_text(match.text).split()) not in left})

    def remember(self):
        self.review.kept = {(match.page, match.boxes) for _, match, checked in self.leaves() if match.boxes and not checked}
        self.preferences.setValue("censura/excluidos", " ".join(sorted(self.left_out)))

    def pause(self, reason):
        self.remember()
        self.done(reason)

    def accept(self):
        self.remember()
        super().accept()


@dataclass
class Summary:
    text: str
    pages: str
    notices: tuple = ()
    hidden: tuple = ()
    outdated: bool = False


class SummaryText(QTextBrowser):
    """A PDF can trick the AI into writing an image or a link that sends data out, so nothing is ever loaded."""

    def loadResource(self, kind, url):
        # With no answer, Qt opens the file itself, even on a network share.
        blank = QImage(1, 1, QImage.Format.Format_ARGB32)
        blank.fill(0)
        return blank


class SummaryPanel(QWidget):
    """The AI summary of the open document, next to its pages."""

    def __init__(self, summarize, show_page, parent=None):
        super().__init__(parent)
        self.summary = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.intro = QLabel(tr("Resume el documento con el servicio de IA que configures. Cada dato enlaza con su página."), objectName="muted")
        self.warning = QLabel(objectName="hiddenText")
        self.warning.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.about = QLabel(objectName="muted")
        self.text = SummaryText(objectName="signatureDetails")
        self.text.setAccessibleName(tr("Resumen"))
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(lambda url: self.follow(url, show_page))
        self.copy_button = button("Copiar resumen", self.copy)
        self.pages = QLineEdit()
        self.pages.setPlaceholderText(tr("Todas las páginas, o 1,3-5"))
        self.pages.setAccessibleName(tr("Páginas que resumir"))
        self.pages.returnPressed.connect(lambda: summarize(self.pages.text()))
        self.start = button("Resumir", lambda: summarize(self.pages.text()), primary=True)
        for label in (self.intro, self.warning, self.about):
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.intro)
        layout.addWidget(self.warning)
        layout.addWidget(self.about)
        layout.addWidget(self.text, 1)
        layout.addWidget(self.copy_button)
        row = QHBoxLayout()
        row.addWidget(self.pages, 1)
        row.addWidget(self.start)
        layout.addLayout(row)
        layout.addStretch()
        self.show_summary(None)

    def show_summary(self, summary):
        changed = summary is not self.summary
        self.summary = summary
        self.intro.setVisible(summary is None)
        hidden = summary.hidden if summary else ()
        self.warning.setVisible(bool(hidden))
        self.warning.setText("\n".join((
            tr("Este PDF tiene texto que no se ve y que la IA ha leído. Suele ser inofensivo, pero también sirve para engañarla. Compruébalo:"),
            *(tr("pág. {0}").format(page + 1) + f": «{text[:120]}{'…' if len(text) > 120 else ''}»" for page, text in hidden[:3]),
            *((tr("Y en {0} páginas más.").format(len(hidden) - 3),) if len(hidden) > 3 else ()))))
        for widget in (self.about, self.text, self.copy_button):
            widget.setVisible(summary is not None)
        self.start.setText(tr("Resumir") if summary is None else tr("Volver a resumir"))
        if summary is None:
            self.text.clear()
            return
        self.about.setText("\n".join((
            *((tr("Has cambiado el documento después de este resumen. Puede no coincidir."),) if summary.outdated else ()),
            tr("{0} · Hecho con IA. Comprueba los datos importantes en su página.").format(summary.pages), *summary.notices)))
        if changed:
            self.render_text()

    def render_text(self):
        document = self.text.document()
        features = QTextDocument.MarkdownFeature
        document.setMarkdown(re.sub(r"\[(p\.\s*(\d+)[^\]\n]*)\](?!\()", r"[\1](#page-\2)", self.summary.text),
                             features.MarkdownDialectGitHub | features.MarkdownNoHTML)
        document.setIndentWidth(14)
        dark = self.palette().text().color().lightness() > 128
        link = QTextCharFormat()
        link.setForeground(QColor("#6ee7b7" if dark else "#236152"))
        link.setBackground(QColor("#17302a" if dark else "#e3f2ea"))
        link.setFontUnderline(False)
        heading = QTextCharFormat()
        heading.setProperty(QTextFormat.Property.FontSizeAdjustment, 1)
        cursor = QTextCursor(document)
        block = document.begin()
        while block.isValid():
            cursor.setPosition(block.position())
            spacing = QTextBlockFormat()
            spacing.setTopMargin(14 if block.blockFormat().headingLevel() else 5)
            cursor.mergeBlockFormat(spacing)
            links = []
            fragments = block.begin()
            while not fragments.atEnd():
                fragment = fragments.fragment()
                if fragment.charFormat().anchorHref().startswith("#page-"):
                    links.append((fragment.position(), fragment.length()))
                fragments += 1
            spans = [(block.position(), block.length() - 1, heading)] if block.blockFormat().headingLevel() else []
            for start, length, style in [*spans, *((*span, link) for span in links)]:
                cursor.setPosition(start)
                cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
                cursor.mergeCharFormat(style)
            block = block.next()
        self.text.moveCursor(QTextCursor.MoveOperation.Start)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and getattr(self, "summary", None):
            QTimer.singleShot(0, self, lambda: self.summary and self.render_text())

    def copy(self):
        # Copy from a text widget: clipboard data made in Python can crash Qt when the app closes.
        clean = SummaryText()
        clean.setHtml(re.sub(r"</?a\b[^>]*>|<img\b[^>]*>", "", self.text.toHtml()))
        clean.selectAll()
        clean.copy()

    @staticmethod
    def follow(url, show_page):
        page = re.fullmatch(r"#page-(\d{1,6})", url.toString())
        if page:
            show_page(int(page.group(1)) - 1)

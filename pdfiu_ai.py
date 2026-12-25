"""Dialogs for private data review, AI settings, and document summaries."""

import re

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from ai_client import AIConfig, PROVIDERS, list_models, load_key, save_key, service_url
from pdfiu_views import button
from translations import tr


def kind_label(kind):
    return {
        "id": tr("DNI y NIE"), "company": tr("CIF de empresas"), "iban": tr("Cuentas bancarias (IBAN)"),
        "card": tr("Tarjetas"), "social": tr("Números de la Seguridad Social"), "phone": tr("Teléfonos"),
        "email": tr("Correos electrónicos"), "plate": tr("Matrículas"), "person": tr("Personas"),
        "address": tr("Direcciones"), "organization": tr("Empresas"), "other": tr("Otros datos"),
    }[kind]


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
        self.model.setEditText(preferences.value("ia/modelo", ""))
        self.provider.currentIndexChanged.connect(self.show_provider)

    def show_provider(self):
        code = self.provider.currentData()
        self.url.setText(PROVIDERS[code][1])
        self.url.setReadOnly(code not in ("ollama", "custom"))
        self.model.clear()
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


class PrivateDataDialog(QDialog):
    """Review what was found. Nothing is marked until the user accepts."""

    def __init__(self, matches, notices, show_page, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Datos privados encontrados"))
        self.resize(560, 520)
        layout = QVBoxLayout(self)
        intro = QLabel(tr("Quita la marca de lo que quieras conservar. Pulsa un dato para ver su página. "
                          "La búsqueda puede pasar datos por alto, así que revisa el documento antes de compartirlo."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        for text in notices:
            label = QLabel(text, objectName="muted")
            label.setWordWrap(True)
            layout.addWidget(label)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName(tr("Datos privados encontrados"))
        groups = {}
        for match in matches:
            groups.setdefault(match.kind, []).append(match)
        for kind, members in groups.items():
            group = QTreeWidgetItem(self.tree, [f"{kind_label(kind)} ({len(members)})"])
            group.setFlags(group.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
            for match in members:
                label = match.text + tr(" · pág. {0}").format(match.page + 1)
                item = QTreeWidgetItem(group, [label if match.boxes else label + tr(" · márcalo a mano")])
                item.setData(0, Qt.ItemDataRole.UserRole, match)
                item.setCheckState(0, Qt.CheckState.Checked if match.boxes else Qt.CheckState.Unchecked)
                if not match.boxes:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            group.setExpanded(True)
        self.tree.currentItemChanged.connect(lambda item, _: self.reveal(item, show_page))
        self.tree.itemChanged.connect(self.update_button)
        layout.addWidget(self.tree, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.accept_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.update_button()

    @staticmethod
    def reveal(item, show_page):
        match = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if match is not None:
            show_page(match.page)

    def update_button(self, *_):
        count = len(self.selected())
        self.accept_button.setText(tr("Marcar para censurar ({0})").format(count))
        self.accept_button.setEnabled(count > 0)

    def selected(self):
        groups = (self.tree.topLevelItem(index) for index in range(self.tree.topLevelItemCount()))
        items = (group.child(index) for group in groups for index in range(group.childCount()))
        return [item.data(0, Qt.ItemDataRole.UserRole) for item in items if item.checkState(0) == Qt.CheckState.Checked
                and item.data(0, Qt.ItemDataRole.UserRole).boxes]


class SummaryDialog(QDialog):
    def __init__(self, name, summary, notices, show_page, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(tr("Resumen de {0}").format(name))
        self.resize(620, 620)
        layout = QVBoxLayout(self)
        for text in (tr("Resumen hecho con IA. Comprueba los datos importantes en su página."), *notices):
            label = QLabel(text, objectName="muted")
            label.setWordWrap(True)
            layout.addWidget(label)
        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        self.text.setMarkdown(re.sub(r"\[(p\.\s*(\d+)[^\]\n]*)\](?!\()", r"[\1](#page-\2)", summary))
        self.text.anchorClicked.connect(lambda url: self.follow(url, show_page))
        layout.addWidget(self.text, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(tr("Cerrar"))
        buttons.addButton(button("Copiar resumen", lambda: QApplication.clipboard().setText(summary)),
                          QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def follow(url, show_page):
        page = re.fullmatch(r"#page-(\d{1,6})", url.toString())
        if page:
            show_page(int(page.group(1)) - 1)

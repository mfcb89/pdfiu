import importlib.util
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from private_data import find_private_data

READY = all(importlib.util.find_spec(name) for name in ("PySide6", "pypdf", "pypdfium2", "reportlab", "PIL"))


class PatternTests(unittest.TestCase):
    def found(self, text, extra=()):
        return [(item.kind, text[item.start:item.end]) for item in find_private_data(text, extra)]

    def test_recognizes_each_kind(self):
        for kind, value in (
            ("id", "12345678Z"), ("id", "12.345.678-Z"), ("id", "12345678 z".replace(" ", "")), ("id", "X1234567L"),
            ("company", "B12345674"), ("company", "B-12345674"),
            ("iban", "ES9121000418450200051332"), ("iban", "ES91 2100 0418 4502 0005 1332"),
            ("iban", "ES91 2100 0418\r\n4502 0005 1332"), ("iban", "DE89370400440532013000"),
            ("card", "4111 1111 1111 1111"), ("social", "28/12345678/40"),
            ("phone", "612345678"), ("phone", "+34 612 34 56 78"), ("phone", "965 123 456"), ("phone", "+44 20 7946 0958"),
            ("email", "ana.lopez@correo.example.es"), ("plate", "1234 BCD"),
        ):
            with self.subTest(value):
                self.assertEqual(self.found(f"Dato: {value}, fin."), [(kind, value)])

    def test_ignores_ordinary_numbers(self):
        for text in ("Total 1.234.567,89 €", "25/12/2026", "Ref. 4111 1111 1111 1112", "Artículo 1234", "página 612", "2026-12-25 10:30"):
            with self.subTest(text):
                self.assertEqual(self.found(text), [])

    def test_literals_match_every_appearance(self):
        text = "Ana López Gil firma. ANA  LÓPEZ\r\nGIL acepta. Mariana López no."
        self.assertEqual(self.found(text, [("person", "Ana López"), ("person", "Ana López Gil")]),
                         [("person", "Ana López Gil"), ("person", "ANA  LÓPEZ\r\nGIL")])

    def test_literal_containing_a_pattern_is_kept_whole(self):
        text = "Calle Mayor 5, tel. 612345678, Elche"
        self.assertIn(("address", text), self.found(text, [("address", text)]))


class FakeService(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.answer()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path, self.headers.get("Authorization"), body))
        self.answer()

    def answer(self):
        status, payload, headers = self.server.replies.pop(0)
        raw = json.dumps(payload).encode()
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def chat(content, reason="stop"):
    return 200, {"choices": [{"message": {"content": content}, "finish_reason": reason}]}, {}


class ServiceCase(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeService)
        server.replies, server.seen = [], []
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.server = server
        self.url = f"http://127.0.0.1:{server.server_port}/v1"


@unittest.skipUnless(READY, "PySide6 or PDF dependencies not installed in this environment")
class ClientTests(ServiceCase):
    def setUp(self):
        super().setUp()
        import ai_client

        self.ai = ai_client
        self.config = ai_client.AIConfig(self.url, "modelo", "secreta")

    def test_summary_sends_key_model_and_page_marks(self):
        self.server.replies = [chat("<think>mmm</think>Es un contrato [p. 2].")]
        result = self.ai.summarize(self.config, [(1, "Contrato de alquiler")], "español", lambda *_: None)
        self.assertEqual(result, ("Es un contrato [p. 2].", False))
        path, key, body = self.server.seen[0]
        self.assertEqual((path, key, body["model"]), ("/v1/chat/completions", "Bearer secreta", "modelo"))
        self.assertIn("[p. 2]\nContrato de alquiler", body["messages"][1]["content"])

    def test_long_document_is_split_without_losing_text_and_then_combined(self):
        pages = [(index, f"inicio{index} " + "x" * 5000 + f" final{index}") for index in range(3)]
        self.server.replies = [chat("uno"), chat("dos", "length"), chat("tres"), chat("todo")]
        self.assertEqual(self.ai.summarize(self.config, pages, "español", lambda *_: None), ("todo", True))
        sent = "".join(body["messages"][1]["content"] for _, _, body in self.server.seen[:3])
        for index in range(3):
            self.assertIn(f"inicio{index}", sent)
            self.assertIn(f"final{index}", sent)
        self.assertIn("uno", self.server.seen[3][2]["messages"][1]["content"])

    def test_page_longer_than_the_model_window_overlaps(self):
        text = "".join(chr(97 + index % 26) for index in range(20_000))
        blocks = self.ai.page_chunks([(0, text)], 8000)
        self.assertEqual(len(blocks), 3)
        for start in range(0, 20_000 - 100, 97):
            self.assertTrue(any(text[start:start + 100] in block for block in blocks), start)

    def test_detection_reads_fenced_json(self):
        self.server.replies = [chat('```json\n[{"texto": "Ana López", "tipo": "persona"}, {"texto": "Exp. 7", "tipo": "raro"}]\n```')]
        self.assertEqual(self.ai.detect(self.config, [(0, "x")], lambda *_: None), [("person", "Ana López"), ("other", "Exp. 7")])

    def test_unusable_detection_is_an_error_and_not_an_empty_result(self):
        for reply in (chat("No puedo ayudarte."), chat('[{"texto": "Ana"', "length"), chat('[{"nombre": "Ana"}]'), chat(None)):
            self.server.replies = [reply]
            with self.subTest(reply), self.assertRaises(self.ai.AIError):
                self.ai.detect(self.config, [(0, "x")], lambda *_: None)

    def test_redirect_does_not_forward_the_key(self):
        self.server.replies = [(302, {}, {"Location": f"{self.url}/otro"}), chat("robada")]
        with self.assertRaises(self.ai.AIError):
            self.ai.ask(self.config, "a", "b")
        self.assertEqual(len(self.server.replies), 1)

    def test_service_message_is_shown(self):
        self.server.replies = [(401, {"error": {"message": "Bad key"}}, {})]
        with self.assertRaisesRegex(self.ai.AIError, "Bad key"):
            self.ai.ask(self.config, "a", "b")

    def test_plain_http_only_in_the_local_network(self):
        for good in ("https://api.example.com/v1", "http://localhost:11434/v1", "http://192.168.1.20:1234/v1"):
            self.assertEqual(self.ai.service_url(good + "/"), good)
        for bad in ("http://api.example.com/v1", "file:///c:/x", "https://a:b@example.com", "", "https://", "http://localhost:puerto"):
            with self.subTest(bad), self.assertRaises(self.ai.AIError):
                self.ai.service_url(bad)


@unittest.skipUnless(READY, "PySide6 or PDF dependencies not installed in this environment")
class PrivateDataWindowTests(ServiceCase):
    def setUp(self):
        super().setUp()
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QEvent, QSettings
        from PySide6.QtWidgets import QApplication
        from reportlab.pdfgen.canvas import Canvas
        import pdfiu

        self.pdfiu = pdfiu
        self.app = QApplication.instance() or QApplication([])
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "carta.pdf"
        canvas = Canvas(str(self.source), pagesize=(400, 400))
        canvas.drawString(50, 300, "Ana Prueba con DNI 12345678Z")
        canvas.showPage()
        canvas.drawString(50, 300, "Firmado por Ana Prueba")
        canvas.showPage()
        canvas.showPage()
        canvas.save()
        self.preferences = QSettings(str(self.folder / "p.ini"), QSettings.Format.IniFormat)
        self.window = pdfiu.PDFiu(show_startup=False, preferences=self.preferences)

        def close():
            self.window.redaction_boxes.clear()
            self.window.close()
            self.window.deleteLater()
            self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.app.processEvents()

        self.addCleanup(close)
        self.window.load(self.source)

    def wait(self):
        deadline = time.monotonic() + 20
        while self.window.job is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.005)
        self.assertIsNone(self.window.job)

    def configure(self):
        self.preferences.setValue("ia/proveedor", "custom")
        self.preferences.setValue("ia/url", self.url)
        self.preferences.setValue("ia/modelo", "modelo")

    def test_ai_and_patterns_mark_and_redact_without_leaving_text(self):
        import pdf_ops
        from pypdf import PdfReader

        self.configure()
        self.server.replies = [chat('[{"texto": "Ana Prueba", "tipo": "persona"}, {"texto": "Inventado", "tipo": "persona"}]')]
        seen = {}

        def accept(dialog):
            from PySide6.QtWidgets import QLabel

            seen["matches"] = [(item.page, item.kind, item.text) for item in dialog.selected()]
            seen["notes"] = " ".join(label.text() for label in dialog.findChildren(QLabel))
            return dialog.DialogCode.Accepted

        with patch("pdfiu_ai.load_key", return_value=""), patch.object(self.pdfiu.PrivateDataDialog, "exec", accept):
            self.window.find_private_data(use_ai=True)
            self.wait()
        self.assertCountEqual(seen["matches"], [(0, "person", "Ana Prueba"), (0, "id", "12345678Z"), (1, "person", "Ana Prueba")])
        self.assertIn("Inventado", seen["notes"])
        self.assertIn(": 3.", seen["notes"])
        self.assertEqual({page: len(boxes) for page, boxes in self.window.redaction_boxes.items()}, {0: 2, 1: 1})
        target = self.folder / "censurada.pdf"
        pdf_ops.redact_copy(self.source, target, self.window.redaction_boxes, lambda *_: None)
        self.assertEqual("".join(page.extract_text() for page in PdfReader(target).pages).strip(), "")
        x1, y1, x2, y2 = self.window.redaction_boxes[0][1]
        with pdf_ops.pdfium_reader(target) as document:
            image = pdf_ops.render_page(document, 0, dpi=72)
            width, height = image.size
            middle = image.getpixel((round((x1 + x2) / 2 * width / 400), round((400 - (y1 + y2) / 2) * height / 400)))
        self.assertTrue(all(channel < 40 for channel in middle[:3]), middle)

    def test_one_text_is_marked_everywhere_and_a_click_removes_one_mark(self):
        from PySide6.QtCore import QPointF, QRectF

        with patch.object(self.pdfiu.QInputDialog, "getText", return_value=("ana prueba", True)), \
                patch.object(self.pdfiu.PrivateDataDialog, "exec", lambda dialog: dialog.DialogCode.Accepted):
            self.window.find_text_to_redact()
            self.wait()
        self.assertEqual({page: len(boxes) for page, boxes in self.window.redaction_boxes.items()}, {0: 1, 1: 1})
        x1, y1, x2, y2 = self.window.redaction_boxes[0][0]
        self.window.handle_rectangle(QRectF(QPointF(1, 1), QPointF(1, 1)))
        self.assertEqual(len(self.window.redaction_boxes[0]), 1)
        point = QPointF(*self.window.coordinates.device((x1 + x2) / 2, (y1 + y2) / 2))
        self.window.handle_rectangle(QRectF(point, point))
        self.assertEqual(list(self.window.redaction_boxes), [1])

    def test_cancelled_review_marks_nothing(self):
        with patch.object(self.pdfiu.PrivateDataDialog, "exec", lambda dialog: dialog.DialogCode.Rejected):
            self.window.find_private_data()
            self.wait()
        self.assertEqual(self.window.redaction_boxes, {})
        self.assertEqual(self.server.seen, [])

    def test_summary_links_open_their_page(self):
        from PySide6.QtCore import QUrl

        self.configure()
        self.server.replies = [chat("Firma en [p. 2].")]
        with patch("pdfiu_ai.load_key", return_value=""), \
                patch.object(self.pdfiu.QInputDialog, "getText", return_value=("1-2", True)):
            self.window.summarize_document()
            self.wait()
        dialog = self.window.findChild(self.pdfiu.SummaryDialog)
        self.assertIn('href="#page-2"', dialog.text.toHtml())
        dialog.text.anchorClicked.emit(QUrl("#page-2"))
        self.assertEqual(self.window.current, 1)
        dialog.close()

    def test_settings_keep_the_key_out_of_the_preferences_file(self):
        from pdfiu_ai import AISettingsDialog, stored_ai_config

        keys = {}
        with patch("pdfiu_ai.load_key", lambda provider: keys.get(provider, "")), \
                patch("pdfiu_ai.save_key", keys.__setitem__):
            self.assertIsNone(stored_ai_config(self.preferences))
            dialog = AISettingsDialog(self.preferences, self.window)
            dialog.provider.setCurrentIndex(dialog.provider.findData("openrouter"))
            dialog.key.setText(" clave-secreta ")
            dialog.model.setEditText("uno/modelo")
            dialog.save()
            config = stored_ai_config(self.preferences)
        self.assertEqual((config.url, config.model, config.key),
                         ("https://openrouter.ai/api/v1", "uno/modelo", "clave-secreta"))
        self.assertNotIn("clave-secreta", (self.folder / "p.ini").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

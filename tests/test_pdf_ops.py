import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HAS_PDF_DEPS = all(importlib.util.find_spec(m) is not None for m in ("pypdf", "pypdfium2", "reportlab", "PIL"))


def _make_text_pdf(destination, pages):
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(destination), pagesize=(595, 842))
    for text in pages:
        c.setFont("Helvetica", 12)
        c.drawString(72, 750, text)
        c.showPage()
    c.save()


@unittest.skipUnless(HAS_PDF_DEPS, "PDF dependencies not installed in this environment")
class PdfOpsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._patch = patch.dict(sys.modules, {"translations": type("M", (), {"tr": staticmethod(lambda s: s)})()})
        cls._patch.start()
        import pdf_ops
        cls.pdf_ops = pdf_ops

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()

    def test_page_range_parsing(self):
        self.assertEqual(self.pdf_ops.page_range("1,3-5", 6), [0, 2, 3, 4])
        self.assertEqual(self.pdf_ops.page_range("2", 5), [1])
        with self.assertRaises(ValueError):
            self.pdf_ops.page_range("0", 5)
        with self.assertRaises(ValueError):
            self.pdf_ops.page_range("1-9", 5)

    def test_blank_merge_edit_protect_unlock_and_search(self):
        from pypdf import PdfReader

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blank = root / "blank.pdf"
            self.pdf_ops.blank_pdf(blank, 595, 842)
            self.assertEqual(len(PdfReader(str(blank)).pages), 1)

            a = root / "a.pdf"
            b = root / "b.pdf"
            _make_text_pdf(a, ["Plano general de medición", "Detalle de estructura"])
            _make_text_pdf(b, ["Memoria de cálculo"])

            merged = root / "merged.pdf"
            self.pdf_ops.merge(
                [a, b], merged, with_index=True, names={str(a): "Planos", str(b): "Memoria"}
            )
            self.assertEqual(len(PdfReader(str(merged)).pages), 3)

            # Reorder & extract subset
            edited = root / "edited.pdf"
            self.pdf_ops.edit_pages(merged, edited, [2, 0])
            self.assertEqual(len(PdfReader(str(edited)).pages), 2)
            with self.pdf_ops.page_text(edited, 0) as text_page:
                self.assertIn("Memoria", text_page.get_text_bounded())
            with self.pdf_ops.page_text(edited, 1) as text_page:
                self.assertIn("Plano", text_page.get_text_bounded())

            # Search with and without accent matching
            hits_no_accents = self.pdf_ops.search_document(edited, "medicion", lambda *_: None, match_accents=False)
            self.assertEqual(len(hits_no_accents), 1)
            hits_exact = self.pdf_ops.search_document(edited, "medicion", lambda *_: None, match_accents=True)
            self.assertEqual(len(hits_exact), 0)

            # Protect with password and unlock
            protected = root / "protected.pdf"
            self.pdf_ops.protect_copy(edited, protected, "secreto123")
            self.assertTrue(PdfReader(str(protected)).is_encrypted)

            unlocked = root / "unlocked.pdf"
            self.pdf_ops.unlock_pdf(protected, unlocked, password="secreto123")
            self.assertFalse(PdfReader(str(unlocked)).is_encrypted)
            self.assertEqual(len(PdfReader(str(unlocked)).pages), 2)

    def test_redact_copy_destroys_text_and_strips_metadata(self):
        from pypdf import PdfReader, PdfWriter

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "secret_raw.pdf"
            _make_text_pdf(raw, ["DATO CONFIDENCIAL 12345678Z"])
            src = root / "secret.pdf"
            writer = PdfWriter(clone_from=PdfReader(str(raw)))
            writer.add_metadata({"/Author": "Autor Secreto", "/Title": "Titulo Privado"})
            with src.open("wb") as stream:
                writer.write(stream)

            redacted = root / "redacted.pdf"
            self.pdf_ops.redact_copy(src, redacted, {0: [(60, 730, 350, 775)]}, lambda *_: None)
            with self.pdf_ops.page_text(redacted, 0) as text_page:
                extracted = text_page.get_text_bounded()
            self.assertNotIn("CONFIDENCIAL", extracted)
            self.assertNotIn("12345678Z", extracted)
            meta = PdfReader(str(redacted)).metadata or {}
            self.assertNotEqual(meta.get("/Author"), "Autor Secreto")
            self.assertNotEqual(meta.get("/Title"), "Titulo Privado")

    def test_compress_copy_reduces_image_pdf_size(self):
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "heavy.pdf"
            img = Image.effect_noise((1400, 1400), 40).convert("RGB")
            c = canvas.Canvas(str(src), pagesize=(595, 842))
            c.drawImage(ImageReader(img), 40, 120, width=500, height=500)
            c.showPage()
            c.save()

            compressed = root / "compressed.pdf"
            before, after, _, _ = self.pdf_ops.compress_copy(src, compressed, quality=65, dpi=150, allow_larger=False)
            self.assertGreater(before, after)
            self.assertTrue(compressed.is_file())

    def test_split_pdf_and_edit_pages_rotations(self):
        from pypdf import PdfReader

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "multi.pdf"
            _make_text_pdf(src, ["Hoja 1", "Hoja 2", "Hoja 3", "Hoja 4", "Hoja 5"])

            parts_dir = root / "parts"
            created = self.pdf_ops.split_pdf(src, parts_dir, every=2, stem="dossier")
            self.assertEqual(len(created), 3)
            self.assertEqual([len(PdfReader(str(p)).pages) for p in created], [2, 2, 1])

            reordered = root / "reordered.pdf"
            self.pdf_ops.edit_pages(src, reordered, [4, 0, 2], rotations={0: 90, 2: 180})
            reader = PdfReader(str(reordered))
            self.assertEqual(len(reader.pages), 3)
            self.assertEqual(reader.pages[0].rotation % 360, 90)
            self.assertEqual(reader.pages[2].rotation % 360, 180)

    def test_compress_strips_bloat_and_metadata(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base = root / "base.pdf"
            _make_text_pdf(base, ["Texto importante de prueba"])
            bloated = root / "bloated.pdf"
            out = root / "out.pdf"

            writer = PdfWriter(clone_from=PdfReader(str(base)))
            piece_stream = DecodedStreamObject()
            piece_stream.set_data(b"ADOBE_PRIVATE_DATA_" * 4000)
            piece_ref = writer._add_object(piece_stream)
            writer.pages[0][NameObject("/PieceInfo")] = DictionaryObject({NameObject("/Illustrator"): piece_ref})
            meta_stream = DecodedStreamObject()
            meta_stream[NameObject("/Type")] = NameObject("/Metadata")
            meta_stream.set_data(b"<x:xmpmeta>" + (b"X" * 20000) + b"</x:xmpmeta>")
            writer.root_object[NameObject("/Metadata")] = writer._add_object(meta_stream)
            with bloated.open("wb") as handle:
                writer.write(handle)

            before, after, _, _ = self.pdf_ops.compress_copy(bloated, out, quality=None, strip_bloat=True, clean_metadata=True)
            self.assertLess(after, before * 0.4)
            cleaned = PdfReader(str(out))
            self.assertNotIn("/PieceInfo", cleaned.pages[0])
            self.assertNotIn("/Metadata", cleaned.root_object)

    def test_compress_handles_smask_icc_and_grayscale(self):
        from io import BytesIO
        from PIL import Image
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import ArrayObject, DecodedStreamObject, NameObject, NumberObject

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "images.pdf"
            out_rgb = root / "out_rgb.pdf"
            out_gray = root / "out_gray.pdf"

            # Create a 600x600 RGBA photo-like image embedded via reportlab (generates RGB + /SMask)
            img = Image.new("RGBA", (600, 600))
            px = img.load()
            for y in range(600):
                for x in range(600):
                    px[x, y] = ((x * 3) % 256, (y * 5) % 256, ((x + y) * 7) % 256, 200 if x > 100 else 255)
            png_buf = BytesIO()
            img.save(png_buf, format="PNG")
            png_buf.seek(0)

            from reportlab.lib.utils import ImageReader
            from reportlab.pdfgen.canvas import Canvas

            canvas = Canvas(str(src), pagesize=(300, 300))
            canvas.drawImage(ImageReader(png_buf), 20, 20, width=144, height=144, mask="auto")
            canvas.save()

            # Also test ICCBased RGB wrapping on the main image XObject
            reader = PdfReader(str(src))
            writer = PdfWriter(clone_from=reader)
            xobjs = writer.pages[0]["/Resources"]["/XObject"].get_object()
            for ref in xobjs.values():
                obj = ref.get_object()
                if obj.get("/Subtype") == "/Image" and obj.get("/ColorSpace") == "/DeviceRGB":
                    icc = DecodedStreamObject()
                    icc[NameObject("/N")] = NumberObject(3)
                    icc.set_data(b"\x00" * 128)
                    obj[NameObject("/ColorSpace")] = ArrayObject([NameObject("/ICCBased"), writer._add_object(icc)])
            with src.open("wb") as handle:
                writer.write(handle)

            before, after_rgb, optimized, resized = self.pdf_ops.compress_copy(src, out_rgb, quality=75, dpi=96, compact=True)
            self.assertLess(after_rgb, before)
            self.assertGreaterEqual(optimized, 1)
            self.assertGreaterEqual(resized, 1)

            _, after_gray, _, _ = self.pdf_ops.compress_copy(src, out_gray, quality=75, dpi=96, compact=True, grayscale=True)
            self.assertLess(after_gray, before)
            gray_reader = PdfReader(str(out_gray))
            gray_xobjs = gray_reader.pages[0]["/Resources"]["/XObject"].get_object()
            image_cs = [ref.get_object().get("/ColorSpace") for ref in gray_xobjs.values() if ref.get_object().get("/Subtype") == "/Image"]
            self.assertIn("/DeviceGray", image_cs)

    def test_compress_handles_token_limit_stream_fallback(self):
        from io import BytesIO
        from unittest.mock import patch
        from PIL import Image
        from pypdf import PageObject
        from pypdf.errors import LimitReachedError
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen.canvas import Canvas

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "gis_heavy.pdf"
            out = root / "gis_compressed.pdf"
            img = Image.new("RGB", (900, 900))
            px = img.load()
            for y in range(900):
                for x in range(900):
                    px[x, y] = ((x * 3) % 256, (y * 5) % 256, ((x + y) * 7) % 256)
            buf = BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            c = Canvas(str(src), pagesize=(300, 300))
            c.drawImage(ImageReader(buf), 20, 20, width=200, height=200)
            c.save()

            def boom(self_page):
                raise LimitReachedError("Reached maximum number of tokens per stream.")

            with patch.object(PageObject, "get_contents", boom):
                before, after, optimized, resized = self.pdf_ops.compress_copy(src, out, quality=75, dpi=96, compact=True)
            self.assertLess(after, before)
            self.assertGreaterEqual(optimized, 1)
            self.assertGreaterEqual(resized, 1)

    def test_compress_rasterize_heavy_vector_pages(self):
        from pypdf import PdfReader
        from reportlab.pdfgen.canvas import Canvas

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "vector_plan.pdf"
            out = root / "rasterized.pdf"
            c = Canvas(str(src), pagesize=(400, 400))
            # Page 1: lightweight text page (should remain selectable text)
            c.drawString(40, 350, "Memoria tecnica texto normal")
            c.showPage()
            # Page 2: dense irregular vector plan (heavy stream like CAD/GIS)
            c.setLineWidth(0.4)
            x, y = 20.0, 20.0
            for k in range(6000):
                nx = (x * 1.37 + k * 7.13) % 360.0 + 20.0
                ny = (y * 1.71 + k * 3.91) % 360.0 + 20.0
                c.line(x, y, nx, ny)
                x, y = nx, ny
            c.save()

            before, after, optimized, resized = self.pdf_ops.compress_copy(
                src, out, quality=70, dpi=72, compact=True,
                rasterize_mode="heavy", heavy_threshold=5_000,
            )
            self.assertLess(after, before)
            self.assertGreaterEqual(resized, 1)
            reader = PdfReader(str(out))
            self.assertEqual(len(reader.pages), 2)
            # Page 1 stayed vector text
            self.assertIn("Memoria tecnica", reader.pages[0].extract_text() or "")
            # Page 2 was rasterized to a JPEG /Image XObject
            xobjs = reader.pages[1]["/Resources"].get("/XObject", {})
            self.assertIn("/Im0", xobjs)
            self.assertEqual(xobjs["/Im0"].get_object().get("/Filter"), "/DCTDecode")

    def test_add_signature_stamp_png_and_pdf(self):
        from PIL import Image, ImageDraw
        from pypdf import PdfReader

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base = root / "contract.pdf"
            _make_text_pdf(base, ["Contrato original con texto seleccionable"])
            stamp_jpg = root / "firma.jpg"
            stamp_pdf = root / "firma.pdf"
            out_jpg = root / "signed_jpg.pdf"
            out_pdf = root / "signed_pdf.pdf"

            img = Image.new("RGB", (240, 100), "white")
            draw = ImageDraw.Draw(img)
            draw.line([(20, 70), (120, 20), (210, 65)], fill=(15, 35, 95), width=6)
            img.save(stamp_jpg, format="JPEG")
            _make_text_pdf(stamp_pdf, ["Firma S.L."])

            self.pdf_ops.add_signature_stamp(base, out_jpg, 0, (100, 100, 260, 170), stamp_jpg, remove_white=True)
            self.pdf_ops.add_signature_stamp(base, out_pdf, 0, (100, 100, 260, 170), stamp_pdf, remove_white=True)

            for out in (out_jpg, out_pdf):
                reader = PdfReader(str(out))
                self.assertEqual(len(reader.pages), 1)
                self.assertIn("Contrato original", reader.pages[0].extract_text() or "")
                xobjs = reader.pages[0]["/Resources"].get("/XObject", {})
                self.assertGreater(len(xobjs), 0)

    def test_images_to_pdf_supports_common_formats_and_multipage_tiff(self):
        from PIL import Image
        from pypdf import PdfReader

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            jpg = root / "foto.jpg"
            png = root / "transp.png"
            webp = root / "web.webp"
            bmp = root / "plano.bmp"
            gif = root / "icono.gif"
            tiff = root / "multi.tiff"
            out = root / "converted.pdf"

            Image.new("RGB", (120, 80), (40, 120, 200)).save(jpg, format="JPEG")
            Image.new("RGBA", (100, 100), (200, 40, 40, 128)).save(png, format="PNG")
            Image.new("RGB", (90, 90), (40, 180, 90)).save(webp, format="WEBP")
            Image.new("RGB", (80, 60), (220, 200, 50)).save(bmp, format="BMP")
            Image.new("P", (64, 64)).save(gif, format="GIF")
            f1 = Image.new("RGB", (100, 80), (10, 20, 30))
            f2 = Image.new("RGB", (100, 80), (180, 190, 200))
            f1.save(tiff, format="TIFF", save_all=True, append_images=[f2])

            sources = [(p, 0) for p in (jpg, png, webp, bmp, gif, tiff)]
            self.pdf_ops.images_to_pdf(sources, out, lambda *_: None)
            reader = PdfReader(str(out))
            # 5 single images + 2 frames in multi-page TIFF = 7 pages
            self.assertEqual(len(reader.pages), 7)

    def test_readonly_form_field_text_is_selectable_and_searchable(self):
        from pypdf import PdfReader
        from reportlab.pdfgen.canvas import Canvas

        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "diploma_form.pdf"
            canvas = Canvas(str(src), pagesize=(595, 842))
            canvas.setFont("Helvetica", 12)
            canvas.drawString(72, 760, "Certificado de asistencia")
            canvas.acroForm.textfield(
                name="nombreAlumno",
                value="Nombre Campo Solo Lectura",
                x=72,
                y=700,
                width=300,
                height=24,
                fontName="Helvetica",
                fontSize=12,
                fieldFlags="readOnly",
            )
            canvas.showPage()
            canvas.save()

            before_bytes = src.read_bytes()
            with self.pdf_ops.page_text(src, 0) as content:
                extracted = content.get_text_range()
            self.assertIn("Certificado de asistencia", extracted)
            self.assertIn("Nombre Campo Solo Lectura", extracted)

            hits = self.pdf_ops.search_document(src, "Solo Lectura", lambda *_: None)
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0][0], 0)
            # Original PDF on disk remains untouched and unflattened.
            self.assertEqual(src.read_bytes(), before_bytes)
            self.assertIn("/AcroForm", PdfReader(str(src)).root_object)

    def test_form_radio_buttons_checkbox_groups_reset_and_text(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import (
            ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject,
            NameObject, NumberObject, RectangleObject, TextStringObject,
        )

        def make_box_ap(writer, filled):
            stream = DecodedStreamObject()
            stream[NameObject("/Type")] = NameObject("/XObject")
            stream[NameObject("/Subtype")] = NameObject("/Form")
            stream[NameObject("/BBox")] = RectangleObject([0, 0, 20, 20])
            data = b"0 0 0 rg 2 2 16 16 re f" if filled else b"1 1 1 rg 0 0 20 20 re f"
            stream.set_data(data)
            return writer._add_object(stream)

        def build_form_pdf(path):
            writer = PdfWriter()
            page = writer.add_blank_page(width=400, height=300)
            annots = ArrayObject()
            fields_arr = ArrayObject()

            # 1. Radio group "cumple": SI (/Si) and NO (/No)
            radio_parent = DictionaryObject({
                NameObject("/FT"): NameObject("/Btn"),
                NameObject("/Ff"): NumberObject(1 << 15),
                NameObject("/T"): TextStringObject("cumple"),
                NameObject("/V"): NameObject("/Si"),
                NameObject("/Kids"): ArrayObject(),
            })
            radio_parent_ref = writer._add_object(radio_parent)
            for state, rect, active in (("/Si", [40, 200, 60, 220], True), ("/No", [100, 200, 120, 220], False)):
                ap_dict = DictionaryObject({
                    NameObject(state): make_box_ap(writer, True),
                    NameObject("/Off"): make_box_ap(writer, False),
                })
                kid = DictionaryObject({
                    NameObject("/Type"): NameObject("/Annot"),
                    NameObject("/Subtype"): NameObject("/Widget"),
                    NameObject("/Rect"): RectangleObject(rect),
                    NameObject("/Parent"): radio_parent_ref,
                    NameObject("/AS"): NameObject(state if active else "/Off"),
                    NameObject("/AP"): DictionaryObject({NameObject("/N"): ap_dict}),
                })
                kid_ref = writer._add_object(kid)
                radio_parent[NameObject("/Kids")].append(kid_ref)
                annots.append(kid_ref)
            fields_arr.append(radio_parent_ref)

            # 2. Mutually exclusive checkbox group "aticos" (Ff = 0, two kids /Si and /No)
            chk_parent = DictionaryObject({
                NameObject("/FT"): NameObject("/Btn"),
                NameObject("/Ff"): NumberObject(0),
                NameObject("/T"): TextStringObject("aticos"),
                NameObject("/V"): NameObject("/No"),
                NameObject("/Kids"): ArrayObject(),
            })
            chk_parent_ref = writer._add_object(chk_parent)
            for state, rect, active in (("/Si", [40, 150, 60, 170], False), ("/No", [100, 150, 120, 170], True)):
                ap_dict = DictionaryObject({
                    NameObject(state): make_box_ap(writer, True),
                    NameObject("/Off"): make_box_ap(writer, False),
                })
                kid = DictionaryObject({
                    NameObject("/Type"): NameObject("/Annot"),
                    NameObject("/Subtype"): NameObject("/Widget"),
                    NameObject("/Rect"): RectangleObject(rect),
                    NameObject("/Parent"): chk_parent_ref,
                    NameObject("/AS"): NameObject(state if active else "/Off"),
                    NameObject("/AP"): DictionaryObject({NameObject("/N"): ap_dict}),
                })
                kid_ref = writer._add_object(kid)
                chk_parent[NameObject("/Kids")].append(kid_ref)
                annots.append(kid_ref)
            fields_arr.append(chk_parent_ref)

            # 3. Standalone checkbox "aceptar"
            single_cb = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Btn"),
                NameObject("/Ff"): NumberObject(0),
                NameObject("/T"): TextStringObject("aceptar"),
                NameObject("/V"): NameObject("/Off"),
                NameObject("/AS"): NameObject("/Off"),
                NameObject("/Rect"): RectangleObject([40, 100, 60, 120]),
                NameObject("/AP"): DictionaryObject({
                    NameObject("/N"): DictionaryObject({
                        NameObject("/Yes"): make_box_ap(writer, True),
                        NameObject("/Off"): make_box_ap(writer, False),
                    }),
                }),
            })
            cb_ref = writer._add_object(single_cb)
            annots.append(cb_ref)
            fields_arr.append(cb_ref)

            # 4. ResetForm pushbutton "borrar_cumple"
            reset_btn = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Btn"),
                NameObject("/Ff"): NumberObject(1 << 16),
                NameObject("/T"): TextStringObject("borrar_cumple"),
                NameObject("/Rect"): RectangleObject([150, 200, 200, 220]),
                NameObject("/A"): DictionaryObject({
                    NameObject("/S"): NameObject("/ResetForm"),
                    NameObject("/Fields"): ArrayObject([TextStringObject("cumple")]),
                }),
            })
            reset_ref = writer._add_object(reset_btn)
            annots.append(reset_ref)
            fields_arr.append(reset_ref)

            # 5. Text field "proyecto"
            text_field = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Tx"),
                NameObject("/T"): TextStringObject("proyecto"),
                NameObject("/V"): TextStringObject("Inicial"),
                NameObject("/DA"): TextStringObject("/Helv 10 Tf 0 g"),
                NameObject("/Rect"): RectangleObject([40, 40, 300, 64]),
            })
            tx_ref = writer._add_object(text_field)
            annots.append(tx_ref)
            fields_arr.append(tx_ref)

            page[NameObject("/Annots")] = annots
            writer._root_object[NameObject("/AcroForm")] = DictionaryObject({
                NameObject("/Fields"): fields_arr,
                NameObject("/DA"): TextStringObject("/Helv 10 Tf 0 g"),
            })
            with open(path, "wb") as handle:
                writer.write(handle)

        def box_darkness(pdf_path, box):
            with self.pdf_ops.pdfium_reader(pdf_path) as doc:
                image, coords = self.pdf_ops.render_page(doc, 0, width=400, with_coordinates=True)
            x1, y1 = coords.device(box[0], box[1])
            x2, y2 = coords.device(box[2], box[3])
            crop = image.crop((int(min(x1, x2)) + 3, int(min(y1, y2)) + 3, int(max(x1, x2)) - 3, int(max(y1, y2)) - 3)).convert("L")
            pixels = list(crop.getdata())
            return sum(pixels) / len(pixels)

        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder) / "ficha.pdf"
            out1 = Path(folder) / "ficha_no.pdf"
            out2 = Path(folder) / "ficha_si.pdf"
            out3 = Path(folder) / "ficha_reset.pdf"
            out4 = Path(folder) / "ficha_text.pdf"
            build_form_pdf(src)

            fields = self.pdf_ops.form_fields(PdfReader(str(src)), 0)
            cumple_si = next(f for f in fields if f.name == "cumple" and f.on_state == "/Si")
            cumple_no = next(f for f in fields if f.name == "cumple" and f.on_state == "/No")
            self.assertTrue(cumple_si.checked)
            self.assertFalse(cumple_no.checked)
            self.assertLess(box_darkness(src, cumple_si.box), 50)
            self.assertGreater(box_darkness(src, cumple_no.box), 200)

            # Switch SI -> NO
            self.pdf_ops.fill_form(src, out1, cumple_no, cumple_no.on_state)
            reader1 = PdfReader(str(out1))
            # /V on parent must be a NameObject, never TextStringObject
            self.assertIsInstance(reader1.get_fields()["cumple"]["/V"], NameObject)
            fields1 = self.pdf_ops.form_fields(reader1, 0)
            si1 = next(f for f in fields1 if f.name == "cumple" and f.on_state == "/Si")
            no1 = next(f for f in fields1 if f.name == "cumple" and f.on_state == "/No")
            self.assertFalse(si1.checked)
            self.assertTrue(no1.checked)
            self.assertGreater(box_darkness(out1, si1.box), 200)
            self.assertLess(box_darkness(out1, no1.box), 50)

            # Switch NO -> SI
            self.pdf_ops.fill_form(out1, out2, si1, si1.on_state)
            fields2 = self.pdf_ops.form_fields(PdfReader(str(out2)), 0)
            self.assertTrue(next(f for f in fields2 if f.name == "cumple" and f.on_state == "/Si").checked)
            self.assertFalse(next(f for f in fields2 if f.name == "cumple" and f.on_state == "/No").checked)

            # ResetForm pushbutton clears only "cumple" and keeps "aticos" intact
            reset_btn = next(f for f in fields2 if f.name == "borrar_cumple")
            self.assertEqual(reset_btn.reset_fields, ("cumple",))
            self.pdf_ops.clear_form(out2, out3, field_names=reset_btn.reset_fields, exclude=reset_btn.reset_exclude)
            fields3 = self.pdf_ops.form_fields(PdfReader(str(out3)), 0)
            self.assertFalse(next(f for f in fields3 if f.name == "cumple" and f.on_state == "/Si").checked)
            self.assertFalse(next(f for f in fields3 if f.name == "cumple" and f.on_state == "/No").checked)
            self.assertTrue(next(f for f in fields3 if f.name == "aticos" and f.on_state == "/No").checked)

            # Text field with Spanish characters
            tx = next(f for f in fields3 if f.name == "proyecto")
            self.pdf_ops.fill_form(out3, out4, tx, "Proyecto Básico — Nº 12")
            fields4 = self.pdf_ops.form_fields(PdfReader(str(out4)), 0)
            self.assertEqual(next(f for f in fields4 if f.name == "proyecto").value, "Proyecto Básico — Nº 12")


if __name__ == "__main__":
    unittest.main()

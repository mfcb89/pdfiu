import datetime
import importlib.util
import io
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HAS_SIGN_DEPS = all(
    importlib.util.find_spec(m) is not None
    for m in ("pyhanko", "cryptography", "pypdf", "reportlab")
)


def _create_test_pfx(destination, password, *, key_type="rsa"):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, pkcs12
    from cryptography.x509.oid import NameOID

    if key_type == "ecdsa":
        key = ec.generate_private_key(ec.SECP256R1())
    else:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    now = datetime.datetime.now(datetime.timezone.utc)
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, f"Prueba {key_type.upper()}"),
            x509.NameAttribute(NameOID.SERIAL_NUMBER, "IDCES-12345678Z"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "PDFiu Tests"),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=True,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )
    data = pkcs12.serialize_key_and_certificates(
        b"test", key, cert, None, BestAvailableEncryption(password.encode("utf-8"))
    )
    Path(destination).write_bytes(data)


def _create_hybrid_xref_pdf(destination, pages=2):
    from pyhanko.pdf_utils.reader import PdfFileReader
    from reportlab.pdfgen.canvas import Canvas

    buf = io.BytesIO()
    canvas = Canvas(buf, pagesize=(595, 842))
    for index in range(pages):
        canvas.drawString(72, 750, f"Declaracion LCSP - Pagina {index + 1}")
        canvas.showPage()
    canvas.save()
    base = buf.getvalue()

    reader = PdfFileReader(io.BytesIO(base))
    size = int(reader.trailer["/Size"])
    root_ref = reader.trailer.raw_get("/Root")
    prev_startxref = reader.last_startxref

    out = bytearray(base)
    if not out.endswith(b"\n"):
        out += b"\n"

    comp_id = size
    objstm_id = size + 1
    xrefstm_id = size + 2

    header = f"{comp_id} 0 ".encode("ascii")
    objstm_data = zlib.compress(header + b"<< /PDFiuTest (hybrid) >>")
    objstm_pos = len(out)
    out += (
        f"{objstm_id} 0 obj\n"
        f"<< /Type /ObjStm /N 1 /First {len(header)} /Filter /FlateDecode /Length {len(objstm_data)} >>\n"
        f"stream\n"
    ).encode("ascii") + objstm_data + b"\nendstream\nendobj\n"

    xrefstm_pos = len(out)
    entries = (
        bytes([2]) + objstm_id.to_bytes(4, "big") + bytes([0])
        + bytes([1]) + objstm_pos.to_bytes(4, "big") + bytes([0])
        + bytes([1]) + xrefstm_pos.to_bytes(4, "big") + bytes([0])
    )
    out += (
        f"{xrefstm_id} 0 obj\n"
        f"<< /Type /XRef /Size {xrefstm_id + 1} /Index [{comp_id} 3] /W [1 4 1] /Length {len(entries)} >>\n"
        f"stream\n"
    ).encode("ascii") + entries + b"\nendstream\nendobj\n"

    xref_pos = len(out)
    out += (
        f"xref\n"
        f"0 1\n"
        f"0000000000 65535 f \n"
        f"{comp_id} 3\n"
        f"0000000000 65535 f \n"
        f"0000000000 65535 f \n"
        f"0000000000 65535 f \n"
        f"trailer\n"
        f"<< /Size {xrefstm_id + 1} /Root {root_ref.idnum} {root_ref.generation} R "
        f"/Prev {prev_startxref} /XRefStm {xrefstm_pos} >>\n"
        f"startxref\n"
        f"{xref_pos}\n"
        f"%%EOF\n"
    ).encode("ascii")
    Path(destination).write_bytes(bytes(out))


def _create_free_gen0_xref_pdf(source, destination):
    from pyhanko.pdf_utils.reader import PdfFileReader

    base = Path(source).read_bytes()
    reader = PdfFileReader(io.BytesIO(base), strict=False)
    size = int(reader.trailer["/Size"])
    root_ref = reader.trailer.raw_get("/Root")
    prev_startxref = reader.last_startxref

    out = bytearray(base)
    if not out.endswith(b"\n"):
        out += b"\n"
    xref_pos = len(out)
    out += (
        f"xref\n"
        f"{size} 1\n"
        f"0000000000 00000 f \n"
        f"trailer\n"
        f"<< /Size {size + 1} /Root {root_ref.idnum} {root_ref.generation} R /Prev {prev_startxref} >>\n"
        f"startxref\n"
        f"{xref_pos}\n"
        f"%%EOF\n"
    ).encode("ascii")
    Path(destination).write_bytes(bytes(out))


def _create_orphaned_generation_xref_pdf(destination, pages=2):
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pypdf import PdfWriter

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(595, 842)
    buf = io.BytesIO()
    writer.write(buf)
    base = buf.getvalue()

    reader = PdfFileReader(io.BytesIO(base))
    size = int(reader.trailer["/Size"])
    root_ref = reader.trailer.raw_get("/Root")
    prev_startxref = reader.last_startxref

    out = bytearray(base)
    if not out.endswith(b"\n"):
        out += b"\n"
    obj_pos = len(out)
    out += f"{size} 1 obj\n<< /OrphanTest true >>\nendobj\n".encode("ascii")
    xref_pos = len(out)
    out += (
        f"xref\n"
        f"{size} 1\n"
        f"{obj_pos:010d} 00001 n \n"
        f"trailer\n"
        f"<< /Size {size + 1} /Root {root_ref.idnum} {root_ref.generation} R /Prev {prev_startxref} >>\n"
        f"startxref\n"
        f"{xref_pos}\n"
        f"%%EOF\n"
    ).encode("ascii")
    Path(destination).write_bytes(bytes(out))


@unittest.skipUnless(HAS_SIGN_DEPS, "Signing dependencies not installed in this environment")
class PdfSignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._patch = patch.dict(sys.modules, {"translations": type("M", (), {"tr": staticmethod(lambda s: s)})()})
        cls._patch.start()
        import pdf_ops
        import pdf_sign

        cls.pdf_ops = pdf_ops
        cls.pdf_sign = pdf_sign

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()

    def _assert_sign_and_inspect(self, key_type):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "doc.pdf"
            self.pdf_ops.blank_pdf(src, 595, 842)
            pfx = root / f"cert_{key_type}.pfx"
            _create_test_pfx(pfx, "clave-prueba", key_type=key_type)

            signer = self.pdf_sign.load_signer(pfx=str(pfx), password="clave-prueba")
            signed = root / f"signed_{key_type}.pdf"
            self.pdf_sign.sign_with(src, signed, 0, (60, 60, 260, 140), signer)

            signatures = self.pdf_sign.inspect_pdf_signatures(signed)
            self.assertEqual(len(signatures), 1)
            sig = signatures[0]
            self.assertTrue(sig["integrity"])
            self.assertEqual(sig["coverage_name"], "ENTIRE_FILE")
            self.assertEqual(sig["identifier"], "12345678Z")

    def test_sign_and_verify_rsa_pfx(self):
        self._assert_sign_and_inspect("rsa")

    def test_sign_and_verify_ecdsa_pfx(self):
        self._assert_sign_and_inspect("ecdsa")

    def _assert_strict_signatures(self, path, expected_coverages):
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import validate_pdf_signature
        from pyhanko_certvalidator import ValidationContext

        with open(path, "rb") as stream:
            reader = PdfFileReader(stream, strict=True)
            self.assertFalse(reader.xrefs.hybrid_xrefs_present)
            embedded = reader.embedded_signatures
            self.assertEqual(len(embedded), len(expected_coverages))
            context = ValidationContext(allow_fetching=False)
            for signature, expected_coverage in zip(embedded, expected_coverages):
                status = validate_pdf_signature(signature, signer_validation_context=context)
                self.assertTrue(status.intact)
                self.assertTrue(status.valid)
                self.assertTrue(status.docmdp_ok)
                self.assertEqual(status.coverage, expected_coverage)

    def test_sign_single_page_hybrid_xref_pdf(self):
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import SignatureCoverageLevel
        from pypdf import PdfReader

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "hybrid_2p.pdf"
            _create_hybrid_xref_pdf(src, pages=2)
            with open(src, "rb") as stream:
                self.assertTrue(PdfFileReader(stream, strict=True).xrefs.hybrid_xrefs_present)

            pfx = root / "cert.pfx"
            _create_test_pfx(pfx, "clave-prueba")
            signer = self.pdf_sign.load_signer(pfx=str(pfx), password="clave-prueba")

            signed_with = root / "signed_with.pdf"
            self.pdf_sign.sign_with(src, signed_with, 0, (60, 60, 260, 140), signer)
            self._assert_strict_signatures(signed_with, (SignatureCoverageLevel.ENTIRE_FILE,))

            signed_pages = root / "signed_pages_1p.pdf"
            self.pdf_sign.sign_pages(src, signed_pages, {0: (60, 60, 260, 140)}, signer, lambda *_: None)
            self._assert_strict_signatures(signed_pages, (SignatureCoverageLevel.ENTIRE_FILE,))

            signatures = self.pdf_sign.inspect_pdf_signatures(signed_with)
            self.assertEqual(len(signatures), 1)
            self.assertTrue(signatures[0]["integrity"])

            pypdf_reader = PdfReader(str(signed_with))
            self.assertEqual(len(pypdf_reader.pages), 2)
            self.assertIn("Declaracion LCSP - Pagina 1", pypdf_reader.pages[0].extract_text())
            self.assertIn("Declaracion LCSP - Pagina 2", pypdf_reader.pages[1].extract_text())

    def test_sign_multiple_pages_hybrid_xref_pdf(self):
        from pyhanko.sign.validation import SignatureCoverageLevel

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "hybrid_3p.pdf"
            _create_hybrid_xref_pdf(src, pages=3)

            pfx = root / "cert.pfx"
            _create_test_pfx(pfx, "clave-prueba")
            signer = self.pdf_sign.load_signer(pfx=str(pfx), password="clave-prueba")

            signed = root / "signed_3p.pdf"
            positions = {page: (60, 60, 260, 140) for page in range(3)}
            self.pdf_sign.sign_pages(src, signed, positions, signer, lambda *_: None)

            self._assert_strict_signatures(
                signed,
                (
                    SignatureCoverageLevel.ENTIRE_REVISION,
                    SignatureCoverageLevel.ENTIRE_REVISION,
                    SignatureCoverageLevel.ENTIRE_FILE,
                ),
            )
            signatures = self.pdf_sign.inspect_pdf_signatures(signed)
            self.assertEqual([sig["integrity"] for sig in signatures], [True, True, True])

    def test_countersign_already_signed_hybrid_xref_pdf(self):
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
        from pyhanko.sign import fields, signers

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "hybrid_3p.pdf"
            _create_hybrid_xref_pdf(base, pages=3)

            pfx = root / "cert.pfx"
            _create_test_pfx(pfx, "clave-prueba")
            signer = self.pdf_sign.load_signer(pfx=str(pfx), password="clave-prueba")

            presigned = root / "presigned_hybrid.pdf"
            with open(base, "rb") as src, open(presigned, "wb") as output:
                writer = IncrementalPdfFileWriter(src, strict=False)
                spec = fields.SigFieldSpec(sig_field_name="ExistingSig", on_page=0, box=(60, 200, 260, 280))
                meta = signers.PdfSignatureMetadata(
                    field_name="ExistingSig", md_algorithm="sha256", subfilter=fields.SigSeedSubFilter.PADES
                )
                signers.PdfSigner(meta, signer, new_field_spec=spec).sign_pdf(writer, output=output)

            countersigned = root / "countersigned_hybrid.pdf"
            self.pdf_sign.sign_pages(
                presigned,
                countersigned,
                {1: (60, 60, 260, 140), 2: (60, 60, 260, 140)},
                signer,
                lambda *_: None,
            )

            signatures = self.pdf_sign.inspect_pdf_signatures(countersigned)
            self.assertEqual(len(signatures), 3)
            self.assertEqual([sig["integrity"] for sig in signatures], [True, True, True])
            self.assertEqual(
                [sig["coverage_name"] for sig in signatures],
                ["ENTIRE_REVISION", "ENTIRE_REVISION", "ENTIRE_FILE"],
            )

    def test_sign_unsigned_and_signed_free_gen0_xref_pdf(self):
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
        from pyhanko.pdf_utils.misc import PdfStrictReadError
        from pyhanko.sign.validation import SignatureCoverageLevel

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blank = root / "blank.pdf"
            self.pdf_ops.blank_pdf(blank, 595, 842)
            unsigned_bad = root / "unsigned_gen0.pdf"
            _create_free_gen0_xref_pdf(blank, unsigned_bad)

            with open(unsigned_bad, "rb") as stream:
                with self.assertRaises(PdfStrictReadError):
                    IncrementalPdfFileWriter(stream)

            pfx = root / "cert.pfx"
            _create_test_pfx(pfx, "clave-prueba")
            signer = self.pdf_sign.load_signer(pfx=str(pfx), password="clave-prueba")

            signed_repaired = root / "signed_repaired.pdf"
            self.pdf_sign.sign_with(unsigned_bad, signed_repaired, 0, (60, 60, 260, 140), signer)
            self._assert_strict_signatures(signed_repaired, (SignatureCoverageLevel.ENTIRE_FILE,))

            signed_bad = root / "signed_gen0.pdf"
            _create_free_gen0_xref_pdf(signed_repaired, signed_bad)
            with self.assertRaises(ValueError) as ctx:
                self.pdf_sign.sign_with(signed_bad, root / "should_fail.pdf", 0, (60, 200, 260, 280), signer)
            self.assertIn("tabla de referencias", str(ctx.exception))

    def test_sign_orphaned_generation_xref_pdf(self):
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
        from pyhanko.pdf_utils.misc import PdfStrictReadError
        from pyhanko.sign.validation import SignatureCoverageLevel

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "orphaned_gen.pdf"
            _create_orphaned_generation_xref_pdf(src, pages=2)

            with open(src, "rb") as stream:
                with self.assertRaises(PdfStrictReadError) as ctx:
                    IncrementalPdfFileWriter(stream)
            self.assertIn("orphaned generation", str(ctx.exception))

            pfx = root / "cert.pfx"
            _create_test_pfx(pfx, "clave-prueba")
            signer = self.pdf_sign.load_signer(pfx=str(pfx), password="clave-prueba")

            signed = root / "signed_orphaned_gen.pdf"
            self.pdf_sign.sign_pages(src, signed, {0: (60, 60, 260, 140), 1: (60, 60, 260, 140)}, signer, lambda *_: None)
            self._assert_strict_signatures(
                signed,
                (SignatureCoverageLevel.ENTIRE_REVISION, SignatureCoverageLevel.ENTIRE_FILE),
            )


if __name__ == "__main__":
    unittest.main()

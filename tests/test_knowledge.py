import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from docx import Document

from core import knowledge


def _pdf_with_text(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, item in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii"))
        output.extend(item + b"\nendobj\n")

    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(output)


class KnowledgeTests(unittest.TestCase):
    def test_extracts_utf8_text_with_source_metadata(self):
        result = knowledge.extract_document("policy.txt", b"Keep records for seven years.")

        self.assertEqual(
            result,
            [
                {
                    "text": "Keep records for seven years.",
                    "source": "policy.txt",
                    "page": 1,
                }
            ],
        )

    def test_rejects_unsupported_and_empty_documents(self):
        with self.assertRaisesRegex(ValueError, "Unsupported document type"):
            knowledge.extract_document("data.csv", b"a,b")
        with self.assertRaisesRegex(ValueError, "is empty"):
            knowledge.extract_document("policy.md", b"")
        with self.assertLogs("pypdf", level="WARNING"):
            with self.assertRaisesRegex(ValueError, "not a readable PDF"):
                knowledge.extract_document("broken.pdf", b"not a PDF")
        with self.assertRaisesRegex(ValueError, "not a readable Word document"):
            knowledge.extract_document("broken.docx", b"not a DOCX")

    def test_extracts_docx_text_and_table_content(self):
        docx = Document()
        docx.add_paragraph("Supplier review schedule.")
        table = docx.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Review"
        table.cell(0, 1).text = "Quarterly"
        docx_buffer = BytesIO()
        docx.save(docx_buffer)

        docx_pages = knowledge.extract_document("supplier.docx", docx_buffer.getvalue())

        self.assertIn("Supplier review schedule.", docx_pages[0]["text"])
        self.assertIn("Review | Quarterly", docx_pages[0]["text"])

    def test_extracts_pdf_text_with_page_number(self):
        pages = knowledge.extract_document(
            "report.pdf",
            _pdf_with_text("Annual revenue increased."),
        )

        self.assertEqual(pages[0]["page"], 1)
        self.assertIn("Annual revenue increased.", pages[0]["text"])

    def test_chunks_long_text_with_overlap_without_losing_content(self):
        text = "alpha beta gamma delta epsilon zeta eta theta"

        chunks = knowledge.chunk_text(text, size=20, overlap=5)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk in text for chunk in chunks))
        self.assertTrue(
            all(
                chunks[index][-5:] in chunks[index + 1]
                for index in range(len(chunks) - 1)
            )
        )

    def test_rejects_invalid_chunk_configuration(self):
        with self.assertRaisesRegex(ValueError, "Chunk size"):
            knowledge.chunk_text("text", size=5, overlap=5)

    def test_indexes_retrieves_and_replaces_a_document(self):
        with TemporaryDirectory() as temp_dir:
            with patch.object(knowledge, "STORE_DIR", Path(temp_dir)):
                indexed = knowledge.index_documents(
                    [
                        ("policy.txt", b"Retention period is seven years."),
                        ("welcome.txt", b"Welcome to the annual company picnic."),
                    ]
                )
                matches = knowledge.retrieve_documents(
                    "What is the retention period?", top_k=1
                )

                self.assertEqual(
                    indexed,
                    {"policy.txt": 1, "welcome.txt": 1},
                )
                self.assertEqual(matches[0]["source"], "policy.txt")
                self.assertEqual(matches[0]["page"], 1)
                self.assertEqual(
                    knowledge.retrieve_documents("budget allocation"),
                    [],
                )

                knowledge.index_documents(
                    [("policy.txt", b"Retention period is ten years.")]
                )
                self.assertEqual(
                    knowledge.list_indexed_documents(),
                    ["policy.txt", "welcome.txt"],
                )
                self.assertEqual(
                    len(knowledge.retrieve_documents("retention", top_k=10)),
                    1,
                )


if __name__ == "__main__":
    unittest.main()

from io import BytesIO
import unittest

from core.loader import load_file


class UploadedFile(BytesIO):
    def __init__(self, name: str, content: bytes):
        super().__init__(content)
        self.name = name


class LoadFileTests(unittest.TestCase):
    def test_loads_csv(self):
        uploaded = UploadedFile("sample.csv", b"name,value\nAda,3\n")

        result = load_file(uploaded)

        self.assertEqual(result.to_dict(orient="records"), [{"name": "Ada", "value": 3}])

    def test_rejects_empty_csv(self):
        with self.assertRaisesRegex(ValueError, "no readable data"):
            load_file(UploadedFile("empty.csv", b""))

    def test_rejects_csv_without_data_rows(self):
        with self.assertRaisesRegex(ValueError, "no data rows"):
            load_file(UploadedFile("headers.csv", b"name,value\n"))

    def test_rejects_unsupported_file(self):
        with self.assertRaisesRegex(ValueError, "Unsupported file type"):
            load_file(UploadedFile("sample.txt", b"content"))


if __name__ == "__main__":
    unittest.main()

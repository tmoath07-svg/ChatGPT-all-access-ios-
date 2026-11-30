import importlib.util
import tempfile
import unittest
from pathlib import Path

ENGINE_PATH = Path(__file__).resolve().parents[1] / "NOTHINGconverter" / "nothingconverter.py"
spec = importlib.util.spec_from_file_location("nothingconverter", ENGINE_PATH)
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


class NothingEngineSmokeTests(unittest.TestCase):
    def test_engine_imports(self):
        self.assertTrue(callable(engine.process_file))
        self.assertTrue(callable(engine.decompress_rsc7))
        self.assertTrue(callable(engine.recompress_rsc7))

    def test_expected_format_pairs_exist(self):
        expected = {
            ".yft": ".oft",
            ".ydr": ".odr",
            ".ydd": ".odd",
            ".ytd": ".dds",
            ".dds": ".otd",
        }
        for source, output in expected.items():
            with self.subTest(source=source):
                self.assertIn(source, engine.FILE_TYPES)
                self.assertEqual(engine.FILE_TYPES[source]["out"], output)

    def test_rsc7_compression_round_trip(self):
        header = b"RSC7" + bytes(range(12))
        payload = b"NOTHING_ENGINE_TEST_PAYLOAD" * 20
        encoded = engine.recompress_rsc7(header, payload)
        self.assertEqual(encoded[:4], engine.RSC7_MAGIC)
        decoded_header, decoded_payload = engine.decompress_rsc7(encoded)
        self.assertEqual(decoded_header, header)
        self.assertEqual(decoded_payload, payload)

    def test_atomic_write_creates_exact_output(self):
        payload = b"INRPF-NOTHING-TEST"
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "result.bin"
            self.assertTrue(engine.atomic_write(target, payload))
            self.assertEqual(target.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)

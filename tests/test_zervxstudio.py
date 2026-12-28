import unittest
from unittest.mock import patch

from zervxstudio import Studio, calculate, generate_password, scan_local_ports, security_audit, sha256_text, system_info
from local_qwen import MODEL_FILE, MODEL_REPO, model_status


class StudioCoreTests(unittest.TestCase):
    def test_calculator(self):
        self.assertEqual(calculate("2 + 3 * 4"), 14)
        self.assertEqual(calculate("(10 - 2) / 4"), 2)

    def test_calculator_rejects_code(self):
        with self.assertRaises(ValueError):
            calculate("__import__('os').system('echo unsafe')")

    def test_password_length_and_variety(self):
        password = generate_password(24)
        self.assertEqual(len(password), 24)
        self.assertTrue(any(c.islower() for c in password))
        self.assertTrue(any(c.isupper() for c in password))
        self.assertTrue(any(c.isdigit() for c in password))
        self.assertTrue(any(c in "!@#$%^&*()-_=+" for c in password))

    def test_password_bounds(self):
        with self.assertRaises(ValueError):
            generate_password(5)

    def test_system_info(self):
        self.assertIn("Python", system_info())

    def test_sha256(self):
        self.assertEqual(sha256_text("hello"), "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824")

    def test_sha256_rejects_empty(self):
        with self.assertRaises(ValueError):
            sha256_text("")

    def test_offline_assistant(self):
        studio = Studio()
        self.assertIn("no ai api", studio.reply("does it need an API key?").lower())
        self.assertIn("offline", studio.reply("hello").lower())

    def test_model_selection(self):
        self.assertEqual(MODEL_REPO, "mradermacher/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF")
        self.assertTrue(MODEL_FILE.endswith(".IQ3_M.gguf"))

    def test_model_status_shape(self):
        state = model_status()
        self.assertIn("downloaded", state)
        self.assertIn("server_running", state)

    def test_url_audit_blocks_loopback(self):
        with self.assertRaises(ValueError):
            security_audit("http://127.0.0.1")

    def test_port_scan_targets_loopback_only(self):
        class FakeSocket:
            def __init__(self, *_args): pass
            def settimeout(self, _timeout): pass
            def connect_ex(self, target):
                if target[0] != "127.0.0.1":
                    raise AssertionError("scanner attempted a non-loopback target")
                return 1
            def close(self): pass
        with patch("zervxstudio.socket.socket", side_effect=FakeSocket):
            self.assertEqual(scan_local_ports(), [])


if __name__ == "__main__":
    unittest.main()

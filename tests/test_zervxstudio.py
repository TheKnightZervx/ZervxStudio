import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ZervxStudio as app


class StudioCoreTests(unittest.TestCase):
    def test_calculator(self):
        self.assertEqual(app.calculate("2 + 3 * 4"), 14)
        self.assertEqual(app.calculate("(10 - 2) / 4"), 2)

    def test_calculator_rejects_code(self):
        with self.assertRaises(ValueError):
            app.calculate("__import__('os').system('echo unsafe')")

    def test_calculator_limits(self):
        with self.assertRaises(ValueError):
            app.calculate("2 ** 99")

    def test_password_length_variety(self):
        password = app.generate_password(24)
        self.assertEqual(len(password), 24)
        self.assertTrue(any(c.islower() for c in password))
        self.assertTrue(any(c.isupper() for c in password))
        self.assertTrue(any(c.isdigit() for c in password))

    def test_password_bounds(self):
        with self.assertRaises(ValueError):
            app.generate_password(5)

    def test_system_info(self):
        self.assertIn("Python", app.system_info())

    def test_hash_file(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sample.txt"
            file.write_text("abc", encoding="utf-8")
            self.assertEqual(app.sha256_file(str(file)), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_port_check_is_loopback_only(self):
        with patch.object(app.socket, "socket") as factory:
            sock = factory.return_value.__enter__.return_value
            sock.connect_ex.return_value = 0
            result = app.check_local_ports()
            self.assertTrue(all(result.values()))
            self.assertTrue(all(call.args[0] == ("127.0.0.1", port)
                                for call, port in zip(sock.connect_ex.call_args_list, app.LOCAL_PORTS)))

    def test_webcheck_requires_https(self):
        with self.assertRaises(ValueError):
            app.website_security_check("http://example.com")

    def test_commands(self):
        studio = app.Studio()
        self.assertIn("ZervxStudio", studio.command("/help"))
        self.assertIn("Core status: ready", studio.command("/doctor"))
        self.assertEqual(studio.command("/calc 6*7"), "42")
        self.assertEqual(studio.command("/exit"), "__EXIT__")


if __name__ == "__main__":
    unittest.main()

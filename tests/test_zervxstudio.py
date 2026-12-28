import unittest
from unittest.mock import patch\nfrom zervxstudio import MENU_SECTIONS, draw_main_menu, draw_section, Theme
from zervxstudio import (Studio, calculate, generate_password, scan_local_ports,
                         security_audit, sha256_text, system_info, ping_host)

class StudioCoreTests(unittest.TestCase):
    def test_menu_has_six_sections(self):\n        self.assertEqual(len(MENU_SECTIONS), 6)\n        self.assertEqual(MENU_SECTIONS[0][1], "WI-FI TOOLS")\n    def test_menu_draws_without_error(self):\n        draw_main_menu()\n        draw_section(MENU_SECTIONS[0])\n    def test_calculator(self):
        self.assertEqual(calculate("2 + 3 * 4"), 14)
        self.assertEqual(calculate("(10 - 2) / 4"), 2)
    def test_calculator_rejects_code(self):
        with self.assertRaises(ValueError): calculate("__import__('os').system('echo unsafe')")
    def test_password_length_and_variety(self):
        password=generate_password(24)
        self.assertEqual(len(password),24)
        self.assertTrue(any(c.islower() for c in password))
        self.assertTrue(any(c.isupper() for c in password))
        self.assertTrue(any(c.isdigit() for c in password))
        self.assertTrue(any(c in "!@#$%^&*()-_=+" for c in password))
    def test_password_bounds(self):
        with self.assertRaises(ValueError): generate_password(5)
    def test_system_info(self): self.assertIn("Python",system_info())
    def test_sha256(self):
        self.assertEqual(sha256_text("hello"),"2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824")
    def test_sha256_rejects_empty(self):
        with self.assertRaises(ValueError): sha256_text("")
    def test_direct_commands_not_chat(self):
        self.assertIn("Wi-Fi",Studio().command("/help"))
        self.assertIn("Unknown command",Studio().command("please do something"))
    def test_ping_rejects_injection(self):
        with self.assertRaises(ValueError): ping_host("example.com & whoami")
    def test_url_audit_blocks_loopback(self):
        with self.assertRaises(ValueError): security_audit("http://127.0.0.1")
    def test_port_scan_targets_loopback_only(self):
        class FakeSocket:
            def __init__(self,*_args): pass
            def settimeout(self,_timeout): pass
            def connect_ex(self,target):
                if target[0]!="127.0.0.1": raise AssertionError("scanner attempted non-loopback target")
                return 1
            def close(self): pass
        with patch("zervxstudio.socket.socket",side_effect=FakeSocket):
            self.assertEqual(scan_local_ports(),[])
if __name__=="__main__": unittest.main()

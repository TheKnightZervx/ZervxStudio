import unittest

from zervxstudio import calculate, generate_password, system_info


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

    def test_password_bounds(self):
        with self.assertRaises(ValueError):
            generate_password(5)

    def test_system_info(self):
        self.assertIn("Python", system_info())


if __name__ == "__main__":
    unittest.main()

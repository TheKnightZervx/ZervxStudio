import tempfile
import unittest
from pathlib import Path

from toolkit import ToolKit


class ToolKitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "hello.txt").write_text("hello", encoding="utf-8")
        self.tools = ToolKit(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_calculator(self):
        self.assertEqual(self.tools.execute("calculate", {"expression": "(2 + 3) * 4"})["result"], 20)

    def test_calculator_rejects_python(self):
        result = self.tools.execute("calculate", {"expression": "__import__('os').getcwd()"})
        self.assertIn("error", result)

    def test_read_file(self):
        result = self.tools.execute("read_text_file", {"path": "hello.txt"})
        self.assertEqual(result["content"], "hello")

    def test_blocks_path_traversal(self):
        result = self.tools.execute("read_text_file", {"path": "../outside.txt"})
        self.assertIn("error", result)

    def test_directory_listing(self):
        result = self.tools.execute("list_directory", {"path": "."})
        self.assertEqual(result["entries"][0]["name"], "hello.txt")

    def test_unknown_tool(self):
        self.assertIn("error", self.tools.execute("run_shell", {"command": "whoami"}))


if __name__ == "__main__":
    unittest.main()

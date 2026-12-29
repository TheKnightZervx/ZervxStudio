import datetime
import io
import json
import unittest

from zervx_ai_editor.content_assistant.assistant import (generate, generate_with_ollama,
                                                         schedule)
from zervx_ai_editor.core.errors import ZervxError


class ContentTests(unittest.TestCase):
    def test_english(self):
        content = generate("the castle castle boss fight boss castle")
        self.assertEqual(content.keywords[0], "castle")
        self.assertIn("#castle", content.hashtags)
        self.assertLessEqual(sum(len(t) + 3 for t in content.tags), 450)

    def test_arabic(self):
        content = generate("القلعة القلعة الزعيم في المعركة")
        self.assertEqual(content.language, "ar")
        self.assertNotIn("في", content.keywords)

    def test_nothing_to_write_about(self):
        with self.assertRaises(ZervxError):
            generate("")

    def test_ollama_reply_and_fallback(self):
        reply = json.dumps({"response": json.dumps({"titles": ["Local title"]})}).encode()
        content = generate_with_ollama("castle fight", opener=lambda r, timeout: io.BytesIO(reply))
        self.assertEqual((content.titles, content.source), (["Local title"], "ollama"))
        self.assertTrue(content.description)
        with self.assertRaises(ZervxError):
            generate_with_ollama("x", url="http://example.com")

    def test_schedule(self):
        slots = schedule(4, datetime.date(2027, 1, 1), per_week=2)
        self.assertEqual([s.day for s in slots], [1, 4, 8, 11])


if __name__ == "__main__":
    unittest.main()

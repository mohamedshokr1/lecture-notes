import unittest

from lecturenotes import notes

GOOD = {
    "title": "الخلية والغشاء البلازمي",
    "summary": ["الغشاء بيفصل جوه الخلية عن بره", "الانتشار مش محتاج طاقة"],
    "key_points": ["الانتشار", "الأسموزية"],
    "questions": [{"question": f"سؤال {i}", "answer": f"إجابة {i}"} for i in range(1, 21)],
}


class TestCheck(unittest.TestCase):
    def test_valid_answer_passes(self):
        data = notes.check(dict(GOOD), 20)
        self.assertEqual(len(data["questions"]), 20)

    def test_too_few_questions(self):
        short = dict(GOOD, questions=GOOD["questions"][:17])
        with self.assertRaises(notes.NotesError):
            notes.check(short, 20)

    def test_extra_questions_are_cut(self):
        more = dict(GOOD, questions=GOOD["questions"] + [{"question": "زيادة", "answer": "لا"}])
        data = notes.check(more, 20)
        self.assertEqual(len(data["questions"]), 20)

    def test_missing_key(self):
        broken = dict(GOOD)
        broken.pop("summary")
        with self.assertRaises(notes.NotesError):
            notes.check(broken, 20)

    def test_empty_questions_are_dropped(self):
        data = dict(GOOD)
        data["questions"] = GOOD["questions"] + [{"question": "  ", "answer": "x"}]
        self.assertEqual(len(notes.check(data, 20)["questions"]), 20)


class TestMarkdown(unittest.TestCase):
    def test_sections_and_numbering(self):
        data = notes.check(dict(GOOD), 20)
        text = notes.build_markdown(
            data, {"source": "lec.mp3", "duration": "42:10", "date": "2026-12-08"}, 20
        )
        self.assertTrue(text.startswith("# الخلية والغشاء البلازمي"))
        self.assertIn("## ملخص", text)
        self.assertIn("## أسئلة المراجعة (20)", text)
        self.assertIn("1. سؤال 1", text)
        self.assertIn("20. إجابة 20", text)

    def test_duration_format(self):
        self.assertEqual(notes.format_duration(75), "1:15")
        self.assertEqual(notes.format_duration(3675), "1:01:15")


class TestSplit(unittest.TestCase):
    def test_short_text_stays_one_part(self):
        self.assertEqual(len(notes.split_text("كلام قصير", 100)), 1)

    def test_long_text_splits_on_paragraphs(self):
        text = "\n\n".join(["فقرة " * 40] * 10)
        parts = notes.split_text(text, 400)
        self.assertGreater(len(parts), 2)
        self.assertTrue(all(len(part) <= 500 for part in parts))


if __name__ == "__main__":
    unittest.main()

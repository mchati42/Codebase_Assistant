import unittest

from langchain_text_splitters import Language, RecursiveCharacterTextSplitter

from app.rag.chunker import (
    EXTENSION_TO_LANGUAGE,
    _make_splitter,
    chunk_code,
)


class SplitterSelectionTest(unittest.TestCase):
    def assert_language_splitter(self, extension: str, language: Language) -> None:
        splitter = _make_splitter(extension, chunk_size=200, chunk_overlap=0)

        self.assertIsInstance(splitter, RecursiveCharacterTextSplitter)
        self.assertEqual(
            splitter._separators,
            RecursiveCharacterTextSplitter.get_separators_for_language(language),
        )
        self.assertTrue(splitter._is_separator_regex)
        self.assertFalse(splitter._strip_whitespace)
        self.assertEqual(splitter._chunk_overlap, 0)

    def test_python_uses_python_splitter(self) -> None:
        self.assert_language_splitter(".py", Language.PYTHON)

    def test_typescript_uses_typescript_splitter(self) -> None:
        self.assert_language_splitter(".ts", Language.TS)

    def test_go_uses_go_splitter(self) -> None:
        self.assert_language_splitter(".go", Language.GO)

    def test_markdown_uses_markdown_splitter(self) -> None:
        self.assert_language_splitter(".md", Language.MARKDOWN)

    def test_unknown_extension_uses_generic_splitter(self) -> None:
        splitter = _make_splitter(".txt", chunk_size=200, chunk_overlap=0)

        self.assertIsInstance(splitter, RecursiveCharacterTextSplitter)
        self.assertEqual(splitter._separators, ["\n\n", "\n", " ", ""])
        self.assertFalse(splitter._is_separator_regex)
        self.assertFalse(splitter._strip_whitespace)

    def test_extension_map_covers_every_language(self) -> None:
        self.assertEqual(set(EXTENSION_TO_LANGUAGE.values()), set(Language))

    def test_line_numbers_are_unchanged(self) -> None:
        text = "def a():\n    return 1\n\ndef b():\n    return 2\n"
        chunks = chunk_code(text, "x.py", Language.PYTHON, chunk_size=20)

        self.assertEqual(
            [(c.start_line, c.end_line) for c in chunks],
            [(1, 1), (2, 2), (4, 4), (5, 5)],
        )


if __name__ == "__main__":
    unittest.main()

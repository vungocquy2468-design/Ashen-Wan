"""Offline regression cases for the repository documentation checker."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from check_docs import check


class DocsCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "docs").mkdir()
        (self.root / "docs/page.md").write_text(
            "# Cài đặt\n## Cài đặt\n<a id=\"setup\"></a>\n", encoding="utf-8"
        )
        (self.root / ".gitignore").write_text(".env\n/data/\n*.zip\n")
        (self.root / "Makefile").write_text(
            "dev: up\n\t@echo unexpected > executed\nup:\ncheck-a check-b:\n"
        )
        self.readme = self.root / "README.md"
        self.readme.touch()
        subprocess.run(["git", "add", "README.md", "Makefile", "docs/page.md", ".gitignore"],
                       cwd=self.root, check=True)

    def run_check(self, text: str) -> list[str]:
        self.readme.write_text(text, encoding="utf-8")
        return check(self.root)

    def test_anchors_and_commands_without_execution(self) -> None:
        errors = self.run_check(
            "[one](docs/page.md#cài-đặt) [two](docs/page.md#c%C3%A0i-%C4%91%E1%BA%B7t-1)\n"
            "[alias](docs/page.md#setup) [directory](docs/) [web](https://example.org/)\n"
            "`make check-a`\n```sh\nmake dev && make check-b LIMIT=2\n```\n"
            "`[sample](absent.md)`\n~~~md\n[example](other.md)\n~~~\n"
        )
        self.assertEqual(errors, [])
        self.assertFalse((self.root / "executed").exists())

    def test_missing_and_untracked_destinations(self) -> None:
        (self.root / "extra.md").touch()
        errors = self.run_check(
            "[bad](docs/page.md#typo)\n[local](extra.md)\n![image](missing.png)\n"
            "[ref]: docs/no.md\n<a href='../outside'>link</a>\n"
        )
        self.assertEqual(len(errors), 5)
        for number, error in enumerate(errors, 1):
            self.assertIn(f"README.md:{number}:", error)

    def test_private_links_even_if_present(self) -> None:
        (self.root / ".env").touch()
        errors = self.run_check("[env](.env) [data](data/media/file.png) [archive](vectors.zip)")
        self.assertEqual(len(errors), 3)
        self.assertTrue(all("ignored/private" in error for error in errors))

    def test_unknown_make_targets(self) -> None:
        errors = self.run_check("`make typo`\n```sh\nmake up && make -n dev wrong\n```\n")
        self.assertEqual(len(errors), 2)
        self.assertIn("README.md:1:", errors[0])
        self.assertIn("README.md:3:", errors[1])


if __name__ == "__main__":
    unittest.main()

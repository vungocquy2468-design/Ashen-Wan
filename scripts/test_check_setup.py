"""Host-only tests. No Docker, app credentials or dataset required."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from check_setup import check, command, digest


class SetupTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".env").write_text("SECRET=example-private")
        self.data = self.root / "data/categories_vs2"
        self.backup = self.root / "backup"
        self.env = {
            "QDRANT_COLLECTION": "v2", "EMBEDDING_MODEL": "test/model", "EMBEDDING_REVISION": "abc",
            "AGENT_MAX_ROUNDS": "3", "OPENAI_API_KEY": "example-private",
        }
        self.running = ""
        self.docker = "linux"

    def docker_command(self, *args: str) -> str:
        if args[1] == "info":
            return self.docker
        if "ps" in args:
            return self.running
        self.assertIn("config", args)
        return json.dumps({"services": {
            "backend": {"environment": self.env},
            "bot": {"environment": {"DISCORD_TOKEN": "example-private"}},
        }})

    def run_check(self, status: int, restore: bool = False, media: bool = True) -> str:
        output = io.StringIO()
        with patch("check_setup.command", self.docker_command), patch("shutil.which", return_value="ok"), \
                redirect_stdout(output):
            code = check(self.root, self.data, media, self.backup if restore else None)
        self.assertNotIn("example-private", output.getvalue())
        self.assertEqual(status, code, output.getvalue())
        return output.getvalue()

    def csv_files(self) -> None:
        (self.data / "_reports").mkdir(parents=True)
        for name in ("rag_entities", "rag_relations", "rag_chunks", "rings"):
            (self.data / f"{name}.csv").write_bytes(b"id\n1\n")
        checksum = digest(self.data / "rings.csv")
        (self.data / "_reports/source_manifest.csv").write_text(
            f"relative_path,processed_sha256\nrings.csv,{checksum}\n"
        )

    def archive(self) -> None:
        self.backup.mkdir()
        dump = self.backup / "postgres.dump"
        dump.write_bytes(b"PGDMP-test")
        snapshot = self.backup / "qdrant-v2.snapshot"
        snapshot.write_bytes(b"test")
        (self.backup / "SHA256SUMS").write_text(
            "".join(f"{digest(path)} *{path.name}\n" for path in (dump, snapshot))
        )

    def test_csv_without_optional_assets_and_bad_checksum(self) -> None:
        self.csv_files()
        self.assertIn("[WARN]", self.run_check(0))
        (self.data / "rings.csv").write_bytes(b"changed")
        self.assertIn("rings.csv", self.run_check(1))

    def test_missing_env_engine_and_csv(self) -> None:
        (self.root / ".env").unlink()
        self.docker = ""
        report = self.run_check(1)
        for item in (".env", "Docker Engine", "rag_entities.csv"):
            self.assertIn(item, report)

    def test_incomplete_catalog_and_opt_out(self) -> None:
        self.csv_files()
        folder = self.root / "data/media"
        folder.mkdir()
        (folder / "entity_images.csv").write_text("local_path\n../categories_vs2/rings.csv\n")
        self.assertIn("INGEST_MEDIA=0", self.run_check(1))
        self.run_check(0, media=False)

    def test_restore_without_csv_and_corrupt_snapshot(self) -> None:
        self.archive()
        self.run_check(0, restore=True)
        (self.backup / "qdrant-v2.snapshot").write_bytes(b"corrupt")
        self.assertIn("SHA-256", self.run_check(1, restore=True))

    def test_legacy_backup_and_collection_mismatch(self) -> None:
        self.archive()
        (self.backup / "SHA256SUMS").unlink()
        self.assertIn("SHA256SUMS", self.run_check(0, restore=True))
        self.env["QDRANT_COLLECTION"] = "other"
        self.assertIn("QDRANT_COLLECTION", self.run_check(1, restore=True))

    def test_bad_dump_missing_snapshot_and_running_app(self) -> None:
        self.archive()
        self.running = "backend\npostgres"
        self.assertIn("đang chạy", self.run_check(1, restore=True))
        self.running = ""
        (self.backup / "qdrant-v2.snapshot").unlink()
        self.assertIn("snapshot", self.run_check(1, restore=True))
        (self.backup / "postgres.dump").write_bytes(b"invalid")
        self.assertIn("pg_dump", self.run_check(1, restore=True))

    def test_private_compose_error(self) -> None:
        error = subprocess.CalledProcessError(1, "docker", stderr="example-private")
        with patch("subprocess.run", side_effect=error):
            self.assertIsNone(command("docker", "compose", "config"))


if __name__ == "__main__":
    unittest.main()

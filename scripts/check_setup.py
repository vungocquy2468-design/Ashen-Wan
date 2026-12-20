"""Read-only preflight for a CSV install or PostgreSQL + Qdrant restore."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

COMPOSE = ("docker", "compose", "-f", "docker-compose.yml", "--profile", "app", "--profile", "discord")


def command(*args: str) -> str | None:
    # Both output streams can contain interpolated credentials or lines from .env.
    try:
        return subprocess.run(args, capture_output=True, check=True, timeout=20,
                              encoding="utf-8").stdout.strip()
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def present(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0


def check_csv(folder: Path) -> None:
    for filename in ("rag_entities.csv", "rag_relations.csv", "rag_chunks.csv", "_reports/source_manifest.csv"):
        if not present(folder / filename):
            raise ValueError(f"Thiếu hoặc rỗng {filename}. Chép đủ thư mục dataset.")
    with (folder / "_reports/source_manifest.csv").open(encoding="utf-8-sig", newline="") as stream:
        seen = set()
        for row in csv.DictReader(stream):
            name = row.get("relative_path") or ""
            path = (folder / name).resolve()
            if path.parent != folder.resolve() or path.suffix != ".csv" or path in seen:
                raise ValueError("Đường dẫn CSV sai hoặc trùng trong source_manifest.csv.")
            if not present(path) or digest(path) != row.get("processed_sha256"):
                raise ValueError(f"Thiếu hoặc sai SHA-256 của {path.name}.")
            seen.add(path)
    if not seen:
        raise ValueError("source_manifest.csv không có danh mục.")
    print(f"[OK] Có 3 CSV RAG. {len(seen)} CSV danh mục khớp manifest. Chạy make validate-data sau migrate.")


def check_backup(folder: Path, collection: str) -> None:
    dump = folder / "postgres.dump"
    if not present(dump):
        raise ValueError("Thiếu postgres.dump trong thư mục BACKUP.")
    with dump.open("rb") as stream:
        if stream.read(5) != b"PGDMP":
            raise ValueError("postgres.dump không đúng định dạng pg_dump custom.")
    snapshots = sorted(folder.glob("qdrant-*.snapshot"))
    if not snapshots or not all(present(path) for path in snapshots):
        raise ValueError("Thiếu snapshot Qdrant hoặc có snapshot rỗng.")
    if collection and f"qdrant-{collection}.snapshot" not in {p.name for p in snapshots}:
        raise ValueError("Không có snapshot khớp QDRANT_COLLECTION. Kiểm tra phiên bản v1/v2.")
    sums = folder / "SHA256SUMS"
    if sums.exists():
        expected = sums.read_text(encoding="utf-8").splitlines()
        actual = [f"{digest(path)} *{path.name}" for path in [dump, *snapshots]]
        if actual != expected:
            raise ValueError("Danh sách file hoặc SHA-256 khác bản gốc. Hãy chép lại backup.")
        print("[OK] SHA256SUMS khớp toàn bộ dump và snapshot.")
    else:
        print("[WARN] Backup cũ thiếu SHA256SUMS. Đối chiếu file với máy nguồn.")
    print(f"[OK] PostgreSQL custom dump và {len(snapshots)} snapshot. Restore sẽ ghi đè dữ liệu đích.")


def check_media(folder: Path, required: bool) -> None:
    manifest = folder / "entity_images.csv"
    if not manifest.exists():
        print("[WARN] Thiếu data/media/entity_images.csv. Chép data/media/ nếu cần ảnh.")
        return
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        images = csv.DictReader(stream)
        count = 0
        for row in images:
            path = (folder / (row.get("local_path") or "")).resolve()
            if not path.is_relative_to(folder.resolve()) or not present(path):
                break
            count += 1
        else:
            if count:
                print(f"[OK] Tìm thấy file cho {count} dòng trong danh mục ảnh.")
                return
    if required:
        raise ValueError("Danh mục ảnh rỗng hoặc thiếu file. Chép lại data/media/ hoặc dùng INGEST_MEDIA=0.")
    print("[WARN] Kho ảnh chưa đầy đủ. Có thể thiếu ảnh minh họa.")


def check_config(root: Path) -> str:
    try:
        services = json.loads(command(*COMPOSE, "config", "--format", "json"))["services"]
        env = services["backend"]["environment"]
        bot = services["bot"]["environment"]
        collection = env["QDRANT_COLLECTION"]
        model = env["EMBEDDING_MODEL"].replace("/", "--")
        revision = env["EMBEDDING_REVISION"]
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ValueError("Không đọc được cấu hình Compose. Kiểm tra Docker Compose và .env.") from None
    if env.get("AGENT_MAX_ROUNDS") not in ("1", "2", "3"):
        raise ValueError("AGENT_MAX_ROUNDS phải từ 1 đến 3.")
    print("[OK] Đọc được cấu hình Compose local.")
    if not env.get("OPENAI_API_KEY", "").strip():
        print("[WARN] Thiếu OPENAI_API_KEY cho chat. Vẫn có thể tra cứu local.")
    oauth = any(all(env.get(f"{provider}_CLIENT_{key}", "").strip() for key in ("ID", "SECRET"))
                for provider in ("GOOGLE", "DISCORD"))
    if not oauth and env.get("GUEST_CHAT_ENABLED", "").lower() not in {"true", "1", "yes", "on"}:
        print("[WARN] Chat web cần OAuth hoặc GUEST_CHAT_ENABLED=true.")
    if bot.get("DISCORD_TOKEN", "").strip():
        print("[WARN] Đã cấu hình token bot. Không chạy make bot nếu cùng token đang dùng trên máy khác.")
    cache = root / "models/huggingface" / f"models--{model}" / "snapshots" / revision
    if not all(present(cache / file) for file in ("config.json", "model.safetensors", "tokenizer.json")):
        print("[WARN] Chưa thấy đủ cache model. Cần mạng khi chạy make index hoặc make model.")
    else:
        print("[OK] Có file cache model cho revision đã chọn.")
    return collection


def check(root: Path, dataset: Path, media: bool, backup: Path | None) -> int:
    errors = []

    def verify(function, *args) -> str:
        try:
            return function(*args) or ""
        except (OSError, UnicodeError, csv.Error):
            errors.append(f"{function.__name__} không đọc được file. Kiểm tra quyền, định dạng và UTF-8.")
        except ValueError as error:
            errors.append(str(error))
        return ""

    print("Kiểm tra local — " + ("khôi phục backup" if backup else "cài từ CSV"))
    if not present(root / ".env"):
        errors.append("Thiếu .env hoặc file rỗng. Tạo từ .env.example.")
    if command("docker", "info", "--format", "{{.OSType}}") != "linux":
        errors.append("Cần Docker Engine đang chạy Linux containers.")
    collection = verify(check_config, root)
    if backup:
        for tool in ("bash", "curl", "sha256sum", "diff"):
            if not shutil.which(tool):
                errors.append(f"Thiếu {tool} để chạy restore. Trên Windows kiểm tra PATH của Git Bash.")
        verify(check_backup, backup, collection)
        running = command(*COMPOSE, "ps", "--status", "running", "--services")
        if running is None:
            errors.append("Không kiểm tra được dịch vụ đích. Kiểm tra Docker Compose trước khi restore.")
        elif {"backend", "web", "bot"}.intersection(running.splitlines()):
            errors.append("Dự án đích đang chạy ứng dụng. Chỉ restore trên máy đích riêng đã dừng ứng dụng.")
        elif running:
            print("[WARN] Đã có dịch vụ chạy. Xác nhận volume đích không chứa dữ liệu cần giữ.")
    else:
        verify(check_csv, dataset)
    if media or backup:
        verify(check_media, root / "data/media", media and not backup)
    for video in ("login.webm", "login.mp4"):
        if not present(root / "web/public/videos" / video):
            print(f"[WARN] Thiếu video tùy chọn web/public/videos/{video}.")
    for error in errors:
        print(f"[FAIL] {error}")
    print(f"Có {len(errors)} lỗi cần sửa." if errors else "[OK] Đạt kiểm tra sơ bộ. Chưa thay đổi dữ liệu.")
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--dataset", default="categories_vs2")
    parser.add_argument("--media", choices=("0", "1"), default="1")
    parser.add_argument("--backup", default="")
    args = parser.parse_args()
    raise SystemExit(check(Path.cwd(), args.data_dir / args.dataset, args.media == "1",
                           Path(args.backup) if args.backup else None))

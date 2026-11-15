import csv
import hashlib
from collections import Counter
from pathlib import Path

import pandas as pd

csv.field_size_limit(10_000_000)


def read_csv(path, required=()):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        headers = next(reader, [])
        if not headers or len(headers) != len(set(headers)) or not set(required) <= set(headers):
            raise ValueError(f"Invalid CSV headers: {path}")
        # Kiểm tra trước vì Pandas có thể tự bù ô cho hàng thiếu cột.
        expected_rows = 0
        for row in reader:
            if not row:
                continue
            if len(row) != len(headers):
                raise ValueError(f"Invalid CSV columns: {path}:{reader.line_num}")
            expected_rows += 1

        stream.seek(0)
        # Giữ nguyên ID, N/A và ô trống; chỉ giữ một nhóm hàng trong RAM.
        with pd.read_csv(stream, header=0, names=headers, dtype=str, na_filter=False,
                         index_col=False, chunksize=1000) as frames:
            actual_rows = 0
            for frame in frames:
                actual_rows += len(frame)
                yield from frame.to_dict(orient="records")
        if actual_rows != expected_rows:
            raise ValueError(f"CSV row count changed while reading: {path}")


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unique_key(seen, key, source):
    parts = key if isinstance(key, tuple) else (key,)
    if not all(parts) or key in seen:
        raise ValueError(f"Empty or duplicate ID in {source}: {key}")
    seen.add(key)


def validate_dataset(directory):
    directory = Path(directory).resolve()
    hashes = {path: file_hash(path) for path in directory.rglob("*") if path.is_file()}
    category_files = []
    for row in read_csv(directory / "_reports/source_manifest.csv", ("relative_path", "processed_sha256")):
        path = (directory / row["relative_path"]).resolve()
        if path.parent != directory or path.suffix != ".csv" or path in category_files:
            raise ValueError(f"Invalid category path: {row['relative_path']}")
        if file_hash(path) != row["processed_sha256"]:
            raise ValueError(f"Category hash mismatch: {path.name}")
        category_files.append(path)
    if not category_files:
        raise ValueError("No category CSV files found")

    entities, references, expected_chunks = set(), [], {}
    for row in read_csv(directory / "rag_entities.csv", (
        "table_name", "entity_id", "entity_name", "chunk_count", "parent_table",
        "parent_entity_id", "canonical_table", "canonical_entity_id",
    )):
        key = (row["table_name"], row["entity_id"])
        unique_key(entities, key, "rag_entities.csv")
        expected_chunks[key] = int(row["chunk_count"])
        if expected_chunks[key] < 0:
            raise ValueError(f"Negative chunk count: {key}")
        for prefix in ("parent", "canonical"):
            target = (row[f"{prefix}_table"], row[f"{prefix}_entity_id"])
            if any(target):
                if not all(target):
                    raise ValueError(f"Incomplete {prefix} reference: {key}")
                references.append(target)
    if not entities or any(target not in entities for target in references):
        raise ValueError("Missing entities or invalid parent/canonical reference")

    fact_keys, facts_by_table = set(), Counter()
    for path in category_files:
        for row in read_csv(path, ("entity_id",)):
            unique_key(fact_keys, (path.stem, row["entity_id"]), path.name)
            facts_by_table[path.stem] += 1
    if fact_keys != entities:
        raise ValueError("Category IDs do not match entity inventory")

    chunk_ids, chunk_counts = set(), Counter()
    for row in read_csv(directory / "rag_chunks.csv", (
        "chunk_id", "table_name", "entity_id", "section", "context_group_id",
        "text", "source_url", "token_count", "content_hash",
    )):
        unique_key(chunk_ids, row["chunk_id"], "rag_chunks.csv")
        key = (row["table_name"], row["entity_id"])
        if key not in entities or not row["text"].strip() or int(row["token_count"]) <= 0:
            raise ValueError(f"Invalid chunk: {row['chunk_id']}")
        if hashlib.sha256(row["text"].encode()).hexdigest() != row["content_hash"]:
            raise ValueError(f"Chunk content hash mismatch: {row['chunk_id']}")
        chunk_counts[key] += 1
    if any(chunk_counts[key] != count for key, count in expected_chunks.items()):
        raise ValueError("Entity chunk counts do not match chunks")

    relation_ids = set()
    for row in read_csv(directory / "rag_relations.csv", (
        "relation_id", "from_table", "from_entity_id", "relation", "to_table", "to_entity_id", "group_id",
    )):
        unique_key(relation_ids, row["relation_id"], "rag_relations.csv")
        for prefix in ("from", "to"):
            if (row[f"{prefix}_table"], row[f"{prefix}_entity_id"]) not in entities:
                raise ValueError(f"Invalid relation endpoint: {row['relation_id']}")

    return {
        "counts": {"entities": len(entities), "facts": len(fact_keys),
                   "chunks": len(chunk_ids), "relations": len(relation_ids)},
        "category_files": category_files,
        "facts_by_table": facts_by_table,
        "hashes": hashes,
    }

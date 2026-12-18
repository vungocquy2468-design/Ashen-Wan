"""Build the local v2 corpus using the same ds3_rag extractor and chunker as v1."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterator
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.robotparser import RobotFileParser
from zipfile import ZipFile

from bs4 import BeautifulSoup
from ds3_rag import preprocess_csv as prep
from ds3_rag.categories import PROSE, SCHEMAS, build_categories, tab_context, table_data
from ds3_rag.chunk import Chunker
from ds3_rag.common import digest
from ds3_rag.config import BASE, Config
from ds3_rag.extract import extract_document

Row = dict[str, str]
V1_ARCHIVE_SHA256 = "f26f30bafe3b1a27479996ef1c161cdbd0d47638c945cf7ea3eada6e85bfbdb9"
# Slug in the cache, final page after redirects, expected title, destination table.
PAGES = [
    ("evangelist-set", "armorsetgroup:evangelist-set", "Evangelist Set", "armor_sets"),
    ("cathedral-evangelist", "enemygroup:cathedral-evangelist", "Cathedral Evangelist", "enemies"),
    ("smouldering-ballista", "smouldering-ballista", "Smouldering Ballista", "objects"),
    ("key-item_coiled-sword", "key-item:coiled-sword", "Coiled Sword", "items"),
    ("key-item_young-grass-dew", "key-item:young-grass-dew", "Young Grass Dew", "items"),
    ("equipmentgroup_saint-tree-bellvine", "equipmentgroup:saint-tree-bellvine", "Saint-tree Bellvine", "weapons"),
    ("equipmentgroup_witchtree-branch", "equipmentgroup:witchtree-branch", "Witchtree Branch", "weapons"),
    *[(f"evangelist-{part}", f"armor:evangelist-{part}", f"Evangelist {part.title()}", "armor")
      for part in ("hat", "robe", "gloves", "trousers")],
]
# Only the leading physical value is unambiguous AND agrees with the independent
# SoulsPlanner base_stats export. Preserve the malformed original tuple for review.
PHYSICAL = {
    ("Caestus", "Dark", "+10"): "103/0/0/108",
    ("Lothric Knight Sword", "Hollow", "+3"): "127/0/0/0",
    ("Ringed Knight Paired Greatswords", "Unique", "+1"): "206/0/12/0",
}
DAMAGE_FIELDS = ("physical_damage", "magic_damage", "fire_damage", "lightning_damage", "dark_damage")
FRAME_DATA = "ds3-frame-dps-1.35.json"
FRAME_URL = "https://raw.githubusercontent.com/heyobi/ds3-frame-dps/cfd6fc7c878bad86b5d1af40e21d5f6ef1ee693f/docs/data.json"
FRAME_SHA = "510c50cd2b270a0346b4ac151fec807952cf8938b09f0822061c4c438aa743c1"
# Broken Wikidot tuple and the matching SoulsPlanner base_stats export, before scaling.
DAMAGE_CHECKS = {
    ("Brigand Axe", "Lightning", "+9"): ("01060/0/141/0", "148/0/0/148/0"),
    ("Ricard's Rapier", "Deep", "+10"): ("160/0/0/160", "188/0/0/0/188"),
    ("Ricard's Rapier", "Fire", "+10"): ("160/0/160/0", "188/0/188/0/0"),
    ("Scimitar", "Raw", "+10"): ("?/0/0/0/0", "299/0/0/0/0"),
}
ICON = re.compile(r"Icon: [A-Za-z ]+ Icon \|")
REDIRECT = '[[module Redirect destination=" http://darksouls3.wikidot.com/key-item:young-grass-dew "]]'


def read(path: Path) -> Iterator[Row]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream, strict=True)


def inventory(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): prep.file_hash(p) for p in folder.rglob("*") if p.is_file()}


def download_missing(cache: Path) -> None:
    missing = [(cache / f"{slug}.html", f"{BASE}/{page}") for slug, page, _, _ in PAGES
               if not (cache / f"{slug}.html").exists()]
    if not missing:
        return
    cache.mkdir(parents=True, exist_ok=True)
    config = Config()
    robots = RobotFileParser(f"{BASE}/robots.txt")
    robots.read()
    for path, url in missing:
        if not robots.can_fetch(config.user_agent, url):
            raise ValueError(f"Robots rules exclude {url}")
        time.sleep(config.min_interval)
        result = subprocess.run(["curl", "-fsS", "--max-time", "30", "-A", config.user_agent, url],
                                check=True, capture_output=True)
        if b'page-content' not in result.stdout:
            raise ValueError(f"Missing wiki content at {url}")
        with TemporaryDirectory(dir=cache) as tmp:
            temp = Path(tmp) / path.name
            temp.write_bytes(result.stdout)
            temp.replace(path)


def render_fact(table: str, row: Row) -> str:
    # Same selection as the upstream category exporter.
    excluded = set(PROSE) - {"description"} if row.get("description") else {"lore_source_heading"}
    fields = [f"{k}: {row[k]}" for k in SCHEMAS[table]
              if row[k] and k not in excluded and not k.endswith("_status")]
    return row["name"] + ". " + "; ".join(fields)


def enrich(cache: Path, tables: dict[str, dict[str, Row]]) -> None:
    for slug, page, name, family in PAGES:
        path = cache / f"{slug}.html"
        url = f"{BASE}/{page}"
        html = path.read_text(encoding="utf-8")
        stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
        doc = extract_document(html, {"source_url": url, "fetched_at": stamp})
        result, issues = build_categories([(doc, html)], family_hints={url: family})
        if issues or doc["title"] != name or doc["canonical_url"] != url or len(result.get(family, [])) != 1:
            raise ValueError(f"Unexpected source or entity: {page}")
        main = result[family][0]
        if not main["description"] or not main["license_name"] or main["lore"] == REDIRECT:
            raise ValueError(f"Incomplete extraction: {page}")
        if family == "items":
            view = "keys" if name == "Coiled Sword" else "covenant_items"
            main["item_groups"] = view
            result[view] = [dict(main, parent_entity_id=main["entity_id"],
                                 entity_id=digest(f"{view}|{name.casefold()}||||"))]
        # Keep the original entity URL for image ownership and parent/child joins.
        # The detailed canonical destination is recorded in source_page_url.
        previous = tables[family].get(main["entity_id"])
        for table, additions in result.items():
            for row in additions:
                prior = tables[table].get(row["entity_id"])
                if previous:
                    row["source_url"] = previous["source_url"]
                if prior:
                    pages = set(prior["source_pages"].split(" ; ")) | {url}
                    row["source_pages"] = " ; ".join(sorted(pages))
                    if name == "Young Grass Dew":
                        row["usage"] = prior["usage"]
                        row["item_type"] = prior["item_type"]
                row["text"] = render_fact(table, row)
                tables[table][row["entity_id"]] = row


def damage_evidence(cache: Path) -> list[Row]:
    path = cache / FRAME_DATA
    if not path.exists():
        with TemporaryDirectory(dir=cache) as tmp:
            staged = Path(tmp) / FRAME_DATA
            subprocess.run(["curl", "-fsS", "--max-time", "60", "-o", str(staged), FRAME_URL], check=True)
            if prep.file_hash(staged) != FRAME_SHA:
                raise ValueError("Unexpected weapon data download")
            staged.replace(path)
    if prep.file_hash(path) != FRAME_SHA:
        raise ValueError("Weapon data snapshot changed")
    weapons = json.loads(path.read_text(encoding="utf-8"))["weapons"]
    report = []
    for (name, infusion, level), (raw, expected) in DAMAGE_CHECKS.items():
        weapon, = [w for w in weapons if (w["n"], w["i"]) == (name, infusion)]
        base = weapon["lv"][int(level)][:5]
        if "/".join(str(int(n)) for n in base) != expected:
            raise ValueError(f"Damage sources disagree for {name} {infusion} {level}")
        report.append(dict(name=name, infusion=infusion, level=level, wikidot=raw,
                           base="/".join(map(str, base)), soulsplanner=expected, source=FRAME_URL))
    return report


def prepare_categories(source: Path, cache: Path, workspace: Path) -> None:
    tables = {}
    for table in SCHEMAS:
        _, records = prep.read_flat(source / f"{table}.csv", entity_table=True)
        tables[table] = {r["entity_id"]: r for r in records}
    for key, row in list(tables["armor"].items()):
        if row["source_url"] == BASE + "/armor:_template" and row["lore"] == "%%form_data{lore}%%":
            del tables["armor"][key]
    for row in tables["weapons_upgrades"].values():
        key = row["name"], row["infusion"], row["level"]
        if key in PHYSICAL and not row["physical_damage"] and row["raw_damage"] == PHYSICAL[key]:
            row["physical_damage"] = row["raw_damage"].split("/")[0]
            row["text"] = render_fact("weapons_upgrades", row)
        if key in DAMAGE_CHECKS:
            old, damage = DAMAGE_CHECKS[key]
            if row["raw_damage"] != old or row["physical_damage"] not in ("", "?"):
                raise ValueError(f"Changed Wikidot row for {key}")
            row.update(zip(DAMAGE_FIELDS, damage.split("/"), strict=True))
            row["raw_damage"] = damage
            row["source_pages"] += " ; " + FRAME_URL
            row["text"] = render_fact("weapons_upgrades", row)
    enrich(cache, tables)
    for table, records in tables.items():
        prep.write_flat(workspace / f"{table}.csv", records.values(), next(iter(records.values())).keys())


def clean_body(body: str) -> str:
    body = re.sub(r"\[\[\[\]\]\]:\s*", "", body)
    body = re.sub(r"\[\[include move-sets \|[\w-]+= —\]\]\]\s*", "", body)
    body = body.replace("[[[Combat Game Mechanics#toc11|Deflection:", "Deflection:")
    return body.replace("slumber.]]]", "slumber.").strip()


def clean_chunks(folder: Path) -> None:
    chunker = Chunker(Config())
    counts, sections = Counter(), Counter()
    seen = set()
    removed = []

    def filtered() -> Iterator[Row]:
        for row in read(folder / "rag_chunks.csv"):
            owner = row["table_name"], row["entity_id"]
            body = clean_body(row["source_text"])
            # Keep the wiki parent key in the category, cite the damage table in retrieval.
            if owner[0] == "weapons_upgrades" and FRAME_URL in row["source_pages"]:
                row["source_url"] = FRAME_URL
            reason = ""
            if owner[0] == "character_stats" and row["section"] == "description" and ICON.fullmatch(body):
                reason = "icon_only"
            elif body == "*to be added*" and row["section"] == "moveset":
                reason = "empty_moveset"
            elif body != row["source_text"]:
                # Keep source_text verbatim for the audit; only index the readable text.
                if not body or not row["text"].endswith(row["source_text"]):
                    raise ValueError(f"Cannot normalize {row['chunk_id']}")
                row["text"] = row["text"].removesuffix(row["source_text"]) + body
                row["content_hash"] = digest(row["text"])
                row["chunk_id"] = digest("v2|" + row["chunk_id"] + "|" + row["content_hash"])
                row["token_count"] = str(chunker.count(row["text"]))
                row["chunking_version"] = "categories-vs2-1"
            context = (*owner, row["section"], row["step_number"], row["source_url"], row["content_hash"])
            if row["unit_parts"] == "1" and row["section"] != "lore":
                if context in seen and not reason:
                    reason = "duplicate_complete_unit"
                seen.add(context)
            if reason:
                removed.append({"chunk_id": row["chunk_id"], "reason": reason})
                continue
            row["chunk_index"] = str(counts[owner])
            counts[owner] += 1
            sections[owner[0], row["section"]] += 1
            yield row

    total = prep.write_flat(folder / "rag_chunks.csv", filtered(), prep.CHUNK_FIELDS)
    entities = list(read(folder / "rag_entities.csv"))
    for row in entities:
        count = counts[row["table_name"], row["entity_id"]]
        row["chunk_count"] = str(count)
        if not count and row["embedding_status"] == "ready":
            raise ValueError(f"Cleaning removed all content: {row['entity_name']}")
    prep.write_flat(folder / "rag_entities.csv", entities, prep.ENTITY_FIELDS)
    reports = folder / "_reports"
    prep.write_flat(reports / "excluded_chunks.csv", removed, ["chunk_id", "reason"])
    prep.write_flat(reports / "chunk_sections.csv",
                    ({"table_name": t, "section": s, "chunks": n} for (t, s), n in sorted(sections.items())),
                    ["table_name", "section", "chunks"])
    metrics = {r["metric"]: r["value"] for r in read(reports / "preprocessing_report.csv")}
    metrics.update(version="categories-vs2-1", chunks=total, source_directory="../archive/categories_vs1.zip + ../quality_sources")
    prep.write_flat(reports / "preprocessing_report.csv",
                    ({"metric": k, "value": v} for k, v in metrics.items()), ["metric", "value"])


def audit_missing_stats(folder: Path, raw_dir: Path) -> None:
    """Check missing values against the archived NG tables without guessing defaults."""
    pages = {}
    for path in raw_dir.glob("*.json"):
        meta = json.loads(path.read_text(encoding="utf-8"))
        for url in (meta["source_url"], meta["final_url"]):
            pages[url] = raw_dir / Path(meta["raw_path"]).name
    missing = defaultdict(list)
    for name in ("enemies_stats", "npcs_stats"):
        for row in read(folder / f"{name}.csv"):
            for field in ("hp", "poise", "souls"):
                if not row[field]:
                    missing[row["source_url"]].append((row["variant"], row["ng"], field))
    results = Counter()
    for url, keys in missing.items():
        path = pages.get(url)
        if not path or not path.is_file():
            results["unverified_page"] += len(keys)
            continue
        values = {}
        for table in BeautifulSoup(path.read_bytes(), "lxml").select("#page-content table"):
            if table.find("table"):
                continue
            data = table_data(table)
            if data["headers"] != ["NG", "HP", "Poise", "Souls"]:
                continue
            variant = tab_context(table) or "Default"
            for record in data["rows"]:
                for field, value in zip(("hp", "poise", "souls"), record[1:]):
                    values[variant, record[0], field] = value
        for key in keys:
            if key not in values:
                results["unmatched_variant"] += 1
            elif values[key]:
                results["needs_review"] += 1
                print("Source has a value:", url, key)
            else:
                results[f"missing_in_source.{key[2]}"] += 1
    print(f"NG tables ({len(missing)} pages)", dict(results))


def audit(folder: Path) -> Counter:
    stats = Counter()
    seen = set()
    for row in read(folder / "rag_chunks.csv"):
        stats["chunks"] += 1
        stats["icon_only"] += bool(ICON.fullmatch(row["source_text"]))
        stats["template"] += "%%form_data" in row["text"]
        stats["redirect"] += "[[module Redirect" in row["text"]
        stats["empty_link"] += "[[[]]]" in row["text"]
        stats["duplicate_text"] += row["content_hash"] in seen
        seen.add(row["content_hash"])
    for row in read(folder / "rag_entities.csv"):
        stats["entities"] += 1
        stats["fetch_failed"] += row["detail_status"] == "fetch_failed"
        stats["no_content"] += row["embedding_status"] == "no_content"
    for row in read(folder / "weapons_upgrades.csv"):
        stats["physical_unknown"] += row["physical_damage"] in ("", "?")
    for table in ("enemies_stats", "npcs_stats", "bosses_stats"):
        for row in read(folder / f"{table}.csv"):
            for field in ("souls", "hp"):
                stats[f"{table}.{field}_blank"] += not row[field]
    stats["unresolved"] = sum(r["reason"] == "unresolved" for r in read(folder / "_reports/relation_issues.csv"))
    print(folder.name, dict(stats), flush=True)
    return stats


def check_lore(source: Path, output: Path) -> list[Row]:
    report = []
    for table in sorted(SCHEMAS):
        if "lore" not in SCHEMAS[table]:
            continue
        current = {r["entity_id"]: r for r in read(output / f"{table}.csv")}
        for old in read(source / f"{table}.csv"):
            key = old["entity_id"]
            new = current.get(key)
            before = old["lore"]
            after = new["lore"] if new else ""
            status = "unchanged"
            if table == "armor" and old["source_url"] == BASE + "/armor:_template" and before == "%%form_data{lore}%%" and not new:
                status = "template_excluded"
            elif old["name"] == "Young Grass Dew" and before == REDIRECT and after and after != before:
                status = "redirect_resolved"
            elif not new or (before and digest(before) != digest(after)):
                raise ValueError(f"Lost or altered lore: {table}/{old['name']}")
            elif not before and after:
                status = "filled"
            if before or after:
                report.append({"table_name": table, "entity_id": key, "name": old["name"],
                               "before_sha256": digest(before), "after_sha256": digest(after), "status": status})
    print("Lore", dict(Counter(r["status"] for r in report)), flush=True)
    return report


def check_v2_exceptions(folder: Path) -> None:
    verified = set()
    for row in read(folder / "weapons_upgrades.csv"):
        key = row["name"], row["infusion"], row["level"]
        if row["physical_damage"] in ("", "?"):
            raise ValueError(f"Unresolved damage for {key}")
        if key in DAMAGE_CHECKS:
            expected = DAMAGE_CHECKS[key][1]
            if "/".join(row[f] for f in DAMAGE_FIELDS) != expected or row["raw_damage"] != expected:
                raise ValueError(f"Damage mismatch for {key}")
            verified.add(key)
    if verified != DAMAGE_CHECKS.keys():
        raise ValueError("Missing corrected upgrades")

    modifiers = [r for r in read(folder / "stat_modifiers.csv") if r["modifier_source"] == "Two-handing"]
    if len(modifiers) != 1 or modifiers[0]["increase"] != "1.5x" or modifiers[0]["source_url"] != BASE + "/strength":
        raise ValueError("Review Two-handing source or multiplier")
    key = modifiers[0]["entity_id"]
    issues = [(r["table_name"], r["entity_id"], r["relation"], r["source_label"])
              for r in read(folder / "_reports/relation_issues.csv") if r["reason"] == "unresolved"]
    if issues != [("stat_modifiers", key, "modifier_source", "Two-handing")]:
        raise ValueError(f"Review unresolved v2 relations: {issues}")
    strength = [r["entity_id"] for r in read(folder / "character_stats.csv") if r["name"] == "Strength"]
    links = [(r["relation"], r["to_table"], r["to_entity_id"]) for r in read(folder / "rag_relations.csv")
             if r["from_table"] == "stat_modifiers" and r["from_entity_id"] == key]
    if len(strength) != 1 or links != [("modifies_stat", "character_stats", strength[0])]:
        raise ValueError("Expected Two-handing to modify Strength only")


def validate(root: Path, source: Path, output: Path, report: list[Row] | None = None) -> None:
    check_v2_exceptions(output)
    if list(read(output / "_reports/damage_check.csv")) != damage_evidence(root / "quality_sources"):
        raise ValueError("Damage report mismatch")
    if report is None:
        report = check_lore(source, output)
    if report != list(read(output / "_reports/lore_check.csv")):
        raise ValueError("Lore report mismatch")
    stats = audit(output)
    if any(stats[k] for k in ("icon_only", "template", "redirect", "empty_link", "fetch_failed")):
        raise ValueError("Unexpected noise or missing page in output")
    chunker = Chunker(Config())
    owners = {(r["table_name"], r["entity_id"]): r for r in read(output / "rag_entities.csv")}
    for image in read(root / "media/entity_images.csv"):
        if owners[image["table_name"], image["entity_id"]]["source_url"] != image["source_page_url"]:
            raise ValueError(f"Image owner changed: {image['image_id']}")
    parts = defaultdict(list)
    cited_damage = Counter()
    for r in read(output / "rag_chunks.csv"):
        key = r["entity_name"], r["infusion"], r["level"]
        if r["table_name"] == "weapons_upgrades" and key in DAMAGE_CHECKS:
            expected = DAMAGE_CHECKS[key][1].split("/")
            if r["source_url"] != FRAME_URL or not all(
                f"{field}: {value}" in r["source_text"].split(" ; ")
                for field, value in zip(DAMAGE_FIELDS, expected, strict=True)
            ):
                raise ValueError(f"Incorrect damage citation: {key}")
            cited_damage[key] += 1
        if r["section"] == "lore" and not r["text"].endswith(clean_body(r["source_text"])):
            raise ValueError(f"Lore absent from retrieval text: {r['chunk_id']}")
        if digest(r["text"]) != r["content_hash"] or not r["source_url"] or not r["license_name"]:
            raise ValueError(f"Invalid text or attribution: {r['chunk_id']}")
        if chunker.count(r["text"]) != int(r["token_count"]) or int(r["token_count"]) > chunker.config.hard_limit:
            raise ValueError(f"Invalid token count: {r['chunk_id']}")
        unit = (r["table_name"], r["entity_id"], r["unit_index"], int(r["unit_parts"]))
        parts[unit].append(int(r["unit_part"]))
    if cited_damage != Counter(DAMAGE_CHECKS.keys()):
        raise ValueError("Expected one cited upgrade chunk per damage correction")
    for unit, indexes in parts.items():
        if indexes != list(range(unit[-1])):
            raise ValueError(f"Broken continuation: {unit}")
    # Source fields and the evidence offered to retrieval must both retain every original lore passage.
    def lore_chunks(folder: Path) -> Counter:
        return Counter((r["table_name"], r["entity_id"], r["source_text"])
                       for r in read(folder / "rag_chunks.csv") if r["section"] == "lore"
                       and r["source_text"] not in ("%%form_data{lore}%%", REDIRECT))

    if lore_chunks(source) - lore_chunks(output):
        raise ValueError("Missing original lore chunk")


def build(root: Path, source: Path, output: Path) -> None:
    cache = root / "quality_sources"
    before = inventory(source)
    manifest = {r["relative_path"]: r["processed_sha256"] for r in read(source / "_reports/source_manifest.csv")}
    if manifest != {f"{t}.csv": before[f"{t}.csv"] for t in SCHEMAS}:
        raise ValueError("Original category hashes do not match the v1 manifest")
    download_missing(cache)
    damage = damage_evidence(cache)
    with TemporaryDirectory(dir=root, prefix=".build-v2-") as tmp:
        workspace = Path(tmp) / "categories"
        stage = Path(tmp) / "categories_vs2"
        prepare_categories(source, cache, workspace)
        prep.preprocess(workspace, stage)
        clean_chunks(stage)
        report = check_lore(source, stage)
        prep.write_flat(stage / "_reports/damage_check.csv", damage, list(damage[0]))
        prep.write_flat(stage / "_reports/lore_check.csv", report, list(report[0]))
        prep.write_flat(stage / "_reports/input_hashes.csv",
                        ({"path": f"{folder.name}/{path}", "sha256": value}
                         for folder in (source, cache) for path, value in sorted(inventory(folder).items())),
                        ["path", "sha256"])
        validate(root, source, stage, report)
        if inventory(source) != before:
            raise ValueError("Input snapshot changed during build")
        if output.exists():
            raise FileExistsError(f"Existing snapshot protected: {output}")
        stage.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "clean", "validate"))
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--raw-dir", type=Path, help="Optional Scraping-ds3 raw HTML and metadata cache")
    args = parser.parse_args()
    csv.field_size_limit(10_000_000)
    root = args.data_dir.resolve()
    output = root / "categories_vs2"
    archive = root / "archive/categories_vs1.zip"
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "categories_vs1"
        if archive.is_file():
            if prep.file_hash(archive) != V1_ARCHIVE_SHA256:
                raise ValueError(f"Original archive SHA-256 mismatch: {archive}")
            with ZipFile(archive) as snapshot:
                snapshot.extractall(source)
        elif args.action != "audit" or not output.is_dir():
            parser.error(f"Original dataset required for {args.action}: {archive}")

        if args.action == "audit":
            if source.exists():
                audit(source)
            if output.exists():
                audit(output)
            if args.raw_dir and args.raw_dir.is_dir():
                audit_missing_stats(output if output.exists() else source, args.raw_dir)
            return
        if args.action == "clean" and not output.exists():
            build(root, source, output)
            return

        expected = {row["path"]: row["sha256"] for row in read(output / "_reports/input_hashes.csv")}
        actual = {f"{folder.name}/{path}": value for folder in (source, root / "quality_sources")
                  for path, value in inventory(folder).items()}
        if expected != actual:
            raise ValueError("Source inventory changed since build")
        validate(root, source, output)


if __name__ == "__main__":
    main()

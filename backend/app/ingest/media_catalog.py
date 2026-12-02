"""Sequential catalog collection with resumable files and explicit review states."""
from collections import Counter
from collections.abc import Callable, Sequence
import csv
import json
from pathlib import Path
from time import sleep

import httpx

from app.ingest.media import (Record, collect_entity_images, read_manifest,
                              validate_image_record, validate_url, PAGE_HOST)

TABLES = ('weapons', 'shields', 'armor', 'armor_sets', 'rings', 'spells', 'items', 'npcs', 'bosses',
          'character_stats', 'classes', 'covenant_ranks', 'covenants', 'endings', 'enemies', 'gifts',
          'infusions', 'locations', 'objects', 'prologue', 'quests', 'reinforcement',
          'soul_transposition', 'stat_modifiers')


def targets(dataset: Path, tables: Sequence[str] = TABLES) -> list[Record]:
    if not tables or set(tables) - set(TABLES):
        raise ValueError('Select supported catalog tables')
    with (dataset / 'rag_entities.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['table_name'] in tables
                and (row['table_name'], row['entity_id']) == (row['canonical_table'], row['canonical_entity_id'])
                and not row['parent_entity_id']]
    return sorted(rows, key=lambda row: (TABLES.index(row['table_name']), row['entity_name'], row['entity_id']))


def collect_catalog(client: httpx.Client, root: Path, entities: Sequence[Record], *, delay: float = 0.1,
                    progress: Callable[[list[dict]], None] | None = None) -> list[dict]:
    if delay < 0:
        raise ValueError('Delay must be nonnegative')
    existing: dict[tuple[str, str], list[Record]] = {}
    for row in read_manifest(root):
        existing.setdefault((row['table_name'], row['entity_id']), []).append(row)
    results = []
    for entity in entities:
        result = {key: entity[key] for key in ('table_name', 'entity_id', 'entity_name', 'source_url')}
        result.update(status='missing', image_ids=[], candidates=[])
        try:
            validate_url(entity['source_url'], PAGE_HOST)
            known = existing.get((entity['table_name'], entity['entity_id']), [])
            if known:
                for row in known:
                    if row['source_page_url'] != entity['source_url']:
                        raise ValueError('Existing image source differs from the current entity')
                    validate_image_record(root, row)
                result['image_ids'] = [row['image_id'] for row in known]
                statuses = {row['review_status'] for row in known}
                result['status'] = 'pending' if 'pending' in statuses else ('approved' if 'approved' in statuses else 'rejected')
            else:
                if delay:
                    sleep(delay)
                caption = f"Biểu tượng minh hoạ {entity['entity_name']}" if entity['table_name'] == 'endings' else f"Ảnh nhận diện {entity['entity_name']}"
                candidates, collected = collect_entity_images(client, entity, root, caption)
                result['candidates'] = candidates
                if len(candidates) > 8:
                    result['status'] = 'needs_review'
                elif candidates:
                    result['image_ids'] = [row['image_id'] for row in collected]
                    result['status'] = 'pending'
        except (ValueError, OSError, httpx.HTTPError) as error:
            # Keep successful files pending and continue; an error never grants approval.
            result.update(status='error', error=f'{type(error).__name__}: {error}')
        results.append(result)
        if progress:
            progress(results)
    return results


def write_report(path: Path, entities: Sequence[Record], results: list[dict]) -> dict:
    groups = {table: {'total': sum(row['table_name'] == table for row in entities),
                      **dict(Counter(row['status'] for row in results if row['table_name'] == table))}
              for table in dict.fromkeys(row['table_name'] for row in entities)}
    report = {'targets': len(entities), 'processed': len(results), 'groups': groups, 'records': results}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)
    return report

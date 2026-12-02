import pytest
from pydantic import ValidationError

from app.api.schemas.chat import ChatResponse
from app.api.schemas.image import AnswerImage
from app.api.schemas.source import Source
from app.rag.agent.loop import AgentRun
from app.rag.agent.tools import Evidence, FinalAnswer
from app.services import answer_images, chat_service


def source(number=1, entity_id='a' * 64):
    return Source(id=number, chunk_id=f'source-chunk-{number}', table_name='items', entity_id=entity_id,
                  entity_name='Estus Shard', source_url='https://darksouls3.wikidot.com/tool:estus-shard',
                  text='Estus Shard is an item.', text_vi='Estus Shard là một vật phẩm.')


@pytest.fixture
def images(media_manifest, monkeypatch):
    root, row, _, _ = media_manifest
    row = {**row, 'entity_name': 'Estus Shard', **{key: int(row[key]) for key in ('byte_size', 'width', 'height')}}
    lookup = {('items', row['entity_id']): [row]}
    calls = []
    def find(connection, table, entity_id):
        calls.append((table, entity_id))
        return lookup.get((table, entity_id), [])
    monkeypatch.setattr(answer_images, 'find_images_for_entity', find)
    monkeypatch.setattr(chat_service.settings, 'media_dir', root)
    return lookup, calls, row


def response(images, sources=None, **flags):
    return ChatResponse(answer='Estus Shard [1].', sources=sources or [source()], images=images,
                        mode='agentic', insufficient_evidence=False, warnings=[], **flags)


def test_same_entity_chunks_share_image_and_all_source_numbers(images):
    _, calls, row = images
    result = answer_images.images_for_sources(None, [source(), source(2)])
    assert len(result) == 1
    assert result[0].image_id == row['image_id']
    assert result[0].source_ids == [1, 2]
    assert result[0].media_url == '/api/media/' + row['image_id']
    assert result[0].credit == row['credit']
    assert calls == [('items', 'a' * 64)]


def test_two_entities_keep_their_own_source_numbers(images):
    lookup, _, row = images
    lookup['items', 'b' * 64] = [{**row, 'image_id': 'b' * 64, 'entity_name': 'Other item'}]
    result = answer_images.images_for_sources(None, [source(), source(2, 'b' * 64)])
    assert [(image.entity_name, image.source_ids) for image in result] == [('Estus Shard', [1]), ('Other item', [2])]


@pytest.mark.parametrize('status', ['pending', 'rejected'])
def test_unapproved_images_are_omitted(images, status):
    _, _, row = images
    row['review_status'] = status
    assert answer_images.images_for_sources(None, [source()]) == []


def test_missing_image_file_keeps_valid_text_answer(images):
    _, _, row = images
    (chat_service.settings.media_dir / row['local_path']).unlink()
    assert answer_images.images_for_sources(None, [source()]) == []


def test_no_image_or_no_source_is_normal(images):
    assert answer_images.images_for_sources(None, []) == []
    assert answer_images.images_for_sources(None, [source(entity_id='unknown')]) == []


def test_limit_still_collects_later_source_ids(images):
    lookup, _, row = images
    lookup['items', 'a' * 64] = [{**row, 'image_id': f'{number:064x}'} for number in range(11)]
    result = answer_images.images_for_sources(None, [source(), source(2)])
    assert len(result) == 10
    assert all(image.source_ids == [1, 2] for image in result)


def test_dropped_citation_cannot_attach_image_and_numbers_are_renumbered(images, monkeypatch):
    _, calls, _ = images
    valid = source(2)
    bad = source(1, 'b' * 64)
    evidence = Evidence(items={item.chunk_id: item.model_dump() for item in [bad, valid]})
    final = FinalAnswer(status='answer', answer='Estus Shard [2]. ![x](https://evil.test/x.png)', citations=[
        {'chunk_id': bad.chunk_id, 'quote': 'not in the text'},
        {'chunk_id': valid.chunk_id, 'quote': 'Estus Shard'}])
    rounds = []
    def agent(*args, **kwargs):
        rounds.append(kwargs['max_rounds'])
        return AgentRun(final, evidence, 2, ['get_entity', 'final_answer'])
    monkeypatch.setattr(chat_service, 'run_agent', agent)
    result = chat_service.answer_question(None, None, 'Estus Shard?', use_cache=False)
    assert result.requests == 2 and rounds == [3]
    assert [item.chunk_id for item in result.sources] == [valid.chunk_id]
    assert result.images[0].source_ids == [1]
    assert calls == [('items', 'a' * 64)]
    assert 'evil.test' not in result.model_dump_json()


@pytest.mark.parametrize('status', ['direct', 'clarify', 'insufficient', 'answer'])
def test_no_valid_source_status_never_queries_images(images, monkeypatch, status):
    _, calls, _ = images
    final = FinalAnswer(status=status, answer='Response without checked evidence.')
    monkeypatch.setattr(chat_service, 'run_agent', lambda *a, **k: AgentRun(final, Evidence(), 1, []))
    result = chat_service.answer_question(None, None, 'Hello', use_cache=False)
    assert result.images == [] and calls == []


def test_old_response_defaults_to_empty_images():
    payload = {'answer': 'Old answer', 'sources': [], 'mode': 'agentic', 'warnings': [], 'insufficient_evidence': False}
    assert ChatResponse.model_validate(payload).images == []


@pytest.mark.parametrize('patch', [
    {'media_url': 'https://evil.test/x.png'}, {'media_url': '/api/media/' + 'b' * 64},
    {'source_ids': []}, {'source_ids': [1, 1]}, {'source_ids': [0]}, {'source_ids': [True]},
    {'source_page_url': 'javascript:alert(1)'}, {'width': 9000}, {'kind': 'map'},
])
def test_invalid_image_metadata_is_rejected(images, patch):
    image = answer_images.images_for_sources(None, [source()])[0].model_dump()
    with pytest.raises(ValidationError):
        AnswerImage.model_validate({**image, **patch})


def test_response_rejects_orphan_or_duplicate_images(images):
    [image] = answer_images.images_for_sources(None, [source()])
    with pytest.raises(ValidationError):
        response([image.model_copy(update={'source_ids': [99]})])
    with pytest.raises(ValidationError):
        response([image, image])
    with pytest.raises(ValidationError):
        response([image], unverified=True)

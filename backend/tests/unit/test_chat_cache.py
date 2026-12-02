import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError

from app.api.schemas.chat import ChatResponse
from app.api.schemas.source import Source
from app.api.schemas.image import AnswerImage
from app.services import chat_service
from app.services import chat_cache


@pytest.fixture
def cache(monkeypatch):
    monkeypatch.setattr(chat_service.settings, "chat_cache_enabled", True, raising=False)
    monkeypatch.setattr(chat_service.settings, "chat_cache_ttl_seconds", 600, raising=False)
    monkeypatch.setattr(chat_service.settings, "chat_cache_version", "test", raising=False)
    values = {}
    monkeypatch.setattr(chat_cache.store, "read", values.get, raising=False)
    monkeypatch.setattr(chat_cache.store, "write", lambda key, value, ttl: values.__setitem__(key, value), raising=False)
    source = Source(id=1, chunk_id="chunk", table_name="weapons", entity_id="claymore",
                    entity_name="Claymore", source_url="https://example.com", text="Damage: 255",
                    text_vi="Sát thương: 255")
    answer = ChatResponse(answer="Sát thương 255 [1].", sources=[source], mode="agentic",
                          insufficient_evidence=False, warnings=[], requests=2, steps=["get_entity"])
    generate = Mock(side_effect=lambda *args, **kwargs: answer.model_copy(deep=True))
    monkeypatch.setattr(chat_service, "_generate_answer", generate)
    return values, generate


def ask(**kwargs):
    return chat_service.answer_question(None, None, "Claymore?", **kwargs)


def test_cache_hit_preserves_answer_and_sources_without_running_agent(cache):
    values, generate = cache
    first, second = ask(), ask()
    assert first.requests == 2 and not first.cache_hit
    assert second.cache_hit and second.requests == second.http_requests == 0 and second.steps == []
    assert second.answer == first.answer and second.sources == first.sources
    assert second.stats == first.stats and generate.call_count == 1 and len(values) == 1
    assert all("Claymore" not in key for key in values)


@pytest.mark.parametrize("change", [
    {"history": [{"question": "Where?", "answer": "Firelink"}]},
    {"table_name": "weapons"}, {"limit": 3},
])
def test_cache_key_respects_context_and_filters(cache, change):
    _, generate = cache
    ask()
    assert not ask(**change).cache_hit
    assert generate.call_count == 2


@pytest.mark.parametrize("field,value", [("chat_cache_version", "new-data"), ("gemini_model", "new-model"),
                                          ("agent_max_rounds", 2)])
def test_configuration_or_dataset_revision_invalidates_cache(cache, monkeypatch, field, value):
    _, generate = cache
    ask()
    monkeypatch.setattr(chat_service.settings, field, value)
    assert not ask().cache_hit and generate.call_count == 2


@pytest.mark.parametrize("patch", [{"insufficient_evidence": True}, {"unverified": True},
    {"needs_clarification": True}, {"warnings": ["Bad citation"]}, {"sources": []}])
def test_only_clean_sourced_answers_are_cached(cache, patch):
    values, generate = cache
    original = generate.side_effect
    generate.side_effect = lambda *args, **kwargs: original(*args, **kwargs).model_copy(update=patch)
    ask()
    ask()
    assert values == {} and generate.call_count == 2


def test_answer_without_source_translation_is_not_cached(cache):
    values, generate = cache
    answer = generate(None)
    answer.sources[0].text_vi = ""
    generate.side_effect = lambda *args, **kwargs: answer
    ask()
    assert values == {}


def test_corrupt_cache_is_a_miss_not_a_chat_error(cache):
    values, generate = cache
    ask()
    [key] = values
    values[key] = '{"answer": 123}'
    result = ask()
    assert not result.cache_hit and generate.call_count == 2
    assert json.loads(values[key])["answer"] == result.answer


def test_redis_failure_falls_back_to_normal_chat(cache, monkeypatch):
    _, generate = cache
    monkeypatch.setattr(chat_cache.store, "read", Mock(side_effect=ConnectionError("private-host")))
    assert ask().answer and generate.call_count == 1


def test_redis_write_failure_does_not_discard_generated_answer(cache, monkeypatch):
    monkeypatch.setattr(chat_cache.store, "write", Mock(side_effect=ConnectionError("private-host")))
    assert ask().answer and not ask().cache_hit


def test_explicit_bypass_does_not_read_or_write_cache(cache, monkeypatch):
    values, generate = cache
    ask()
    before = dict(values)
    monkeypatch.setattr(chat_cache.store, "read", lambda key: pytest.fail("Unexpected cache read"))
    assert not ask(use_cache=False).cache_hit
    assert values == before and generate.call_count == 2


def test_disabled_cache_does_not_contact_redis(cache, monkeypatch):
    monkeypatch.setattr(chat_service.settings, "chat_cache_enabled", False)
    monkeypatch.setattr(chat_cache.store, "read", lambda key: pytest.fail("Unexpected Redis access"))
    ask()
    assert cache[0] == {}


def test_concurrent_identical_questions_share_one_generated_answer(cache):
    _, generate = cache
    started, release = Event(), Event()
    original = generate.side_effect

    def slow(*args, **kwargs):
        started.set()
        assert release.wait(timeout=5)
        return original(*args, **kwargs)

    generate.side_effect = slow
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(ask)
        assert started.wait(timeout=5)
        second = executor.submit(ask)
        release.set()
        results = [first.result(timeout=5), second.result(timeout=5)]
    assert generate.call_count == 1 and [answer.cache_hit for answer in results] == [False, True]


def test_failed_generation_does_not_poison_cache(cache):
    values, generate = cache
    original = generate.side_effect
    generate.side_effect = RuntimeError("Provider failed")
    with pytest.raises(RuntimeError):
        ask()
    assert values == {}
    generate.side_effect = original
    assert not ask().cache_hit and ask().cache_hit


def test_oversized_answers_are_not_stored(cache, monkeypatch):
    monkeypatch.setattr(chat_cache, "MAX_CACHE_BYTES", 10)
    assert ask().answer
    assert cache[0] == {}


def test_prompt_or_code_revision_changes_cache_key(cache, monkeypatch):
    ask()
    monkeypatch.setattr(chat_cache, "source_revision", lambda: "new-deployment")
    assert not ask().cache_hit and cache[1].call_count == 2


def test_different_questions_do_not_share_an_answer(cache):
    ask()
    result = chat_service.answer_question(None, None, "Different question")
    assert not result.cache_hit and cache[1].call_count == 2


def install_image(cache):
    _, generate = cache
    original = generate.side_effect
    image = AnswerImage(image_id='a' * 64, entity_name='Claymore', media_url='/api/media/' + 'a' * 64,
                        caption='Ảnh thử nghiệm', kind='entity', source_ids=[1],
                        source_page_url='https://darksouls3.wikidot.com/weapon:claymore',
                        credit='Generated test fixture', width=32, height=24)
    generate.side_effect = lambda *a, **kw: original(*a, **kw).model_copy(update={'images': [image.model_copy(deep=True)]})
    return image


def test_cache_retains_image_metadata_without_regeneration(cache):
    install_image(cache)
    first, second = ask(), ask()
    assert first.images and second.images == first.images
    assert second.cache_hit and second.requests == second.http_requests == 0
    assert cache[1].call_count == 1


@pytest.mark.parametrize('patch', [{'media_url': 'https://evil.test/x.png'}, {'source_ids': [99]}])
def test_corrupt_image_cache_is_regenerated(cache, patch):
    install_image(cache)
    ask()
    values, generate = cache
    [key] = values
    payload = json.loads(values[key])
    payload['images'][0].update(patch)
    values[key] = json.dumps(payload)
    result = ask()
    assert not result.cache_hit and generate.call_count == 2
    assert result.images[0].source_ids == [1]
    assert result.images[0].media_url.startswith('/api/media/')


def test_old_cache_without_images_is_compatible(cache):
    ask()
    values, generate = cache
    [key] = values
    payload = json.loads(values[key])
    payload.pop('images', None)
    values[key] = json.dumps(payload)
    result = ask()
    assert result.cache_hit and result.images == [] and generate.call_count == 1


def test_image_revision_and_bypass_use_fresh_metadata(cache, monkeypatch):
    image = install_image(cache)
    first = ask()
    image.caption = 'Ảnh phiên bản mới'
    fresh = ask(use_cache=False)
    assert fresh.images[0].caption != first.images[0].caption and not fresh.cache_hit
    monkeypatch.setattr(chat_service.settings, 'chat_cache_version', 'new-image-data')
    result = ask()
    assert not result.cache_hit and result.images[0].caption == image.caption

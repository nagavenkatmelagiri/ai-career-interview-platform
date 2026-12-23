import json

import httpx
import pytest
from django.conf import settings

from ai.llm.client import LLMError, LLMUnavailable, OllamaClient


def client_for(handler):
    return OllamaClient("http://ollama.test", "m", transport=httpx.MockTransport(handler))


def test_generate_sends_messages_and_returns_text():
    def handler(request):
        body = json.loads(request.content)
        assert request.url.path == "/api/chat"
        assert body["stream"] is False and body["think"] is False
        assert [m["role"] for m in body["messages"]] == ["system", "user"]
        return httpx.Response(200, json={"message": {"content": " hello "}})

    assert client_for(handler).generate("hi", system="be brief") == "hello"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(404, json={"error": "model not found"}),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"message": {"content": ""}}),
    ],
)
def test_bad_responses_raise_llm_error(response):
    with pytest.raises(LLMError):
        client_for(lambda request: response).generate("hi")


def test_unreachable_server_raises_llm_error():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMUnavailable):
        client_for(handler).generate("hi")


def test_generate_json_sends_the_schema_and_returns_an_object():
    def handler(request):
        body = json.loads(request.content)
        assert body["format"] == {"type": "object"}
        assert body["options"]["num_ctx"] == 8192 and body["options"]["seed"] == 3
        return httpx.Response(200, json={"message": {"content": '{"a": 1}'}})

    assert client_for(handler).generate_json("hi", system="s", schema={"type": "object"}, seed=3) == {"a": 1}


@pytest.mark.parametrize("content", ["not json", "[1]", '{"cut off'])
def test_generate_json_refuses_other_replies(content):
    client = client_for(lambda request: httpx.Response(200, json={"message": {"content": content}}))
    with pytest.raises(LLMError) as error:
        client.generate_json("hi", system="s", schema={})
    assert not isinstance(error.value, LLMUnavailable)


@pytest.mark.integration
def test_configured_qwen_model_responds():
    client = OllamaClient(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL)
    answer = client.generate("What is the capital of France? Reply with one word.")
    # Exact match: some models (qwen3:4b) ignore think=False and leak their reasoning.
    assert answer.strip(" .").lower() == "paris"

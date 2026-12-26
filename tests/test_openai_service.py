"""OpenAIService through the real OpenAI SDK, with HTTP served by a mock transport.

The other tests replace OpenAIService with mocks, so these are the tests
that would notice the SDK and the Responses API calls disagreeing.
"""

from __future__ import annotations

import json

import httpx
from openai import OpenAI

from app.services.openai_service import OpenAIService


def _response(text: str) -> dict:
    return {
        "id": "resp_1",
        "object": "response",
        "created_at": 0,
        "status": "completed",
        "model": "gpt-4o-mini",
        "output": [
            {
                "type": "message",
                "id": "msg_1",
                "status": "completed",
                "role": "assistant",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
    }


def _service(text: str) -> tuple[OpenAIService, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_response(text))

    service = OpenAIService()
    service._client = OpenAI(  # noqa: SLF001 - swap in the mock transport
        api_key="sk-test",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    return service, requests


def test_categorize_email_requests_json_and_parses_it():
    service, requests = _service(
        json.dumps({"category": "Work", "confidence": 0.9, "reasoning": "A report request."})
    )

    result = service.categorize_email("Quarterly report", "Please send it by Friday.")

    assert result == {"category": "Work", "confidence": 0.9, "reasoning": "A report request."}
    sent = json.loads(requests[0].content)
    assert requests[0].url.path == "/v1/responses"
    assert sent["text"] == {"format": {"type": "json_object"}}
    assert "Quarterly report" in sent["input"]


def test_summarize_email_returns_summary_and_key_points():
    service, _ = _service(json.dumps({"summary": "Report due Friday.", "key_points": ["Q3"]}))

    assert service.summarize_email("Report", "Body") == {
        "summary": "Report due Friday.",
        "key_points": ["Q3"],
    }


def test_generate_reply_returns_plain_text():
    service, requests = _service("  Thanks, I will send it Friday.  ")

    reply = service.generate_reply("Report", "Body", "boss@example.com", tone="friendly")

    assert reply == "Thanks, I will send it Friday."
    assert "friendly" in json.loads(requests[0].content)["instructions"]

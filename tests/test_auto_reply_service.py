"""Unit tests for AutoReplyService with stand-in Gmail, OpenAI and repository objects."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.domain.entities import EmailMessage
from app.services.auto_reply_service import AutoReplyService


@pytest.fixture
def message() -> EmailMessage:
    return EmailMessage(
        message_id="msg-123",
        thread_id="thread-123",
        sender="client@example.com",
        to="me@example.com",
        subject="Invoice question",
        snippet="Could you resend...",
        body="Could you resend last month's invoice?",
    )


def _service(message: EmailMessage | None):
    gmail = MagicMock()
    gmail.get_message.return_value = message
    openai = MagicMock()
    openai.generate_reply.return_value = "Sure, attached again."
    repository = MagicMock()
    return AutoReplyService(gmail_service=gmail, openai_service=openai, repository=repository), gmail, repository


def test_draft_and_send_drafts_and_records_without_sending(message: EmailMessage):
    service, gmail, repository = _service(message)

    draft, sent = service.draft_and_send("msg-123", tone="friendly", send=False)

    assert (draft.reply_body, draft.tone, sent) == ("Sure, attached again.", "friendly", False)
    gmail.send_reply.assert_not_called()
    repository.save_processed_email.assert_called_once_with(
        message_id="msg-123",
        subject="Invoice question",
        sender="client@example.com",
        reply_sent=False,
    )


def test_draft_and_send_sends_and_records(message: EmailMessage):
    service, gmail, repository = _service(message)

    _draft, sent = service.draft_and_send("msg-123", send=True)

    assert sent is True
    gmail.send_reply.assert_called_once_with("msg-123", "Sure, attached again.")
    assert repository.save_processed_email.call_args.kwargs["reply_sent"] is True
    gmail.get_message.assert_called_once_with("msg-123")


def test_draft_and_send_unknown_message_raises_value_error():
    service, gmail, repository = _service(None)

    with pytest.raises(ValueError):
        service.draft_and_send("missing", send=True)
    gmail.send_reply.assert_not_called()
    repository.save_processed_email.assert_not_called()

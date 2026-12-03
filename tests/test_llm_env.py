import json
import unittest
from types import SimpleNamespace
from unittest.mock import call, patch

from linktrace.llm import Drafter, DraftUnavailable


INSTRUCTIONS = (
    "Classify the question and map requested financial metrics to the provided types. "
    "Use clarification for unrecognized requests. The application resolves names and periods itself."
)
SCHEMA = {
    "name": "research_intent", "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "intent": {"type": "string", "enum": ["compare", "follow_up", "clarification"]},
            "metrics": {"type": "array", "items": {
                "type": "string", "enum": ["revenue", "operating_cash_flow"],
            }},
        },
        "required": ["intent", "metrics"],
        "additionalProperties": False,
    },
}


class BadRequestError(Exception):
    pass


class LLMEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.openai = self.enterContext(patch("openai.OpenAI"))
        client = self.openai.return_value.__enter__.return_value
        self.responses = client.responses.create
        self.chat = client.chat.completions.create
        self.intent = {"intent": "compare", "metrics": ["revenue"]}
        content = json.dumps(self.intent)
        self.responses.return_value = SimpleNamespace(status="completed", output_text=content)
        self.chat.return_value = SimpleNamespace(choices=[
            SimpleNamespace(message=SimpleNamespace(content=content)),
        ])

    def _parse(self, overrides, question="Compare revenue"):
        with patch.dict(
            "os.environ", {"LINKTRACE_LLM_API_KEY": "test-key", **overrides}, clear=True,
        ):
            return Drafter().parse(question, timeout=3.5)

    def _assert_provider(self, overrides, base_url, model):
        self.assertEqual(self._parse(overrides), self.intent)
        self.openai.assert_called_with(api_key="test-key", base_url=base_url, timeout=3.5, max_retries=0)
        self.assertEqual(self.responses.call_args.kwargs["model"], model)
        self.chat.assert_not_called()

    def test_unset_overrides_use_defaults(self):
        self._assert_provider({}, "https://api.openai.com/v1", "gpt-5.4-mini-2026-03-17")

    def test_configured_overrides_are_used(self):
        self._assert_provider({
            "LINKTRACE_LLM_BASE_URL": "https://openrouter.ai/api/v1",
            "LINKTRACE_LLM_MODEL": "openai/gpt-5.4-mini",
        }, "https://openrouter.ai/api/v1", "openai/gpt-5.4-mini")

    def test_blank_overrides_use_defaults(self):
        for value in ("", " \t\n"):
            with self.subTest(value=value):
                self._assert_provider({
                    "LINKTRACE_LLM_BASE_URL": value,
                    "LINKTRACE_LLM_MODEL": value,
                }, "https://api.openai.com/v1", "gpt-5.4-mini-2026-03-17")

    def test_unset_style_preserves_responses_request(self):
        self.assertEqual(self._parse({}, "Compare Lowe’s revenue"), self.intent)
        self.responses.assert_called_once_with(
            model="gpt-5.4-mini-2026-03-17", instructions=INSTRUCTIONS,
            input='{"question": "Compare Lowe’s revenue"}',
            store=False, max_output_tokens=850, reasoning={"effort": "none"},
            text={"format": {"type": "json_schema", **SCHEMA}},
        )
        self.chat.assert_not_called()

    def test_non_chat_styles_use_responses(self):
        for value in ("responses", "", " \t\n", "unknown"):
            with self.subTest(value=value):
                self._assert_provider({"LINKTRACE_LLM_API_STYLE": value},
                                      "https://api.openai.com/v1", "gpt-5.4-mini-2026-03-17")

    def test_chat_request_and_parsed_content(self):
        self.assertEqual(self._parse({"LINKTRACE_LLM_API_STYLE": "chat"}, "Compare Lowe’s revenue"), self.intent)
        self.chat.assert_called_once_with(
            model="gpt-5.4-mini-2026-03-17",
            messages=[{"role": "system", "content": INSTRUCTIONS},
                      {"role": "user", "content": '{"question": "Compare Lowe’s revenue"}'}],
            response_format={"type": "json_schema", "json_schema": SCHEMA},
            temperature=0, max_tokens=4000, reasoning_effort="low",
        )
        self.responses.assert_not_called()

    def test_chat_style_and_overrides_are_normalized(self):
        self.assertEqual(self._parse({
            "LINKTRACE_LLM_API_STYLE": " \tChAt\n",
            "LINKTRACE_LLM_BASE_URL": " https://example.com/v1 ",
            "LINKTRACE_LLM_MODEL": " alternate-model ",
        }), self.intent)
        self.openai.assert_called_once_with(api_key="test-key", base_url="https://example.com/v1",
                                            timeout=3.5, max_retries=0)
        self.assertEqual(self.chat.call_args.kwargs["model"], "alternate-model")
        self.responses.assert_not_called()

    def test_chat_incomplete_content(self):
        responses = [
            SimpleNamespace(),
            SimpleNamespace(choices=[]),
            SimpleNamespace(choices=[SimpleNamespace()]),
            SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace())]),
        ]
        for content in (None, "", " \t\n", 42):
            responses.append(SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))]))
        for response in responses:
            with self.subTest(response=response):
                self.chat.return_value = response
                with self.assertRaises(DraftUnavailable) as error:
                    self._parse({"LINKTRACE_LLM_API_STYLE": "chat"})
                self.assertEqual(str(error.exception), "The drafting provider returned an incomplete response.")

    def test_chat_retries_bad_request_with_json_object(self):
        self.chat.side_effect = [BadRequestError("private SDK message"), self.chat.return_value]
        with patch("openai.BadRequestError", BadRequestError):
            self.assertEqual(self._parse({
                "LINKTRACE_LLM_API_STYLE": "chat",
                "LINKTRACE_LLM_MODEL": "alternate-model",
            }, "Compare Lowe’s revenue"), self.intent)

        payload_json = '{"question": "Compare Lowe’s revenue"}'
        schema_json = json.dumps(SCHEMA["schema"], ensure_ascii=False)
        self.assertEqual(self.chat.call_args_list, [
            call(
                model="alternate-model",
                messages=[{"role": "system", "content": INSTRUCTIONS},
                          {"role": "user", "content": payload_json}],
                response_format={"type": "json_schema", "json_schema": SCHEMA},
                temperature=0, max_tokens=4000, reasoning_effort="low",
            ),
            call(
                model="alternate-model",
                messages=[{"role": "system", "content": INSTRUCTIONS},
                          {"role": "user", "content": (
                              f"{payload_json}\nRespond with a single JSON object matching "
                              f"this JSON Schema exactly: {schema_json}"
                          )}],
                response_format={"type": "json_object"},
                temperature=0, max_tokens=4000,
            ),
        ])
        self.responses.assert_not_called()

    def test_chat_stops_after_second_bad_request(self):
        self.chat.side_effect = BadRequestError("private SDK message")
        with patch("openai.BadRequestError", BadRequestError), self.assertRaises(DraftUnavailable) as error:
            self._parse({"LINKTRACE_LLM_API_STYLE": "chat"})
        self.assertEqual(str(error.exception), "Model request unavailable (BadRequestError).")
        self.assertEqual(self.chat.call_count, 2)

    def test_chat_invalid_json_is_redacted(self):
        self.chat.return_value.choices[0].message.content = "private non-JSON response"
        with self.assertRaises(DraftUnavailable) as error:
            self._parse({"LINKTRACE_LLM_API_STYLE": "chat"})
        self.assertEqual(str(error.exception), "Model request unavailable (JSONDecodeError).")

    def test_chat_does_not_retry_other_errors(self):
        self.chat.side_effect = RuntimeError("private SDK message")
        with self.assertRaises(DraftUnavailable) as error:
            self._parse({"LINKTRACE_LLM_API_STYLE": "chat"})
        self.assertEqual(str(error.exception), "Model request unavailable (RuntimeError).")
        self.assertEqual(self.chat.call_count, 1)

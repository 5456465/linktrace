import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from linktrace.llm import Drafter


class LLMEnvironmentTests(unittest.TestCase):
    def _parse(self, overrides):
        intent = {"intent": "compare", "metrics": ["revenue"]}
        drafter = Drafter()
        with patch("openai.OpenAI") as openai, patch.dict(
            "os.environ", {"LINKTRACE_LLM_API_KEY": "test-key", **overrides}, clear=True,
        ):
            create = openai.return_value.__enter__.return_value.responses.create
            create.return_value = SimpleNamespace(status="completed", output_text=json.dumps(intent))
            self.assertEqual(drafter.parse("Compare revenue", timeout=3.5), intent)
            openai.assert_called_once()
            create.assert_called_once()
            return openai.call_args.kwargs, create.call_args.kwargs

    def _assert_provider(self, overrides, base_url, model):
        client, request = self._parse(overrides)
        self.assertEqual(client["base_url"], base_url)
        self.assertEqual(request["model"], model)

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

    def test_key_timeout_retries_and_strict_schema(self):
        client, request = self._parse({})
        self.assertEqual(client["api_key"], "test-key")
        self.assertEqual(client["timeout"], 3.5)
        self.assertEqual(client["max_retries"], 0)
        self.assertEqual(request["text"], {"format": {
            "type": "json_schema", "name": "research_intent", "strict": True,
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
        }})

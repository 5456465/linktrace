"""The sole model adapter. Callers supply typed, application-owned options."""

import json
import os

BASE_URL = "https://api.openai.com/v1"
MODEL = "gpt-5.4-mini-2026-03-17"
KEY_VARIABLE = "LINKTRACE_LLM_API_KEY"
NEEDS_KEY = "Drafting needs a key — see README."


class DraftUnavailable(RuntimeError):
    pass


class Drafter:
    @property
    def configured(self):
        return bool(os.environ.get(KEY_VARIABLE, "").strip())

    def _json(self, name, properties, instructions, payload, timeout):
        try:
            from openai import OpenAI
            base_url = os.environ.get("LINKTRACE_LLM_BASE_URL", "").strip() or BASE_URL
            model = os.environ.get("LINKTRACE_LLM_MODEL", "").strip() or MODEL
            use_chat = os.environ.get("LINKTRACE_LLM_API_STYLE", "").strip().lower() == "chat"
            json_schema = {
                "name": name, "strict": True,
                "schema": {"type": "object", "properties": properties,
                           "required": list(properties), "additionalProperties": False},
            }
            with OpenAI(api_key=os.environ[KEY_VARIABLE], base_url=base_url,
                        timeout=timeout, max_retries=0) as client:
                payload_json = json.dumps(payload, ensure_ascii=False)
                if use_chat:
                    from openai import BadRequestError

                    try:
                        response = client.chat.completions.create(
                            model=model,
                            messages=[{"role": "system", "content": instructions},
                                      {"role": "user", "content": payload_json}],
                            response_format={"type": "json_schema", "json_schema": json_schema},
                            temperature=0, max_tokens=4000, reasoning_effort="low",
                        )
                    except BadRequestError:
                        schema_json = json.dumps(json_schema["schema"], ensure_ascii=False)
                        retry_payload = (
                            f"{payload_json}\n"
                            f"Respond with a single JSON object matching this JSON Schema exactly: {schema_json}"
                        )
                        response = client.chat.completions.create(
                            model=model,
                            messages=[{"role": "system", "content": instructions},
                                      {"role": "user", "content": retry_payload}],
                            response_format={"type": "json_object"},
                            temperature=0, max_tokens=4000,
                        )
                else:
                    response = client.responses.create(
                        model=model, instructions=instructions, input=payload_json,
                        store=False, max_output_tokens=850, reasoning={"effort": "none"},
                        text={"format": {"type": "json_schema", **json_schema}},
                    )
            if use_chat:
                choices = getattr(response, "choices", None)
                message = getattr(choices[0], "message", None) if choices else None
                content = getattr(message, "content", None)
                if isinstance(content, str) and content.strip():
                    return json.loads(content)
            elif response.status == "completed" and response.output_text:
                return json.loads(response.output_text)
            raise DraftUnavailable("The drafting provider returned an incomplete response.")
        except DraftUnavailable:
            raise
        except Exception as error:
            # Never surface SDK messages, which may include credential or request details.
            raise DraftUnavailable(f"Model request unavailable ({type(error).__name__}).") from None

    def parse(self, question, timeout):
        return self._json(
            "research_intent", {
                "intent": {"type": "string", "enum": ["compare", "follow_up", "clarification"]},
                "metrics": {"type": "array", "items": {"type": "string", "enum": ["revenue", "operating_cash_flow"]}},
            },
            "Classify the question and map requested financial metrics to the provided types. "
            "Use clarification for unrecognized requests. The application resolves names and periods itself.",
            {"question": question}, timeout,
        )

    def draft(self, question, claims, timeout):
        return self._json(
            "evidence_bound_conclusion", {
                "conclusion": {"type": "array", "items": {
                    "type": "object", "properties": {
                        "claim_id": {"type": "string"}, "text": {"type": "string"},
                        "kind": {"type": "string", "enum": ["fact", "inference", "open_question"]},
                        "evidence_ids": {"type": "array", "items": {"type": "string"}},
                    }, "required": ["claim_id", "text", "kind", "evidence_ids"], "additionalProperties": False,
                }},
            },
            "Draft a short conclusion by selecting and ordering up to three supplied statements. Copy their "
            "text, kind, and citations verbatim. Every available statement is already verified. Select "
            "statements relevant to the question. Omit all other assertions, figures, and commentary.",
            {"question": question, "claims": claims}, timeout,
        )["conclusion"]

"""Talking to a chat model through the OpenAI compatible API shape.

Gemini, Groq, OpenAI and local servers like Ollama all accept this format,
so one client covers all of them.
"""

import json
import os
import urllib.error
import urllib.request

DEFAULTS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-3.8-flash",
        "env": "GEMINI_API_KEY",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
        "env": "GROQ_API_KEY",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "env": "OPENAI_API_KEY",
    },
}

PROVIDERS = tuple(DEFAULTS)


class LLMError(RuntimeError):
    pass


class Client:
    def __init__(self, provider="gemini", model=None, api_key=None, base_url=None, timeout=300):
        if provider not in DEFAULTS:
            raise LLMError(f"unknown provider: {provider}")
        config = DEFAULTS[provider]
        self.base_url = (base_url or config["base_url"]).rstrip("/")
        self.model = model or config["model"]
        self.api_key = api_key if api_key is not None else os.environ.get(config["env"], "").strip()
        self.timeout = timeout
        self.calls = 0

    def chat(self, messages, temperature=0.2):
        body = json.dumps(
            {"model": self.model, "messages": messages, "temperature": temperature}
        ).encode()
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(
            self.base_url + "/chat/completions", data=body, headers=headers, method="POST"
        )
        self.calls += 1
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:400]
            raise LLMError(f"HTTP {error.code} from the model: {detail}")
        except urllib.error.URLError as error:
            raise LLMError(f"could not reach {self.base_url}: {error.reason}")
        except ValueError:
            raise LLMError("the model service did not return JSON")
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"unexpected response shape: {str(data)[:200]}")

    def chat_json(self, messages, attempts=3):
        """Ask for JSON and repair it when the model wraps it in text or fences."""
        conversation = list(messages)
        last_error = None
        for _ in range(attempts):
            answer = self.chat(conversation)
            try:
                return parse_json(answer)
            except ValueError as error:
                last_error = error
                conversation = conversation + [
                    {"role": "assistant", "content": answer},
                    {
                        "role": "user",
                        "content": "الرد مش JSON صالح. ابعت نفس المحتوى JSON بس، من غير أي كلام قبله أو بعده.",
                    },
                ]
        raise LLMError(f"the model did not return valid JSON: {last_error}")


def parse_json(text):
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("no JSON object in the answer")
    return json.loads(cleaned[start:end + 1])

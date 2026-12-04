"""Speech to text. Every backend returns plain text."""

import json
import os
import urllib.error
import urllib.request
import uuid

GROQ_BASE = "https://api.groq.com/openai/v1"
OPENAI_BASE = "https://api.openai.com/v1"
DEEPGRAM_BASE = "https://api.deepgram.com/v1"

DEFAULT_MODELS = {
    "groq": "whisper-large-v3",
    "openai": "whisper-1",
    "deepgram": "nova-3",
}

ENV_KEYS = {
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "deepgram": "DEEPGRAM_API_KEY",
}

PROVIDERS = tuple(DEFAULT_MODELS)


class AsrError(RuntimeError):
    pass


def transcribe(path, provider="deepgram", language="ar", model=None, api_key=None, base_url=None):
    if provider not in PROVIDERS:
        raise AsrError(f"unknown provider: {provider}")
    key = api_key or os.environ.get(ENV_KEYS[provider], "").strip()
    if not key:
        raise AsrError(
            f"{ENV_KEYS[provider]} is not set. Copy .env.example to .env and put your key there."
        )
    model = model or DEFAULT_MODELS[provider]
    if provider == "deepgram":
        base = base_url or DEEPGRAM_BASE
        return _deepgram(path, base, key, model, language)
    base = base_url or (GROQ_BASE if provider == "groq" else OPENAI_BASE)
    return _whisper(path, base, key, model, language)


def _whisper(path, base, key, model, language):
    fields = {
        "model": model,
        "language": language,
        "response_format": "json",
        "temperature": "0",
    }
    data = _post_multipart(
        base.rstrip("/") + "/audio/transcriptions", fields, path, {"Authorization": f"Bearer {key}"}
    )
    text = (data.get("text") or "").strip()
    if not text:
        raise AsrError("the service returned no text (silent part?)")
    return text


def _deepgram(path, base, key, model, language):
    query = f"?model={model}&language={language}&smart_format=true&paragraphs=true"
    with open(path, "rb") as handle:
        payload = handle.read()
    data = _request(
        base.rstrip("/") + "/listen" + query,
        payload,
        {"Authorization": f"Token {key}", "Content-Type": "audio/wav"},
    )
    try:
        alternative = data["results"]["channels"][0]["alternatives"][0]
    except (KeyError, IndexError, TypeError):
        raise AsrError("unexpected Deepgram response: no channels")
    paragraphs = (alternative.get("paragraphs") or {}).get("paragraphs") or []
    chunks = []
    for paragraph in paragraphs:
        text = " ".join(
            (sentence.get("text") or "").strip() for sentence in paragraph.get("sentences") or []
        ).strip()
        if text:
            chunks.append(text)
    if chunks:
        return "\n\n".join(chunks)
    text = (alternative.get("transcript") or "").strip()
    if not text:
        raise AsrError("the service returned no text (silent part?)")
    return text


def _request(url, payload, headers, timeout=900):
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:400]
        raise AsrError(f"HTTP {error.code} from {url.split('?')[0]}: {detail}")
    except urllib.error.URLError as error:
        raise AsrError(f"could not reach {url.split('?')[0]}: {error.reason}")
    try:
        return json.loads(body)
    except ValueError:
        raise AsrError(f"the service did not return JSON: {body[:200]}")


def _post_multipart(url, fields, path, headers):
    boundary = "----lecturenotes" + uuid.uuid4().hex
    chunks = []
    for name, value in fields.items():
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    filename = os.path.basename(path)
    chunks.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: audio/wav\r\n\r\n".encode()
    )
    with open(path, "rb") as handle:
        chunks.append(handle.read())
    chunks.append(f"\r\n--{boundary}--\r\n".encode())
    all_headers = dict(headers)
    all_headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    return _request(url, b"".join(chunks), all_headers)

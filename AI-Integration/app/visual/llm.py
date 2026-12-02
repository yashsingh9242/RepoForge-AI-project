"""Multi-provider vision-LLM client (OpenAI, Anthropic, OpenAI-compatible endpoints).

The frontend's model names map to providers below. A model is "configured" only when
its API key is present; otherwise the evaluator falls back to the offline baseline and says so.
Override or extend the mapping with the LLM_MODELS env var (JSON), e.g.
  LLM_MODELS={"Qwen VL": {"provider": "openai_compat", "model": "qwen/qwen2.5-vl-72b-instruct",
              "base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path

DEFAULT_MODELS: dict[str, dict] = {
    "GPT-4o": {"provider": "openai", "model": "gpt-4o", "base_url": "https://api.openai.com/v1", "api_key_env": "OPENAI_API_KEY"},
    "Claude 3.5 Sonnet": {"provider": "anthropic", "model": "claude-3-5-sonnet-latest", "base_url": "https://api.anthropic.com/v1", "api_key_env": "ANTHROPIC_API_KEY"},
    "Gemini 2.0 Flash": {"provider": "openai_compat", "model": "gemini-2.0-flash", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "api_key_env": "GEMINI_API_KEY"},
    "Llama 3.2 Vision": {"provider": "openai_compat", "model": "meta-llama/llama-3.2-11b-vision-instruct", "base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"},
}


class LLMError(Exception):
    pass


def registry() -> dict[str, dict]:
    models = {k: dict(v) for k, v in DEFAULT_MODELS.items()}
    raw = os.getenv("LLM_MODELS", "").strip()
    if raw:
        try:
            extra = json.loads(raw)
            for name, spec in extra.items():
                models[name] = {**models.get(name, {}), **spec}
        except (ValueError, AttributeError) as exc:
            raise LLMError(f"LLM_MODELS is not valid JSON: {exc}") from exc
    return models


def resolve(model_name: str) -> dict | None:
    """Return the spec (with the key attached) if the model is configured, else None."""
    spec = registry().get(model_name)
    if not spec:
        # unknown name: allow raw OpenAI ids like "gpt-4o-mini" when an OpenAI key exists
        if model_name.lower().startswith("gpt") and os.getenv("OPENAI_API_KEY", "").strip():
            spec = {"provider": "openai", "model": model_name, "base_url": "https://api.openai.com/v1", "api_key_env": "OPENAI_API_KEY"}
        else:
            return None
    key = os.getenv(spec.get("api_key_env", ""), "").strip()
    if not key or key.startswith("replace_with"):
        return None
    return {**spec, "api_key": key}


def status() -> dict[str, bool]:
    return {name: resolve(name) is not None for name in registry()}


def _post(url: str, headers: dict, body: dict, timeout: float = 120) -> dict:
    import httpx

    try:
        r = httpx.post(url, json=body, headers=headers, timeout=timeout)
    except httpx.HTTPError as exc:
        raise LLMError(f"Request to {url} failed: {exc}") from exc
    if r.status_code >= 400:
        raise LLMError(f"{url} returned {r.status_code}: {r.text[:200]}")
    try:
        return r.json()
    except ValueError as exc:
        raise LLMError(f"{url} returned non-JSON response") from exc


def vision_answer(spec: dict, image_path: Path, prompt: str, max_tokens: int = 200) -> str:
    b64 = base64.b64encode(Path(image_path).read_bytes()).decode()
    if spec["provider"] == "anthropic":
        data = _post(
            f"{spec['base_url']}/messages",
            {"x-api-key": spec["api_key"], "anthropic-version": "2023-06-01", "content-type": "application/json"},
            {"model": spec["model"], "max_tokens": max_tokens, "messages": [{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                {"type": "text", "text": prompt}]}]},
        )
        try:
            return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text").strip()
        except (KeyError, TypeError) as exc:
            raise LLMError("Unexpected Anthropic response shape") from exc

    data = _post(
        f"{spec['base_url']}/chat/completions",
        {"Authorization": f"Bearer {spec['api_key']}"},
        {"model": spec["model"], "max_tokens": max_tokens, "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]},
    )
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LLMError("Unexpected chat-completions response shape") from exc

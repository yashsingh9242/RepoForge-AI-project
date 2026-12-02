"""LLM provider layer, with HTTP mocked (no network or keys needed)."""
import os
from unittest.mock import patch

import pytest

from app.visual import llm
from app.visual.service import ServiceError

NO_KEYS = {"OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": "", "GEMINI_API_KEY": "", "OPENROUTER_API_KEY": "", "LLM_MODELS": ""}


def dataset(svc):
    imgs = svc.generate_images("Landscapes", "colored shapes", 2, "")["items"]
    svc.generate_tasks(None, [i["id"] for i in imgs], ["Object Counting"])
    return imgs[0]["datasetId"]


def test_status_reflects_keys():
    with patch.dict(os.environ, {**NO_KEYS, "ANTHROPIC_API_KEY": "sk-ant-x"}):
        st = llm.status()
    assert st["Claude 3.5 Sonnet"] is True and st["GPT-4o"] is False


def test_custom_model_via_env():
    env = {**NO_KEYS, "OPENROUTER_API_KEY": "k",
           "LLM_MODELS": '{"Qwen VL": {"provider": "openai_compat", "model": "qwen/x", "base_url": "https://o/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}'}
    with patch.dict(os.environ, env):
        assert llm.resolve("Qwen VL")["model"] == "qwen/x"


def test_bad_llm_models_json_is_reported():
    with patch.dict(os.environ, {**NO_KEYS, "LLM_MODELS": "{oops"}):
        with pytest.raises(llm.LLMError):
            llm.registry()


def test_anthropic_and_chat_request_shapes(tmp_path):
    img = tmp_path / "a.png"
    img.write_bytes(b"\x89PNG fake")
    calls = []

    def fake_post(url, headers, body, timeout=120):
        calls.append((url, headers, body))
        if "anthropic" in url:
            return {"content": [{"type": "text", "text": " 3 "}]}
        return {"choices": [{"message": {"content": " red "}}]}

    with patch.object(llm, "_post", fake_post):
        a = llm.vision_answer({"provider": "anthropic", "model": "m", "base_url": "https://api.anthropic.com/v1", "api_key": "k"}, img, "q")
        o = llm.vision_answer({"provider": "openai", "model": "m", "base_url": "https://api.openai.com/v1", "api_key": "k"}, img, "q")
    assert a == "3" and o == "red"
    assert calls[0][0].endswith("/messages") and calls[0][1]["x-api-key"] == "k"
    assert calls[0][2]["messages"][0]["content"][0]["type"] == "image"
    assert calls[1][0].endswith("/chat/completions") and calls[1][1]["Authorization"] == "Bearer k"


def test_evaluation_uses_configured_provider(svc):
    ds = dataset(svc)
    with patch.dict(os.environ, {**NO_KEYS, "ANTHROPIC_API_KEY": "k"}), patch.object(llm, "vision_answer", lambda *a, **k: "999"):
        ev = svc.create_evaluation("Claude 3.5 Sonnet", ds)
    assert ev["engine"] == "anthropic" and ev["note"] == ""
    assert ev["correct"] == 0 and ev["total"] == 2


def test_unconfigured_model_falls_back_and_says_so(svc):
    ds = dataset(svc)
    with patch.dict(os.environ, NO_KEYS):
        ev = svc.create_evaluation("Gemini 2.0 Flash", ds)
    assert ev["engine"] == "offline-pixel-baseline" and "Gemini 2.0 Flash" in ev["note"]


def test_provider_failure_is_surfaced_not_scored(svc):
    ds = dataset(svc)

    def boom(*a, **k):
        raise llm.LLMError("401 unauthorized")

    with patch.dict(os.environ, {**NO_KEYS, "OPENAI_API_KEY": "bad"}), patch.object(llm, "vision_answer", boom):
        with pytest.raises(ServiceError) as e:
            svc.create_evaluation("GPT-4o", ds)
    assert e.value.status == 502 and "401" in e.value.message
    assert svc.list_evaluations()["items"] == []

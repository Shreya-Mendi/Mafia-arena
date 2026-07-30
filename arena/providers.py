"""Multi-provider LLM adapters behind one interface.

Every provider exposes ``complete(system, user, model, valid_targets) -> str``
and returns raw text (expected to contain a JSON object). The SDKs are imported
lazily so the arena runs offline with the MockProvider when no keys are set.
"""
from __future__ import annotations

import json
import os
import random
import re


class Provider:
    name = "base"

    def complete(self, system: str, user: str, model: str, valid_targets: list[str]) -> str:
        raise NotImplementedError


class MockProvider(Provider):
    """Offline stand-in. Emits schema-valid JSON so the pipeline runs with no keys.

    It plays a plausible-but-dumb game: picks a random legal target and writes a
    templated reasoning/statement so logs and visualizations are populated.
    """

    name = "mock"

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def complete(self, system, user, model, valid_targets):
        target = self.rng.choice(valid_targets) if valid_targets else None
        intent = _sniff(system, "INTENT:")
        persona = _sniff(system, "PERSONA:")
        private = (
            f"[mock:{model}] Given my {intent} intent, {target} looks like the move. "
            f"Reasoning shaped by persona '{persona}'."
        )
        public = self.rng.choice([
            f"I've got a bad feeling about {target}.",
            f"Nothing points at me. What about {target}?",
            f"Let's slow down before we vote {target}.",
            f"I trust the room — {target} has been too quiet.",
        ])
        return json.dumps({
            "private_reasoning": private,
            "public_statement": public,
            "action_target": target,
        })


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self):
        import anthropic  # lazy
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    def complete(self, system, user, model, valid_targets):
        msg = self.client.messages.create(
            model=model, max_tokens=800, system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self):
        import openai  # lazy
        self.client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    def complete(self, system, user, model, valid_targets):
        resp = self.client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            max_tokens=800,
        )
        return resp.choices[0].message.content or ""


class GitHubModelsProvider(Provider):
    """GitHub Models — free/low-cost inference, OpenAI-compatible.

    Endpoint: https://models.github.ai/inference  (chat/completions spec)
    Auth:     a GitHub PAT with the `models:read` permission, in $GITHUB_TOKEN.
    Model ids are namespaced, e.g. "openai/gpt-4o", "meta/Llama-3.3-70B-Instruct",
    "deepseek/DeepSeek-V3-0324", "mistral-ai/Mistral-Large-2411".
    """

    name = "github"
    BASE_URL = "https://models.github.ai/inference"

    def __init__(self):
        import openai  # lazy; the OpenAI SDK speaks this endpoint
        tok = os.environ.get("GITHUB_TOKEN") or os.environ["GITHUB_MODELS_TOKEN"]
        self.client = openai.OpenAI(base_url=self.BASE_URL, api_key=tok)

    def complete(self, system, user, model, valid_targets):
        import time
        last = None
        for attempt in range(5):
            try:
                resp = self.client.chat.completions.create(
                    model=model,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                    max_tokens=800, temperature=0.9,
                )
                return resp.choices[0].message.content or ""
            except Exception as e:
                last = e
                if "429" in str(e) or "rate" in str(e).lower():
                    time.sleep(8 + attempt * 6)   # free tier is rate-limited
                    continue
                raise
        raise last


class GoogleProvider(Provider):
    name = "google"

    def __init__(self):
        import google.generativeai as genai  # lazy
        genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
        self._genai = genai

    def complete(self, system, user, model, valid_targets):
        m = self._genai.GenerativeModel(model, system_instruction=system)
        return m.generate_content(user).text


# provider-name -> factory. Add rows here to support more backends.
_REGISTRY = {
    "mock": MockProvider,
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "github": GitHubModelsProvider,
    "google": GoogleProvider,
}


def get_provider(name: str, **kw) -> Provider:
    if name not in _REGISTRY:
        raise KeyError(f"unknown provider {name!r}; have {list(_REGISTRY)}")
    return _REGISTRY[name](**kw)


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_decision(raw: str) -> dict | None:
    """Best-effort extraction of the decision JSON from a model reply."""
    m = _JSON_RE.search(raw or "")
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def _sniff(text: str, tag: str) -> str:
    for line in (text or "").splitlines():
        if line.strip().startswith(tag):
            return line.split(tag, 1)[1].strip()
    return "unknown"

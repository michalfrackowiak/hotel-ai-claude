"""Provider factory and runtime lookup.

Turns an :class:`AIProvider` row (or its config dict) into a concrete
``BaseAIProvider`` instance.  This is the single place the agent, chat and
voice layers touch the provider backends.
"""

from __future__ import annotations

import logging
from typing import Optional

from .base import BaseAIProvider
from .models import AgentSettings, AIProvider

logger = logging.getLogger(__name__)

_PROVIDER_CLASSES = {
    "openai": None,  # imported lazily to keep optional deps optional
    "anthropic": None,
    "ollama": None,
}


def _get_provider_class(provider_type: str):
    cls = _PROVIDER_CLASSES.get(provider_type)
    if cls is not None:
        return cls
    if provider_type == "openai":
        from .openai_provider import OpenAIProvider

        _PROVIDER_CLASSES["openai"] = OpenAIProvider
        return OpenAIProvider
    if provider_type == "anthropic":
        from .anthropic_provider import AnthropicProvider

        _PROVIDER_CLASSES["anthropic"] = AnthropicProvider
        return AnthropicProvider
    if provider_type == "ollama":
        from .ollama_provider import OllamaProvider

        _PROVIDER_CLASSES["ollama"] = OllamaProvider
        return OllamaProvider
    raise ValueError(f"Unknown provider type: {provider_type!r}")


def build_provider(config: dict) -> BaseAIProvider:
    """Instantiate a provider from a config dict."""
    provider_type = config.get("provider_type")
    cls = _get_provider_class(provider_type)
    return cls(config)


def build_provider_from_model(provider: AIProvider) -> BaseAIProvider:
    return build_provider(provider.to_config())


def _circuit_breaker_state(provider_type: str) -> dict:
    """Return the circuit-breaker dict for *provider_type* from the module-level cache.

    The key is ``f"cb_{provider_type}"``.  If the key does not exist yet,
    initialise it (closed state, zero failure count).
    """
    cache_key = f"cb_{provider_type}"
    if not hasattr(get_active_provider, "_circuit_breaker_cache"):
        get_active_provider._circuit_breaker_cache = {}
    cb = get_active_provider._circuit_breaker_cache.setdefault(cache_key, {"state": "closed", "failures": 0, "last_fail": None})
    return cb


def _record_failure(provider_type: str) -> None:
    """Record a failure for the provider's circuit breaker."""
    cb = _circuit_breaker_state(provider_type)
    if cb["state"] == "open":
        # Check if the cool-down period (60 s) has elapsed
        import time as _time
        if _time.time() - cb["last_fail"] > 60:
            cb["state"] = "closed"
            cb["failures"] = 0
    else:
        cb["failures"] += 1
        cb["last_fail"] = _time.time()
        if cb["failures"] >= 3:
            cb["state"] = "open"
            cb["failures"] = 0


def _circuit_allowed(provider_type: str) -> bool:
    """Return True if requests to this provider are allowed (circuit closed)."""
    cb = _circuit_breaker_state(provider_type)
    return cb["state"] != "open"


def get_active_provider(language: Optional[str] = None) -> Optional[BaseAIProvider]:
    """Return the provider configured for the reservation agent.

    Falls back to a default provider row, then to a config-driven default
    (``DEFAULT_PROVIDER``) so the system works even before the admin panel
    has been touched.

    Provider failover: if the primary provider is circuit-breaker-blocked
    (too many consecutive failures), the next configured provider type is
    tried.  The order follows the ``DEFAULT_PROVIDER`` env var and the
    ``AIProvider`` model rows ``is_default`` / ``is_active`` flags.
    """
    from django.conf import settings as dj_settings

    qs = AgentSettings.objects.filter(is_active=True)
    if language:
        qs = qs.filter(language=language)
    agent = qs.first()
    if agent is not None and agent.provider_id:
        return _try_provider_chain(agent.provider, language)

    # Fallback: any default provider row.
    default = AIProvider.objects.filter(is_default=True, is_active=True).first()
    if default is not None:
        return _try_provider_chain(default, language)

    # Last-resort: build a synthetic provider from env config.
    provider_type = getattr(dj_settings, "DEFAULT_PROVIDER", "openai")
    model = getattr(dj_settings, "DEFAULT_MODEL", "gpt-4o-mini")
    config = {
        "provider_type": provider_type,
        "model": model,
        "api_key": getattr(dj_settings, f"{provider_type.upper()}_API_KEY", "") or "",
        "base_url": getattr(dj_settings, "OLLAMA_BASE_URL", "") if provider_type == "ollama" else "",
        "timeout_seconds": 120,
        "extra_config": {},
    }
    return _try_provider_chain_config(config, language)


def _try_provider_chain(provider: AIProvider, language: Optional[str]) -> Optional[BaseAIProvider]:
    """Walk the provider chain: try this provider, then fall back to the next
    active provider type in the configured priority (openai → anthropic → ollama)."""
    from .factory import build_provider_from_model, _circuit_allowed, _record_failure

    chain = ["openai", "anthropic", "ollama"]
    start = chain.index(provider.provider_type) if provider.provider_type in chain else 0
    for i in range(start, len(chain)):
        pb_type = chain[i]
        if not _circuit_allowed(pb_type):
            continue
        try:
            return build_provider_from_model(AIProvider.objects.get(
                provider_type=pb_type, is_active=True))
        except Exception:
            _record_failure(pb_type)
            continue
    # All failed — record and give up
    _record_failure(provider.provider_type)
    return None


def _try_provider_chain_config(config: dict, language: Optional[str]) -> Optional[BaseAIProvider]:
    """Walk the provider chain using a raw config dict instead of a model row."""
    from .factory import build_provider, _circuit_allowed, _record_failure

    chain = ["openai", "anthropic", "ollama"]
    start = chain.index(config.get("provider_type", "openai")) if config.get("provider_type") in chain else 0
    for i in range(start, len(chain)):
        pb_type = chain[i]
        if not _circuit_allowed(pb_type):
            continue
        try:
            return build_provider(config)
        except Exception:
            _record_failure(pb_type)
            continue
    _record_failure(config.get("provider_type", "openai"))
    return None


def get_speech_provider(kind: str, language: Optional[str] = None) -> Optional[BaseAIProvider]:
    """Return the STT or TTS provider configured for the active agent."""
    qs = AgentSettings.objects.filter(is_active=True)
    if language:
        qs = qs.filter(language=language)
    agent = qs.first()
    field = "stt_provider" if kind == "stt" else "tts_provider"
    provider = getattr(agent, field) if agent else None
    if provider is None:
        return None
    return build_provider_from_model(provider)
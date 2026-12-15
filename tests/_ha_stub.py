"""Minimal Home Assistant stubs shared by the standalone integration tests."""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

REDACTED = "**REDACTED**"


def redact(value: Any, keys: set[str]) -> Any:
    """Return a copy with the listed keys replaced, like the diagnostics helper."""
    if isinstance(value, dict):
        return {
            key: REDACTED if key in keys else redact(child, keys)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [redact(child, keys) for child in value]
    return value


@dataclass
class StubClock:
    """Mutable clock behind the stub ``homeassistant.util.dt.now``."""

    now: datetime


@dataclass
class StubStore:
    """In-memory replacement for ``homeassistant.helpers.storage.Store``."""

    hass: Any
    version: int
    key: str
    loaded: Any = None
    saved: list[Any] = field(default_factory=list)

    async def async_load(self) -> Any:
        return self.loaded

    async def async_save(self, data: Any) -> None:
        self.saved.append(data)
        self.loaded = data


@dataclass
class HomeAssistantStubs:
    """Handle for a set of installed stubs."""

    clock: StubClock
    stores: list[StubStore]


def install_home_assistant_stubs(now: datetime) -> HomeAssistantStubs:
    """Install the minimal ``homeassistant`` modules into ``sys.modules``."""
    clock = StubClock(now)
    stores: list[StubStore] = []

    class _Store(StubStore):
        def __init__(self, hass: Any, version: int, key: str) -> None:
            super().__init__(hass=hass, version=version, key=key)
            stores.append(self)

    def _now() -> datetime:
        return clock.now

    homeassistant = types.ModuleType("homeassistant")
    core = types.ModuleType("homeassistant.core")
    core.HomeAssistant = object
    components = types.ModuleType("homeassistant.components")
    diagnostics = types.ModuleType("homeassistant.components.diagnostics")
    diagnostics.async_redact_data = redact
    ha_const = types.ModuleType("homeassistant.const")
    ha_const.CONF_HOST = "host"
    helpers = types.ModuleType("homeassistant.helpers")
    storage = types.ModuleType("homeassistant.helpers.storage")
    storage.Store = _Store
    util = types.ModuleType("homeassistant.util")
    util_dt = types.ModuleType("homeassistant.util.dt")
    util_dt.now = _now
    util.dt = util_dt

    sys.modules.update(
        {
            "homeassistant": homeassistant,
            "homeassistant.core": core,
            "homeassistant.components": components,
            "homeassistant.components.diagnostics": diagnostics,
            "homeassistant.const": ha_const,
            "homeassistant.helpers": helpers,
            "homeassistant.helpers.storage": storage,
            "homeassistant.util": util,
            "homeassistant.util.dt": util_dt,
        }
    )
    return HomeAssistantStubs(clock=clock, stores=stores)

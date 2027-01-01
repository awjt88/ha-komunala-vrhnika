"""Waste collection dates for Vrhnika (Komunalno podjetje Vrhnika)."""

import json
from datetime import date
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .dates import merge

DOMAIN = "komunala_vrhnika"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def load_schedule() -> dict:
    """Read the bundled schedule. Blocking, so run it in the executor."""
    return json.loads(Path(__file__).with_name("schedule.json").read_text(encoding="utf-8"))


def routes_of(entry: ConfigEntry) -> dict[str, str]:
    """Chosen route per bin; the settings page overrides the first setup."""
    return entry.options.get("routes", entry.data)


def dates_of(entry: ConfigEntry, schedule: dict, kind: str) -> list[date]:
    """Bundled dates of the chosen route plus the ones added on the settings page."""
    bundled = schedule[kind][routes_of(entry)[kind]]["dates"]
    added = entry.options.get("added", {}).get(kind, [])
    return merge([date.fromisoformat(d) for d in bundled], [date.fromisoformat(d) for d in added])


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the card and the bin pictures. Here and not per entry, because a path can be registered only once."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(f"/{DOMAIN}/card.js", str(Path(__file__).with_name("card.js")), False),
            StaticPathConfig(f"/{DOMAIN}", str(Path(__file__).with_name("images")), False),
        ]
    )
    if "frontend" in hass.config.components:
        # The version makes browsers and the phone apps drop the old card after an update.
        version = (await async_get_integration(hass, DOMAIN)).version
        add_extra_js_url(hass, f"/{DOMAIN}/card.js?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])

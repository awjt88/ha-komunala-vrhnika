"""Waste collection dates for Vrhnika (Komunalno podjetje Vrhnika)."""

import json
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

DOMAIN = "komunala_vrhnika"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def load_schedule() -> dict:
    """Read the bundled schedule. Blocking, so run it in the executor."""
    return json.loads(Path(__file__).with_name("schedule.json").read_text(encoding="utf-8"))


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the bin pictures. Here and not per entry, because a path can be registered only once."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"/{DOMAIN}", str(Path(__file__).with_name("images")), False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])

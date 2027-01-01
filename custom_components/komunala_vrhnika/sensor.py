"""One date sensor per bin: the next collection day."""

from datetime import date

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from . import DOMAIN, dates_of, load_schedule, routes_of

# Fixed ids, so the card in the README works in any language.
BINS = {
    "mixed": "sensor.odvoz_mesani_odpadki",
    "bio": "sensor.odvoz_bio",
    "packaging": "sensor.odvoz_embalaza",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    schedule = await hass.async_add_executor_job(load_schedule)
    version = (await async_get_integration(hass, DOMAIN)).version
    async_add_entities(
        NextCollectionSensor(entry, kind, dates_of(entry, schedule, kind), version)
        for kind in BINS
        if kind in routes_of(entry)
    )


class NextCollectionSensor(SensorEntity):
    # Polling stays on: it re-reads the properties below, so the state moves on after midnight.
    _attr_device_class = SensorDeviceClass.DATE
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, kind: str, dates: list[date], version: str) -> None:
        self._dates = dates
        self._attr_unique_id = f"{entry.entry_id}_{kind}"
        self._attr_translation_key = kind
        # The version makes browsers drop the old picture after an update.
        self._attr_entity_picture = f"/{DOMAIN}/{kind}.svg?v={version}"
        self.entity_id = BINS[kind]

    @property
    def native_value(self) -> date | None:
        """Next collection, today included; unknown once the bundled schedule runs out."""
        today = dt_util.now().date()
        return next((d for d in self._dates if d >= today), None)

    @property
    def extra_state_attributes(self) -> dict[str, str | int] | None:
        if (value := self.native_value) is None:
            return None
        days = (value - dt_util.now().date()).days
        return {"kdaj": {0: "danes", 1: "jutri"}.get(days, f"čez {days} dni"), "dni": days}

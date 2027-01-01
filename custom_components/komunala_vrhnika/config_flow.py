"""Pick the collection route for each bin."""

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from . import DOMAIN, load_schedule


class KomunalaVrhnikaConfigFlow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="Komunala Vrhnika", data=user_input)

        schedule = await self.hass.async_add_executor_job(load_schedule)

        def routes(kind):
            return SelectSelector(
                SelectSelectorConfig(
                    options=[
                        {"value": name, "label": f"{name} – {route['day']}: {route['area']}"}
                        for name, route in schedule[kind].items()
                    ],
                    mode=SelectSelectorMode.LIST,
                )
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("mixed"): routes("mixed"),
                    # Not every street has these two: home composting, packaging drop-off points.
                    vol.Optional("bio"): routes("bio"),
                    vol.Optional("packaging"): routes("packaging"),
                }
            ),
        )

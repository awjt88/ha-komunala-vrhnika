"""First setup, and the settings page: change routes or add next year's dates."""

from datetime import date

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from . import DOMAIN, dates_of, load_schedule, routes_of
from .dates import merge, parse_dates, show, weekly

SCHEDULE_URL = "https://www.kpv.si/mDejavnosti/rzo/rzoUrnik.html"


def routes_schema(schedule: dict) -> vol.Schema:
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

    return vol.Schema(
        {
            vol.Required("mixed"): routes("mixed"),
            # Not every street has these two: home composting, packaging drop-off points.
            vol.Optional("bio"): routes("bio"),
            vol.Optional("packaging"): routes("packaging"),
        }
    )


class KomunalaVrhnikaConfigFlow(ConfigFlow, domain=DOMAIN):
    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return KomunalaVrhnikaOptionsFlow()

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="Komunala Vrhnika", data=user_input)
        schedule = await self.hass.async_add_executor_job(load_schedule)
        return self.async_show_form(step_id="user", data_schema=routes_schema(schedule))


class KomunalaVrhnikaOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id="init", menu_options=["dates", "routes"])

    async def async_step_routes(self, user_input=None):
        current = routes_of(self.config_entry)
        if user_input is not None:
            # Added dates belong to a route, so they go when that route changes.
            added = {
                kind: dates
                for kind, dates in self.config_entry.options.get("added", {}).items()
                if user_input.get(kind) == current.get(kind)
            }
            return self.async_create_entry(data={"routes": user_input, "added": added})
        schedule = await self.hass.async_add_executor_job(load_schedule)
        return self.async_show_form(
            step_id="routes",
            data_schema=self.add_suggested_values_to_schema(routes_schema(schedule), current),
        )

    async def async_step_dates(self, user_input=None):
        routes = routes_of(self.config_entry)
        schedule = await self.hass.async_add_executor_job(load_schedule)
        known = {kind: dates_of(self.config_entry, schedule, kind) for kind in routes}
        errors, detail = {}, ""

        if user_input is not None:
            year = int(user_input["year"])
            added = dict(self.config_entry.options.get("added", {}))
            for kind in routes:
                try:
                    new = parse_dates(user_input.get(kind, ""), year)
                    if kind == "bio":
                        new = self._with_weekly_bio(new, user_input)
                except ValueError as err:
                    errors[kind], detail = err.args
                    break
                if new:
                    # Entering a year again corrects it, so its earlier entries are dropped.
                    earlier = [d for d in added.get(kind, []) if int(d[:4]) < year]
                    added[kind] = earlier + [d.isoformat() for d in new if d.isoformat() not in earlier]
            if not errors:
                return self.async_create_entry(data={"routes": dict(routes), "added": added})

        fields = {
            vol.Required("year", default=known["mixed"][-1].year): NumberSelector(
                NumberSelectorConfig(min=2027, max=2099, mode=NumberSelectorMode.BOX)
            )
        }
        for kind in routes:
            fields[vol.Optional(kind)] = TextSelector(TextSelectorConfig(multiline=True))
            if kind == "bio":
                fields[vol.Optional("bio_from")] = DateSelector()
                fields[vol.Optional("bio_to")] = DateSelector()
        return self.async_show_form(
            step_id="dates",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input),
            errors=errors,
            description_placeholders={
                "url": SCHEDULE_URL,
                "routes": ", ".join(routes.values()),
                "until": show(min(dates[-1] for dates in known.values())),
                "detail": detail,
            },
        )

    @staticmethod
    def _with_weekly_bio(listed, user_input):
        """KPV lists only the exceptions for bio; the weekly season is given by its two ends."""
        if "bio_from" not in user_input and "bio_to" not in user_input:
            return listed
        try:
            first, last = (date.fromisoformat(user_input[key]) for key in ("bio_from", "bio_to"))
        except KeyError:
            raise ValueError("season", "") from None
        if first.weekday() != last.weekday() or not 0 <= (last - first).days < 366:
            raise ValueError("season", "")
        return merge(weekly(first, last), listed)

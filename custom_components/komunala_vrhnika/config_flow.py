"""First setup, and the settings page: find routes by address or add next year's dates."""

from datetime import date

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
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
from .addresses import find_routes, key, streets
from .dates import merge, parse_dates, show, weekly

SCHEDULE_URL = "https://www.kpv.si/mDejavnosti/rzo/rzoUrnik.html"
GEOCODER_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "ha-komunala-vrhnika (+https://github.com/awjt88/ha-komunala-vrhnika)"
NONE = "none"


def routes_schema(schedule: dict, found: dict[str, list[str]] | None = None) -> vol.Schema:
    """All routes with their streets, or only the ones found for an address."""
    fields = {}
    for kind, routes in schedule.items():
        names = found[kind] if found else []
        if found and not names and kind != "mixed":
            continue  # not collected at this address
        options = [{"value": name, "label": f"{name} – {routes[name]['day']}"} for name in names] or [
            {"value": name, "label": f"{name} – {route['day']}: {route['area']}"}
            for name, route in routes.items()
        ]
        default = names[0] if len(names) == 1 else vol.UNDEFINED
        if kind != "mixed":  # home composting, packaging drop-off points
            options.append({"value": NONE, "label": NONE})
            default = default if names else NONE
        # Home Assistant preselects the first option of a required list. Leave an open choice
        # empty instead; _routes_step insists on an answer.
        field = vol.Optional(kind) if default is vol.UNDEFINED else vol.Required(kind, default=default)
        fields[field] = SelectSelector(
            SelectSelectorConfig(
                options=options, mode=SelectSelectorMode.LIST, translation_key="route"
            )
        )
    return vol.Schema(fields)


class RouteSteps:
    """Steps shared by the first setup and the settings page; both end in _finish."""

    _address = ""
    _found: dict[str, list[str]]

    async def async_step_home(self, user_input=None):
        """Suggest the address of the home location, for the user to check."""
        schedule = await self.hass.async_add_executor_job(load_schedule)
        known = streets(schedule)
        address = await self._async_home_address()
        by_key = {key(name): name for name in known}
        for part in ("village", "road", "hamlet"):
            if street := by_key.get(key(address.get(part, ""))):
                return self._address_form(
                    known, {"street": street, "number": address.get("house_number", "")}
                )
        return self._address_form(known, errors={"base": "home_not_found"})

    async def _async_home_address(self) -> dict[str, str]:
        """Only runs when the user picks it: it sends the home coordinates to OpenStreetMap."""
        try:
            async with async_get_clientsession(self.hass).get(
                GEOCODER_URL,
                params={
                    "lat": str(self.hass.config.latitude),
                    "lon": str(self.hass.config.longitude),
                    "format": "jsonv2",
                    "accept-language": "sl",
                },
                headers={"User-Agent": USER_AGENT},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                response.raise_for_status()
                answer = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError):
            return {}
        address = answer.get("address") if isinstance(answer, dict) else None
        # Other towns have a Tržaška cesta too.
        if not isinstance(address, dict) or address.get("municipality") != "Vrhnika":
            return {}
        return {part: str(value) for part, value in address.items()}

    async def async_step_address(self, user_input=None):
        schedule = await self.hass.async_add_executor_job(load_schedule)
        known = streets(schedule)
        if user_input is None:
            return self._address_form(known)
        typed = key(user_input.get("street", ""))
        street = next((name for name in known if key(name) == typed), None)
        if street is None:
            return self._address_form(known, user_input, {"street": "street"})
        try:
            self._found = find_routes(schedule, street, user_input["number"])
        except ValueError:
            return self._address_form(known, user_input, {"number": "number"})
        self._address = f"{street} {user_input['number'].strip()}"
        return await self.async_step_confirm()

    def _address_form(self, known, values=None, errors=None):
        schema = vol.Schema(
            {
                # custom_value is what makes the list searchable; the step checks the answer.
                vol.Optional("street"): SelectSelector(
                    SelectSelectorConfig(
                        options=known, mode=SelectSelectorMode.DROPDOWN, custom_value=True
                    )
                ),
                vol.Required("number"): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="address",
            data_schema=self.add_suggested_values_to_schema(schema, values),
            errors=errors,
        )

    async def async_step_confirm(self, user_input=None):
        return await self._routes_step("confirm", user_input, found=self._found)

    async def async_step_manual(self, user_input=None):
        return await self._routes_step("manual", user_input, current=self._current_routes())

    async def _routes_step(self, step_id, user_input, found=None, current=None):
        schedule = await self.hass.async_add_executor_job(load_schedule)
        schema = routes_schema(schedule, found)
        errors = {}
        if user_input is not None:
            errors = {str(kind): "route" for kind in schema.schema if str(kind) not in user_input}
            if not errors:
                return self._finish({k: route for k, route in user_input.items() if route != NONE})
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, user_input or current),
            errors=errors,
            description_placeholders={"address": self._address},
        )


class KomunalaVrhnikaConfigFlow(RouteSteps, ConfigFlow, domain=DOMAIN):
    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return KomunalaVrhnikaOptionsFlow()

    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id="user", menu_options=["home", "address", "manual"])

    def _current_routes(self):
        return {}

    def _finish(self, routes):
        return self.async_create_entry(title="Komunala Vrhnika - Odvoz odpadkov", data=routes)


class KomunalaVrhnikaOptionsFlow(RouteSteps, OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(
            step_id="init", menu_options=["dates", "home", "address", "manual"]
        )

    def _current_routes(self):
        return routes_of(self.config_entry)

    def _finish(self, routes):
        # Added dates belong to a route, so they go when that route changes.
        current = self._current_routes()
        added = {
            kind: dates
            for kind, dates in self.config_entry.options.get("added", {}).items()
            if routes.get(kind) == current.get(kind)
        }
        return self.async_create_entry(data={"routes": routes, "added": added})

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

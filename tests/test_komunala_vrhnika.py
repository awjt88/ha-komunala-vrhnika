"""Run: pip install pytest-homeassistant-custom-component && pytest --asyncio-mode=auto"""

import sys
from datetime import date
from pathlib import Path

import pytest
import yaml
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import async_fire_time_changed

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build_schedule import parse  # noqa: E402
from custom_components.komunala_vrhnika import DOMAIN, load_schedule  # noqa: E402
from custom_components.komunala_vrhnika.addresses import find_routes, streets  # noqa: E402
from custom_components.komunala_vrhnika.config_flow import GEOCODER_URL  # noqa: E402
from custom_components.komunala_vrhnika.dates import parse_dates  # noqa: E402
from custom_components.komunala_vrhnika.sensor import BINS  # noqa: E402


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


async def open_step(hass, step):
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert menu["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": step})


async def add(hass, **routes):
    flow = await open_step(hass, "manual")
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], routes)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return done["result"]


async def test_next_dates_roll_over_after_midnight(hass, freezer, hass_client_no_auth):
    await hass.config.async_set_time_zone("Europe/Ljubljana")
    freezer.move_to("2027-01-10 12:00:00+01:00")
    await add(hass, mixed="C", bio="a", packaging="E1e")
    mixed = hass.states.get("sensor.odvoz_mesani_odpadki")
    assert (mixed.state, mixed.attributes["kdaj"]) == ("2027-01-11", "jutri")
    picture = await (await hass_client_no_auth()).get(mixed.attributes["entity_picture"])
    assert (picture.status, picture.content_type) == (200, "image/svg+xml")
    assert "?v=" in mixed.attributes["entity_picture"]  # or browsers keep the old picture after an update
    bio = hass.states.get("sensor.odvoz_bio")
    assert (bio.state, bio.attributes["kdaj"]) == ("2027-01-18", "čez 8 dni")

    for now, expected in [
        ("2027-01-11 23:58:00+01:00", ("2027-01-11", "danes")),  # still today, late evening
        ("2027-01-12 00:01:00+01:00", ("2027-02-09", "čez 28 dni")),
    ]:
        freezer.move_to(now)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        mixed = hass.states.get("sensor.odvoz_mesani_odpadki")
        assert (mixed.state, mixed.attributes["kdaj"]) == expected


async def test_only_chosen_bins_and_unknown_after_last_date(hass, freezer):
    freezer.move_to("2028-06-01 12:00:00+02:00")
    entry = await add(hass, mixed="A")
    assert hass.states.async_entity_ids("sensor") == ["sensor.odvoz_mesani_odpadki"]
    assert hass.states.get("sensor.odvoz_mesani_odpadki").state == "unknown"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_card_is_served_and_loaded(hass, freezer, hass_client_no_auth):
    freezer.move_to("2027-01-01 12:00:00+01:00")
    hass.config.components.add("frontend")
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    await add(hass, mixed="D", bio="b")
    (url,) = hass.data[DATA_EXTRA_MODULE_URL]
    card = await (await hass_client_no_auth()).get(url)
    assert (card.status, card.content_type) == (200, "text/javascript")
    script = await card.text()
    for entity_id in BINS.values():
        assert entity_id in script
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    name = yaml.safe_load(readme.split("```yaml\n")[1].split("```")[0])["type"].removeprefix("custom:")
    assert f'customElements.define("{name}"' in script
    assert hass.states.get("sensor.odvoz_bio").attributes["dni"] == 4


def test_bundled_schedule_has_holiday_shifts():
    schedule = load_schedule()
    bio = schedule["bio"]["a"]["dates"]
    assert "2027-03-30" in bio and "2027-03-29" not in bio  # Easter Monday
    assert "2027-11-02" in bio and "2027-11-01" not in bio
    assert "2027-01-11" not in bio  # fortnightly in winter
    assert {k: len(v) for k, v in schedule.items()} == {"mixed": 11, "bio": 4, "packaging": 7}


def test_parser_handles_pdf_typos_and_rejects_wrong_days():
    pdf = "Urnik odvoza MEŠANIH KOMUNALNIH\nD - ponedeljek\nCesta 6. maja\n{}\n"
    route = parse(pdf.format("2. avg, 30avg, 27.sep"))["mixed"]["D"]
    assert route["area"] == "Cesta 6. maja"
    assert route["dates"] == ["2027-08-02", "2027-08-30", "2027-09-27"]
    with pytest.raises(ValueError, match="is not ponedeljek"):
        parse(pdf.format("3. avg"))
    with pytest.raises(ValueError, match="unexpected gap"):
        parse(pdf.format("2. avg, 27. sep"))


async def settings(hass, entry, step, values):
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    form = await hass.config_entries.options.async_configure(menu["flow_id"], {"next_step_id": step})
    result = await hass.config_entries.options.async_configure(form["flow_id"], values)
    await hass.async_block_till_done()
    return result


def bin_date(hass, name):
    return hass.states.get(f"sensor.odvoz_{name}").state


async def test_settings_add_next_year(hass, freezer):
    freezer.move_to("2028-01-18 12:00:00+01:00")
    entry = await add(hass, mixed="D", bio="b")
    assert bin_date(hass, "mesani_odpadki") == "unknown"  # bundled dates ended on 17 January

    added = {
        "year": 2028,
        "mixed": "14. feb, 13. mar, 2*. nov (četrtek), 2029 15. jan;",
        "bio": "19*. apr (sreda), odvoz na 14 dni: 5. dec, 19. dec",
        "bio_from": "2028-03-14",
        "bio_to": "2028-11-28",
    }
    assert (await settings(hass, entry, "dates", added))["type"] is FlowResultType.CREATE_ENTRY
    for now, mixed, bio in [
        ("2028-01-19", "2028-02-14", "2028-02-01"),  # bundled winter bio dates are kept
        ("2028-03-01", "2028-03-13", "2028-03-14"),
        ("2028-04-17", "2028-11-02", "2028-04-19"),  # holiday shift replaces Tuesday 18 April
        ("2028-04-20", "2028-11-02", "2028-04-25"),
        ("2028-11-29", "2029-01-15", "2028-12-05"),
    ]:
        freezer.move_to(f"{now} 12:00:00+01:00")
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert (bin_date(hass, "mesani_odpadki"), bin_date(hass, "bio")) == (mixed, bio), now

    # The same year again corrects it; an empty bin stays as it was.
    await settings(hass, entry, "dates", {"year": 2028, "mixed": "11. dec"})
    assert (bin_date(hass, "mesani_odpadki"), bin_date(hass, "bio")) == ("2028-12-11", "2028-12-05")


async def test_settings_reject_bad_input(hass, freezer):
    freezer.move_to("2027-01-10 12:00:00+01:00")
    entry = await add(hass, mixed="D", bio="b")
    for values, errors in [
        ({"mixed": "14. feb, 32. mar"}, {"mixed": "unreadable"}),
        ({"bio": "5. dec", "bio_from": "2028-03-14"}, {"bio": "season"}),
        ({"bio_from": "2028-03-14", "bio_to": "2028-11-27"}, {"bio": "season"}),
    ]:
        result = await settings(hass, entry, "dates", {"year": 2028, **values})
        assert (result["type"], result["errors"]) == (FlowResultType.FORM, errors)
    assert not entry.options


async def test_settings_change_routes(hass, freezer):
    freezer.move_to("2027-01-10 12:00:00+01:00")
    entry = await add(hass, mixed="D", bio="b")
    await settings(hass, entry, "dates", {"year": 2028, "mixed": "14. feb", "bio": "14. mar"})
    await settings(hass, entry, "manual", {"mixed": "C", "bio": "b"})
    assert bin_date(hass, "mesani_odpadki") == "2027-01-11"
    assert entry.options["added"] == {"bio": ["2028-03-14"]}
    await settings(hass, entry, "manual", {"mixed": "C"})  # bio bin given up
    assert hass.states.get("sensor.odvoz_bio").state == "unavailable"


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("14. feb, abc", ("unreadable", "abc")),
        ("7. 2.", ("unreadable", "7")),
        ("18. dec, 15. jan", ("order", "15. 1. 2028 (sobota)")),
        ("14. feb, 13. mar, 11. apr", ("weekday", "11. 4. 2028 (torek)")),
        ("2*. nov (torek)", ("weekday", "2. 11. 2028 (četrtek)")),
    ],
)
def test_parse_dates_rejects(text, error):
    with pytest.raises(ValueError) as caught:
        parse_dates(text, 2028)
    assert caught.value.args == error


def test_parse_dates_handles_long_runs_of_spaces():
    """Took minutes, in which Home Assistant stood still."""
    assert parse_dates("14. feb," + " " * 100_000 + "13. mar", 2028) == [date(2028, 2, 14), date(2028, 3, 13)]


def test_parse_dates_reads_both_kpv_formats():
    assert parse_dates("9. avg , 30avg, 2*. \nnov (torek), 2028 24. jan;", 2027) == [
        date(2027, 8, 9), date(2027, 8, 30), date(2027, 11, 2), date(2028, 1, 24),
    ]
    assert parse_dates("9. mar, *7. apr (torek), 4. maj", 2026)[1] == date(2026, 4, 7)


def suggested(form):
    return {
        str(field): (field.description or {}).get("suggested_value")
        for field in form["data_schema"].schema
    }


async def test_setup_from_home_location(hass, aioclient_mock):
    address = {"municipality": "Vrhnika", "town": "Vrhnika", "road": "Tržaška cesta", "house_number": "45"}
    aioclient_mock.get(GEOCODER_URL, json={"address": address})
    form = await open_step(hass, "home")
    assert suggested(form) == {"street": "Tržaška cesta", "number": "45"}
    flow = hass.config_entries.flow
    form = await flow.async_configure(form["flow_id"], suggested(form))
    assert form["step_id"] == "confirm"
    assert form["data_schema"]({}) == {"mixed": "D", "bio": "b", "packaging": "A6e"}
    done = await flow.async_configure(form["flow_id"], {"mixed": "D", "bio": "b", "packaging": "none"})
    assert done["data"] == {"mixed": "D", "bio": "b"}


@pytest.mark.parametrize(
    "response",
    [
        {"json": {"address": {"municipality": "Ljubljana", "road": "Tržaška cesta"}}},
        {"json": {"error": "Unable to geocode"}},
        {"json": []},
        {"json": "text"},
        {"json": {"address": []}},
        {"json": {"address": None}},
        {"json": {"address": {"municipality": "Vrhnika", "village": 5}}},
        {"text": "<html>not json</html>"},
        {"status": 503},
        {"exc": TimeoutError},
    ],
)
async def test_home_location_unusable_falls_back_to_search(hass, aioclient_mock, response):
    aioclient_mock.get(GEOCODER_URL, **response)
    form = await open_step(hass, "home")
    assert (form["step_id"], form["errors"]) == ("address", {"base": "home_not_found"})


async def test_address_search_never_calls_openstreetmap(hass, aioclient_mock):
    form = await open_step(hass, "address")
    flow = hass.config_entries.flow
    form = await flow.async_configure(form["flow_id"], {"street": "Bevke", "number": "12 in pol"})
    assert form["errors"] == {"number": "number"}
    form = await flow.async_configure(form["flow_id"], {"street": "Bevke", "number": "7A"})
    assert form["data_schema"]({})["mixed"] == "L (malo vozilo)"
    assert aioclient_mock.call_count == 0


async def test_open_choices_are_not_preselected(hass):
    """The frontend fills required lists with their first option, so these must be optional."""
    flow = hass.config_entries.flow
    form = await open_step(hass, "manual")
    assert form["data_schema"]({}) == {"bio": "none", "packaging": "none"}
    form = await flow.async_configure(form["flow_id"], {})
    assert form["errors"] == {"mixed": "route"}

    form = await open_step(hass, "address")
    assert form["data_schema"]({"number": "2"}) == {"number": "2"}
    form = await flow.async_configure(form["flow_id"], {"street": "Slovenska cesta", "number": "2"})
    assert form["errors"] == {"street": "street"}
    form = await flow.async_configure(form["flow_id"], {"street": "svabiceva ulica", "number": "2"})
    assert form["description_placeholders"] == {"address": "Švabičeva ulica 2"}

    form = await open_step(hass, "address")
    form = await flow.async_configure(form["flow_id"], {"street": "Sivkina ulica", "number": "2"})
    form = await flow.async_configure(form["flow_id"], {"mixed": "A"})
    assert form["errors"] == {"bio": "route"}  # KPV lists this street on bio routes a and b
    done = await flow.async_configure(form["flow_id"], {"mixed": "A", "bio": "b"})
    assert done["data"] == {"mixed": "A", "bio": "b"}


@pytest.mark.parametrize(
    ("street", "number", "mixed", "bio", "packaging"),
    [
        ("Tržaška cesta", "45a", ["D"], ["b"], ["A6e"]),
        ("Tržaška cesta", "46", ["A"], ["b"], ["A6e"]),
        ("Tržaška cesta", "57", ["A"], ["b"], []),
        ("Robova cesta", "19b", ["D"], ["d"], []),
        ("Robova cesta", "19c", ["H"], ["d"], []),
        ("Robova cesta", "53a", ["H"], ["b"], []),
        ("Betajnova", "3a", ["L (malo vozilo)"], ["b"], ["A6e"]),
        ("Cesta 6. maja", "1", ["D"], ["b"], []),
        ("Sivkina ulica", "2", ["A"], ["a", "b"], []),
        ("Zaplana", "21", ["C"], [], ["C8e"]),
    ],
)
def test_find_routes(street, number, mixed, bio, packaging):
    found = find_routes(load_schedule(), street, number)
    assert found == {"mixed": mixed, "bio": bio, "packaging": packaging}


def test_every_street_can_be_found():
    schedule = load_schedule()
    names = streets(schedule)
    assert len(names) == 114
    # Streets KPV lists only for some bins or house numbers; setup then shows the full list.
    assert [n for n in names if not find_routes(schedule, n, "2")["mixed"]] == [
        "Lavrovec", "Rovte", "Trg Karla Grabeljška",
    ]

"""Run: pip install pytest-homeassistant-custom-component && pytest --asyncio-mode=auto"""

import sys
from pathlib import Path

import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import async_fire_time_changed

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build_schedule import parse  # noqa: E402
from custom_components.komunala_vrhnika import DOMAIN, load_schedule  # noqa: E402


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


async def add(hass, **routes):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert flow["type"] is FlowResultType.FORM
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

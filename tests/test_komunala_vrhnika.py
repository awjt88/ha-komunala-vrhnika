"""Run: pip install pytest-homeassistant-custom-component && pytest --asyncio-mode=auto"""

import sys
from datetime import date
from pathlib import Path

import pytest
import yaml
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.template import Template
from pytest_homeassistant_custom_component.common import async_fire_time_changed

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build_schedule import parse  # noqa: E402
from custom_components.komunala_vrhnika import DOMAIN, load_schedule  # noqa: E402
from custom_components.komunala_vrhnika.dates import parse_dates  # noqa: E402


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


async def test_readme_card(hass, freezer):
    freezer.move_to("2027-01-01 12:00:00+01:00")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    content = yaml.safe_load(readme.split("```yaml\n")[1].split("```")[0])["content"]
    assert "Ni podatkov" in Template(content, hass).async_render()
    await add(hass, mixed="D", bio="b")
    card = Template(content, hass).async_render()
    assert "Ni podatkov" not in card
    assert card.index("bio.svg") < card.index("mixed.svg")  # soonest first
    assert "tor, 5. 1." in card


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
    await settings(hass, entry, "routes", {"mixed": "C", "bio": "b"})
    assert bin_date(hass, "mesani_odpadki") == "2027-01-11"
    assert entry.options["added"] == {"bio": ["2028-03-14"]}
    await settings(hass, entry, "routes", {"mixed": "C"})  # bio bin given up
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


def test_parse_dates_reads_both_kpv_formats():
    assert parse_dates("9. avg , 30avg, 2*. \nnov (torek), 2028 24. jan;", 2027) == [
        date(2027, 8, 9), date(2027, 8, 30), date(2027, 11, 2), date(2028, 1, 24),
    ]
    assert parse_dates("9. mar, *7. apr (torek), 4. maj", 2026)[1] == date(2026, 4, 7)

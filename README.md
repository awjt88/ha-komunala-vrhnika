# Komunala Vrhnika - Odvoz odpadkov

Home Assistant integration.

Shows when the mixed (black), bio (green) and packaging (yellow) bins are collected in the
municipality of Vrhnika, Slovenia. Dates come from the
[2027 schedule](https://www.kpv.si/mDejavnosti/rzo/rzoUrnik.html) of Komunalno podjetje Vrhnika,
including holiday shifts. Unofficial, not affiliated with KPV.
Address lookup by home location: © OpenStreetMap contributors.

![Card with a countdown bar per bin, in a dark and a light theme](card.png)

## Install

1. Find the integration:
   - **Home Assistant 2026.11 or newer:** open **Settings → Marketplace** and search for **Komunala Vrhnika**.
   - **Older, with HACS:** open **HACS** and search for **Komunala Vrhnika**.
2. Open **Komunala Vrhnika - Odvoz odpadkov**, install it and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Komunala Vrhnika - Odvoz odpadkov**, then choose how to find your routes:
   - **Use my home location** looks up the address of your Home Assistant home. This sends its coordinates to
     [OpenStreetMap](https://operations.osmfoundation.org/policies/nominatim/), once, and only if you pick it.
   - **Search for my address**: type your street or village and enter the house number. Nothing is sent anywhere.
   - **Pick routes from the full list**, if KPV does not list your address clearly.

## Settings

**Settings → Devices & services → Komunala Vrhnika - Odvoz odpadkov → gear icon**:

- **Change your address or routes**, with the same three choices as above.
- **Add dates for a new year**: when KPV publishes the new schedule, paste the dates of your route for each
  bin, e.g. `24. jan, 21. feb, 2*. nov (torek), 2029 22. jan`. Wrong weekdays, impossible dates and dates out
  of order are refused. For bio, KPV lists only the exceptions, so also set the first and last *weekly*
  collection. If the PDF does not let you copy the text, type the dates.

## Updates

New versions appear under **Settings → Updates**. Install them there and restart Home Assistant.

## Card

Dashboard → Edit → **Add card**, search for **Odvoz odpadkov**. Or in YAML:

```yaml
type: custom:komunala-vrhnika-card
```

Each bar has 14 segments, unless you change that, and fills by one a day: empty means two weeks or more, full means the bin is
collected today. From the day before, the bar changes color: time to put the bin out. The next bin
to go out is always first. KPV publishes only the day, not the hour.

In the card settings (the pencil on the card):

- **Kateri zabojniki**: tick the bins you want on the card. With none ticked, it shows all.
- **Kdaj se pokaže**, for each bin: **Vedno** shows it all the time, the other choices only from that many days before its
  collection. When no bin is close enough, the whole card disappears. While you edit the dashboard, hidden bins are faded.
- **Barva zabojnika**, for each bin: green, brown, black, grey, yellow, blue, red or orange, to match the bin you have at home.
- **Prikaz odštevanja**: dashes, dots or one continuous bar.
- **Velikost ikone**: size of the bin pictures, at most a quarter of the card's width.
- **Število pik ali črtic**: 14 by default. One is one day, so the continuous bar covers the same number of days.

In YAML:

```yaml
type: custom:komunala-vrhnika-card
bins: [mixed, bio]  # leave out to show all
mixed: 3            # show from 3 days before the collection
bio: always         # show all the time, same as leaving it out
bio_color: brown    # green, brown, black, grey, yellow, blue, red or orange; also mixed_color and packaging_color
style: dots         # dashes (default), dots or bar
icon_size: 48       # 24 to 96, default 36
count: 10           # 3 to 31, default 14
```

The card takes all colors from your theme. To change only the bars, set these in the theme:

```yaml
odvoz-bar-color: "#4caf50"   # default: primary-color
odvoz-soon-color: "#ff5722"  # default: warning-color
```

If the card shows no bins, step 3 above is not done yet. If it is not in the list, restart Home Assistant and
reload the page.

## Sensors

`sensor.odvoz_mesani_odpadki`, `sensor.odvoz_bio` and `sensor.odvoz_embalaza` hold the next collection
date. Their `kdaj` attribute is `danes`, `jutri` or `čez N dni`, and `dni` is the number of days. A reminder the evening before:

```yaml
triggers:
  - trigger: time
    at: "19:00:00"
conditions:
  - condition: state
    entity_id: sensor.odvoz_bio
    attribute: kdaj
    state: jutri
actions:
  - action: notify.notify
    data:
      message: Jutri odvažajo bio odpadke.
```

## New year

Everyone can add the new dates on the settings page (above). Without them the sensors become `unknown` after
their last date (January to March 2028).

To bundle a new year for all users, update the constants at the top of `scripts/build_schedule.py`, run it on
the new PDF, run the tests and raise `version` in `manifest.json`.

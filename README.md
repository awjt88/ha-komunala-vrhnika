# Komunala Vrhnika - Odvoz odpadkov

Home Assistant integration.

Shows when the mixed (black), bio (brown) and packaging (yellow) bins are collected in the
municipality of Vrhnika, Slovenia. Dates come from the
[2027 schedule](https://www.kpv.si/mDejavnosti/rzo/rzoUrnik.html) of Komunalno podjetje Vrhnika,
including holiday shifts. Unofficial, not affiliated with KPV.
Address lookup by home location: © OpenStreetMap contributors.

![Card with a countdown bar per bin, in a dark and a light theme](card.png)

## Install

1. Add this repository:
   - **Home Assistant 2026.11 or newer:** **Settings → Marketplace → Add from link**, enter
     `https://github.com/awjt88/ha-komunala-vrhnika` and select **Add**. It asks you to connect GitHub the first time.
   - **Older, with HACS:** HACS → ⋮ → **Custom repositories**, add the same address, type **Integration**.
2. Open **Komunala Vrhnika - Odvoz odpadkov** in the list, install it and restart Home Assistant.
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

Each bar has 14 segments and closes by one segment a day: empty means two weeks or more, full means the bin is
collected today. From the day before, the bar changes color: time to put the bin out. The next bin
to go out is always first. KPV publishes only the day, not the hour.

In the card settings, tick the bins you want on the card; with none ticked, it shows all. To see a bin only when
its collection is close, enter the number of days for that bin. A bin without a number is always shown; when no
bin is close enough, the whole card disappears. While you edit the dashboard, hidden bins are faded. In YAML:

```yaml
type: custom:komunala-vrhnika-card
bins: [mixed, bio]  # leave out to show all
mixed: 3      # show from 3 days before the collection
bio: 1        # show from the day before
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

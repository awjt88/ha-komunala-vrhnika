# Komunala Vrhnika for Home Assistant

Shows when the mixed (black), bio (brown) and packaging (yellow) bins are collected in the
municipality of Vrhnika, Slovenia. Dates come from the
[2027 schedule](https://www.kpv.si/mDejavnosti/rzo/rzoUrnik.html) of Komunalno podjetje Vrhnika,
including holiday shifts. Unofficial, not affiliated with KPV.

![Card with three bins](card.png)

## Install

1. Add this repository:
   - **Home Assistant 2026.11 or newer:** **Settings → Marketplace → Add from link**, enter
     `https://github.com/awjt88/ha-komunala-vrhnika` and select **Add**. It asks you to connect GitHub the first time.
   - **Older, with HACS:** HACS → ⋮ → **Custom repositories**, add the same address, type **Integration**.
2. Open **Komunala Vrhnika** in the list, install it and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Komunala Vrhnika**, then pick the route with your street for each bin.

To change a route later, delete the integration entry and add it again.

## Card

Dashboard → Edit → **Add card → Manual**, and paste:

```yaml
type: markdown
title: Odvoz odpadkov
content: |
  {% set bins = expand('sensor.odvoz_mesani_odpadki', 'sensor.odvoz_bio', 'sensor.odvoz_embalaza')
     | selectattr('entity_id', 'has_value') | sort(attribute='state') | list %}
  <table width="100%"><tr>
  {% for bin in bins %}{% set d = as_datetime(bin.state) %}
  <td align="center"><img src="{{ bin.attributes.entity_picture }}" width="100"><br>
  <b>{{ bin.attributes.kdaj }}</b><br>
  {{ ['pon', 'tor', 'sre', 'čet', 'pet', 'sob', 'ned'][d.weekday()] }}, {{ d.day }}. {{ d.month }}.</td>
  {% endfor %}
  </tr></table>
```

The next bin to go out is always first. KPV publishes only the day, not the hour.

## Sensors

`sensor.odvoz_mesani_odpadki`, `sensor.odvoz_bio` and `sensor.odvoz_embalaza` hold the next collection
date. Their `kdaj` attribute is `danes`, `jutri` or `čez N dni`, so a reminder the evening before is:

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

The schedule is bundled, so it needs a new release every year. Update the constants at the top of
`scripts/build_schedule.py`, run it on the new PDF, run the tests, and raise `version` in `manifest.json`.
Without an update the sensors become `unknown` after their last date (January to March 2028).

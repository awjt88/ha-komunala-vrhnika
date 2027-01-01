// Dashboard card: one row per bin with a bar that fills up day by day until collection.
const BINS = {
  mixed: { entity: "sensor.odvoz_mesani_odpadki", label: "Mešani odpadki", color: "black" },
  bio: { entity: "sensor.odvoz_bio", label: "Bio odpadki", color: "green" },
  packaging: { entity: "sensor.odvoz_embalaza", label: "Embalaža", color: "yellow" },
};
// Shades of the bin: shadow, body, lit edge, highlight. The pictures are drawn in the shades of the bin's own color.
export const COLORS = {
  green: { label: "Zelena", shades: ["#1b4a24", "#2f7d3b", "#3a9048", "#7fc08a"] },
  brown: { label: "Rjava", shades: ["#4a2a12", "#744520", "#875428", "#b98352"] },
  black: { label: "Črna", shades: ["#222325", "#3b3c3f", "#4b4c50", "#77797e"] },
  grey: { label: "Siva", shades: ["#55585d", "#85898f", "#989ca2", "#c3c6ca"] },
  yellow: { label: "Rumena", shades: ["#b98600", "#eab308", "#f5c528", "#ffe58a"] },
  blue: { label: "Modra", shades: ["#12386b", "#1f5fa8", "#2b71bf", "#7fb0e4"] },
  red: { label: "Rdeča", shades: ["#6e1414", "#b3261e", "#c93a31", "#ea8a83"] },
  orange: { label: "Oranžna", shades: ["#9a4700", "#e06c00", "#f08224", "#ffbd80"] },
};
const STYLES = { dashes: "Črtice", dots: "Pike", bar: "Neprekinjena črta" };
const NUMBERS = {
  icon_size: { label: "Velikost ikone", min: 24, max: 96, default: 36, unit: "px" },
  count: { label: "Število pik ali črtic", min: 3, max: 31, default: 14 },
};
const ALWAYS = "always";
// A new card starts with these, because an empty dropdown in the card settings says nothing.
const STUB = {
  style: "dashes",
  ...Object.fromEntries(Object.entries(BINS).flatMap(([kind, { color }]) => [[kind, ALWAYS], [`${kind}_color`, color]])),
};
const options = (choices) => Object.entries(choices).map(([value, { label }]) => ({ value, label }));

// Only theme variables, so the card follows any theme.
const STYLE = `
  ha-card { container-type: inline-size; box-sizing: border-box; height: 100%; padding: 12px; display: flex; flex-direction: column;
    justify-content: space-evenly; gap: 14px; color: var(--primary-text-color); }
  /* A big icon may take a quarter of the card at most, so the names stay readable in a narrow one. */
  .bin { display: grid; grid-template-columns: min(var(--icon, 36px), 25cqi) 1fr auto; grid-template-rows: 1fr auto auto 1fr; column-gap: 12px; align-items: center; }
  img { grid-row: 1 / -1; width: min(var(--icon, 36px), 25cqi); aspect-ratio: 3 / 4; object-fit: contain; }
  img:not([src]) { visibility: hidden; } /* no empty frame while a picture loads */
  .name, .when { grid-row: 2; align-self: baseline; font-size: 14px; font-weight: 500; line-height: 20px; }
  .when { white-space: nowrap; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .date { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); margin-inline-start: 6px; }
  .bar { grid-area: 3 / 2 / auto / -1; display: flex; gap: 3px; margin-top: 13px; }
  .bar i { flex: 1; height: 8px; border-radius: 4px;
    background: color-mix(in srgb, var(--primary-text-color) 14%, transparent); }
  .bar i.on { background: var(--odvoz-bar-color, var(--primary-color)); }
  .dots .bar { justify-content: space-between; }
  .dots .bar i { flex: 0 1 8px; height: auto; aspect-ratio: 1; border-radius: 50%; }
  .solid .bar { gap: 0; border-radius: 4px; overflow: hidden; }
  .solid .bar i { border-radius: 0; }
  .soon .bar i.on { background: var(--odvoz-soon-color, var(--warning-color)); }
  .soon .when span:first-child { font-weight: 700; }
  .off { opacity: 0.4; }
  .empty { line-height: 20px; }
  @container (max-width: 280px) {
    .bin { grid-template-columns: min(var(--icon, 24px), 25cqi) 1fr auto; column-gap: 8px; }
    img { width: min(var(--icon, 24px), 25cqi); }
    .name, .when { font-size: 12px; line-height: 16px; }
    .date { display: none; }
    .bar { gap: 2px; margin-top: 8px; }
    .bar i { height: 6px; }
  }
`;

// Home Assistant replaces customElements and HTMLElement while it starts; a card defined before that is lost.
await customElements.whenDefined("home-assistant");

class KomunalaVrhnikaCard extends HTMLElement {
  static getConfigForm() {
    return {
      schema: [
        {
          name: "bins",
          selector: {
            select: {
              multiple: true,
              mode: "list",
              options: options(BINS),
            },
          },
        },
        ...Object.keys(BINS).flatMap((kind) => [
          {
            name: kind,
            selector: {
              select: {
                mode: "dropdown",
                options: [
                  { value: ALWAYS, label: "Vedno" },
                  { value: 0, label: "Na dan odvoza" },
                  ...Array.from({ length: 14 }, (_, i) => ({ value: i + 1, label: `${i + 1} ${i ? "dni" : "dan"} prej` })),
                ],
              },
            },
          },
          { name: `${kind}_color`, selector: { select: { mode: "dropdown", options: options(COLORS) } } },
        ]),
        {
          name: "style",
          selector: {
            select: { mode: "dropdown", options: Object.entries(STYLES).map(([value, label]) => ({ value, label })) },
          },
        },
        ...Object.entries(NUMBERS).map(([name, { min, max, default: preset, unit }]) => ({
          name,
          default: preset,
          selector: { number: { min, max, mode: "slider", unit_of_measurement: unit } },
        })),
      ],
      computeLabel: ({ name }) =>
        ({ bins: "Kateri zabojniki", style: "Prikaz odštevanja" })[name] ??
        NUMBERS[name]?.label ??
        (BINS[name] ? `${BINS[name].label}: kdaj se pokaže` : `${colored(name).label}: barva zabojnika`),
      computeHelper: ({ name }) =>
        ({ bins: "Nič izbrano = vsi", style: "Prazno = črtice", icon_size: "", count: "Ena na dan: 14 pokaže zadnjih 14 dni pred odvozom" })[
          name
        ] ?? (BINS[name] ? "Prazno = vedno" : `Prazno = ${COLORS[colored(name).color].label.toLowerCase()}`),
    };
  }

  static getStubConfig() {
    return STUB;
  }

  setConfig(config) {
    const picked = config.bins ?? [];
    if (!Array.isArray(picked) || picked.some((kind) => !Object.hasOwn(BINS, kind))) {
      throw new Error(`bins: dovoljeno je ${Object.keys(BINS).join(", ")}`);
    }
    for (const kind of Object.keys(BINS)) {
      const days = config[kind] ?? ALWAYS;
      if (days !== ALWAYS && (!Number.isInteger(days) || days < 0)) {
        throw new Error(`${kind}: vpišite celo število dni ali ${ALWAYS}`);
      }
      if (!Object.hasOwn(COLORS, config[`${kind}_color`] ?? BINS[kind].color)) {
        throw new Error(`${kind}_color: dovoljeno je ${Object.keys(COLORS).join(", ")}`);
      }
    }
    if (!Object.hasOwn(STYLES, config.style ?? "dashes")) {
      throw new Error(`style: dovoljeno je ${Object.keys(STYLES).join(", ")}`);
    }
    this._config = { ...config };
    for (const [name, { label, min, max }] of Object.entries(NUMBERS)) {
      const number = config[name] ?? undefined;
      if (number === undefined) continue;
      if (!Number.isFinite(number)) throw new Error(`${label} (${name}): vpišite število od ${min} do ${max}`);
      // The settings form lets a typed number out of range be saved, so use the nearest allowed one.
      this._config[name] = Math.min(max, Math.max(min, Math.round(number)));
    }
    this._render();
  }

  // Home Assistant sets this while the dashboard is being edited.
  set preview(preview) {
    this._preview = preview;
    this._render();
  }

  set hass(hass) {
    const states = Object.values(BINS).map(({ entity }) => hass.states[entity]);
    if (this._states?.every((state, i) => state === states[i])) return;
    this._states = states;
    this._render();
  }

  _render() {
    if (!this._states || !this._config) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" }).innerHTML = `<style>${STYLE}</style><ha-card></ha-card>`;
    }
    const bins = upcoming(this._states, this._config);
    const shown = this._preview ? bins : bins.filter((bin) => bin.due);
    const card = this.shadowRoot.querySelector("ha-card");
    card.style.setProperty("--icon", this._config.icon_size ? `${this._config.icon_size}px` : "");
    card.replaceChildren(...(bins.length ? shown.map((bin) => row(bin, this._config)) : [empty(this._states.some(Boolean))]));

    const hidden = bins.length > 0 && !shown.length;
    if (hidden !== this.hidden) {
      this.hidden = hidden;
      this.dispatchEvent(new Event("card-visibility-changed")); // gives the free space to the other cards
    }
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }
}

/** Picked bins (none picked = all) with a known date, soonest first; due = close enough to show, by the days in the card settings. */
export function upcoming(states, config) {
  return Object.keys(BINS)
    .map((kind, i) => ({ kind, state: states[i], within: Number.isInteger(config[kind]) ? config[kind] : Infinity }))
    .filter(({ kind }) => !config.bins?.length || config.bins.includes(kind))
    .filter(({ state }) => state?.attributes.dni !== undefined)
    .map(({ kind, state, within }) => ({ kind, state, due: state.attributes.dni <= within }))
    .sort((a, b) => a.state.attributes.dni - b.state.attributes.dni);
}

/** The bar: one segment a day, or for the continuous bar one filled and one empty part. */
export function segments(dni, { style, count }) {
  const days = count ?? NUMBERS.count.default;
  const left = Math.min(days, dni);
  if (style === "bar") return `<i class="on" style="flex: ${days - left}"></i><i style="flex: ${left}"></i>`;
  return '<i class="on"></i>'.repeat(days - left) + "<i></i>".repeat(left);
}

const colored = (name) => BINS[name.replace("_color", "")];

/** The picture in another color: the shades of one color replaced by those of the other. */
export function recolor(svg, from, to) {
  return svg.replace(/#[0-9a-f]{6}/g, (shade) => COLORS[to].shades[COLORS[from].shades.indexOf(shade)] ?? shade);
}

const pictures = {}; // recolored ones, so a redraw does not flicker

async function paint(img, kind, color, fallback) {
  const key = `${kind} ${color}`;
  if (!pictures[key]) {
    try {
      // The version from the address of this file, so an update never recolors an old cached picture.
      const response = await fetch(`/komunala_vrhnika/${kind}.svg${new URL(import.meta.url).search}`);
      if (!response.ok) throw new Error(response.status);
      pictures[key] = `data:image/svg+xml,${encodeURIComponent(recolor(await response.text(), BINS[kind].color, color))}`;
    } catch {
      img.src = fallback;
      return;
    }
  }
  img.src = pictures[key];
}

function row({ kind, state: { state, attributes }, due }, config) {
  const { dni, kdaj, entity_picture } = attributes;
  const bin = document.createElement("div");
  const look = { dots: "dots", bar: "solid" }[config.style] ?? "";
  bin.className = `bin ${look} ${dni <= 1 ? "soon" : ""} ${due ? "" : "off"}`;
  bin.innerHTML = `<img alt=""><div class="name"></div><div class="when"><span></span><span class="date"></span></div>
    <div class="bar" aria-hidden="true">${segments(dni, config)}</div>`;
  const color = config[`${kind}_color`];
  if (color) paint(bin.querySelector("img"), kind, color, entity_picture);
  else bin.querySelector("img").src = entity_picture;
  bin.querySelector(".name").textContent = BINS[kind].label; // not friendly_name: that one is English when Home Assistant is
  bin.querySelector(".when span").textContent = kdaj;
  bin.querySelector(".date").textContent = new Date(`${state}T00:00`).toLocaleDateString("sl-SI", {
    weekday: "short",
    day: "numeric",
    month: "numeric",
  });
  return bin;
}

function empty(installed) {
  const text = document.createElement("div");
  text.className = "empty";
  text.textContent = installed
    ? "Za izbrane zabojnike ni datumov odvoza. Izberite druge v nastavitvah kartice ali preverite svojo ulico v nastavitvah integracije."
    : "Ni podatkov. Dodajte integracijo Komunala Vrhnika - Odvoz odpadkov v Nastavitve → Naprave in storitve in izberite svojo ulico.";
  return text;
}

customElements.define("komunala-vrhnika-card", KomunalaVrhnikaCard);
(window.customCards ??= []).push({
  type: "komunala-vrhnika-card",
  name: "Odvoz odpadkov",
  description: "Komunala Vrhnika: kdaj je naslednji odvoz",
  preview: true,
  // Offers the card under "By entity" in the add-card dialog: for the bins and for the update entity, the one a search for "vrhnika" finds.
  getEntitySuggestion: (hass, entityId) =>
    Object.values(BINS).some(({ entity }) => entity === entityId) ||
    hass.states[entityId]?.attributes.release_url?.includes("/ha-komunala-vrhnika")
      ? { config: { type: "custom:komunala-vrhnika-card", ...STUB } }
      : null,
});

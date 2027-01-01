// Dashboard card: one row per bin with a bar that closes by one segment a day until collection.
const BINS = {
  mixed: { entity: "sensor.odvoz_mesani_odpadki", label: "Mešani odpadki" },
  bio: { entity: "sensor.odvoz_bio", label: "Bio odpadki" },
  packaging: { entity: "sensor.odvoz_embalaza", label: "Embalaža" },
};
const DAYS = 14;

// Only theme variables, so the card follows any theme.
const STYLE = `
  ha-card { container-type: inline-size; box-sizing: border-box; height: 100%; padding: 12px; display: flex; flex-direction: column;
    justify-content: space-evenly; gap: 14px; color: var(--primary-text-color); }
  .bin { display: grid; grid-template-columns: 36px 1fr auto; column-gap: 12px; align-items: center; }
  img { grid-row: span 2; width: 36px; height: 48px; object-fit: contain; }
  .name, .when { font-size: 14px; font-weight: 500; line-height: 20px; }
  .when { white-space: nowrap; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .date { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); margin-inline-start: 6px; }
  .bar { grid-column: 2 / -1; display: flex; gap: 3px; margin-top: 6px; }
  .bar i { flex: 1; height: 8px; border-radius: 4px;
    background: color-mix(in srgb, var(--primary-text-color) 14%, transparent); }
  .bar i.on { background: var(--odvoz-bar-color, var(--primary-color)); }
  .soon .bar i.on { background: var(--odvoz-soon-color, var(--warning-color)); }
  .soon .when span:first-child { font-weight: 700; }
  .off { opacity: 0.4; }
  .empty { line-height: 20px; }
  @container (max-width: 280px) {
    .bin { grid-template-columns: 24px 1fr auto; column-gap: 8px; }
    img { width: 24px; height: 32px; }
    .name, .when { font-size: 12px; line-height: 16px; }
    .date { display: none; }
    .bar { gap: 2px; }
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
              options: Object.entries(BINS).map(([value, { label }]) => ({ value, label })),
            },
          },
        },
        ...Object.keys(BINS).map((kind) => ({
          name: kind,
          selector: { number: { min: 0, max: 60, mode: "box", unit_of_measurement: "dni" } },
        })),
      ],
      computeLabel: ({ name }) =>
        name === "bins" ? "Kateri zabojniki" : `${BINS[name].label}: pokaži, ko je do odvoza največ`,
      computeHelper: ({ name }) => (name === "bins" ? "Nič izbrano = vsi" : "Prazno = vedno vidno"),
    };
  }

  setConfig(config) {
    const picked = config.bins ?? [];
    if (!Array.isArray(picked) || picked.some((kind) => !Object.hasOwn(BINS, kind))) {
      throw new Error(`bins: dovoljeno je ${Object.keys(BINS).join(", ")}`);
    }
    for (const kind of Object.keys(BINS)) {
      const days = config[kind] ?? 0;
      if (!Number.isInteger(days) || days < 0) throw new Error(`${kind}: vpišite celo število dni`);
    }
    this._config = config;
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
    this.shadowRoot.querySelector("ha-card").replaceChildren(...(bins.length ? shown.map(row) : [empty()]));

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
    .map((kind, i) => ({ kind, state: states[i], within: config[kind] ?? Infinity }))
    .filter(({ kind }) => !config.bins?.length || config.bins.includes(kind))
    .filter(({ state }) => state?.attributes.dni !== undefined)
    .map(({ state, within }) => ({ state, due: state.attributes.dni <= within }))
    .sort((a, b) => a.state.attributes.dni - b.state.attributes.dni);
}

function row({ state: { state, attributes }, due }) {
  const { dni, kdaj, friendly_name, entity_picture } = attributes;
  const bin = document.createElement("div");
  bin.className = `bin ${dni <= 1 ? "soon" : ""} ${due ? "" : "off"}`;
  bin.innerHTML = `<img alt=""><div class="name"></div><div class="when"><span></span><span class="date"></span></div>
    <div class="bar" aria-hidden="true">${'<i class="on"></i>'.repeat(Math.max(0, DAYS - dni))}${"<i></i>".repeat(Math.min(DAYS, dni))}</div>`;
  bin.querySelector("img").src = entity_picture;
  bin.querySelector(".name").textContent = friendly_name;
  bin.querySelector(".when span").textContent = kdaj;
  bin.querySelector(".date").textContent = new Date(`${state}T00:00`).toLocaleDateString("sl-SI", {
    weekday: "short",
    day: "numeric",
    month: "numeric",
  });
  return bin;
}

function empty() {
  const text = document.createElement("div");
  text.className = "empty";
  text.textContent =
    "Ni podatkov. Dodajte integracijo Komunala Vrhnika - Odvoz odpadkov v Nastavitve → Naprave in storitve in izberite svojo ulico.";
  return text;
}

customElements.define("komunala-vrhnika-card", KomunalaVrhnikaCard);
(window.customCards ??= []).push({
  type: "komunala-vrhnika-card",
  name: "Odvoz odpadkov",
  description: "Komunala Vrhnika: kdaj je naslednji odvoz",
  preview: true,
});

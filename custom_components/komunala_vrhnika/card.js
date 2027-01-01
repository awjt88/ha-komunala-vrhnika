// Dashboard card: one row per bin with a bar that closes by one segment a day until collection.
const BINS = ["sensor.odvoz_mesani_odpadki", "sensor.odvoz_bio", "sensor.odvoz_embalaza"];
const DAYS = 14;

// Only theme variables, so the card follows any theme.
const STYLE = `
  ha-card { box-sizing: border-box; height: 100%; padding: 12px; display: flex; flex-direction: column;
    justify-content: space-evenly; gap: 14px; color: var(--primary-text-color); }
  .bin { display: grid; grid-template-columns: 36px 1fr auto; column-gap: 12px; align-items: center; }
  img { grid-row: span 2; width: 36px; height: 48px; object-fit: contain; }
  .name, .when { font-size: 14px; font-weight: 500; line-height: 20px; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .date { font-size: 12px; font-weight: 400; color: var(--secondary-text-color); margin-inline-start: 6px; }
  .bar { grid-column: 2 / -1; display: flex; gap: 3px; margin-top: 6px; }
  .bar i { flex: 1; height: 8px; border-radius: 4px;
    background: color-mix(in srgb, var(--primary-text-color) 14%, transparent); }
  .bar i.on { background: var(--odvoz-bar-color, var(--primary-color)); }
  .soon .bar i.on { background: var(--odvoz-soon-color, var(--warning-color)); }
  .soon .when { color: var(--odvoz-soon-color, var(--warning-color)); }
  .empty { line-height: 20px; }
`;

class KomunalaVrhnikaCard extends HTMLElement {
  setConfig() {}

  set hass(hass) {
    const states = BINS.map((id) => hass.states[id]);
    if (this._states?.every((state, i) => state === states[i])) return;
    this._states = states;

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" }).innerHTML = `<style>${STYLE}</style><ha-card></ha-card>`;
    }
    const bins = states
      .filter((state) => state?.attributes.dni !== undefined)
      .sort((a, b) => a.attributes.dni - b.attributes.dni);
    this.shadowRoot.querySelector("ha-card").replaceChildren(...(bins.length ? bins.map(row) : [empty()]));
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }
}

function row({ state, attributes: { dni, kdaj, friendly_name, entity_picture } }) {
  const bin = document.createElement("div");
  bin.className = dni <= 1 ? "bin soon" : "bin";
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
    "Ni podatkov. Dodajte integracijo Komunala Vrhnika v Nastavitve → Naprave in storitve in izberite svojo ulico.";
  return text;
}

customElements.define("komunala-vrhnika-card", KomunalaVrhnikaCard);
(window.customCards ??= []).push({
  type: "komunala-vrhnika-card",
  name: "Odvoz odpadkov",
  description: "Komunala Vrhnika: kdaj je naslednji odvoz",
  preview: true,
});

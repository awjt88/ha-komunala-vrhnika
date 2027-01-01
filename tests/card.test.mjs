// Run: node --test tests/card.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

globalThis.window = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { whenDefined: async () => {}, define: (_, card) => (globalThis.Card = card) };
const { COLORS, recolor, segments, upcoming } = await import("../custom_components/komunala_vrhnika/card.js");

const bin = (dni) => ({ attributes: { dni } });
const due = (config, ...states) => upcoming(states, config).map((b) => [b.state.attributes.dni, b.due]);

test("a bin is due from the chosen number of days, always without one", () => {
  assert.deepEqual(due({ mixed: 3, bio: 1 }, bin(4), bin(1), bin(30)), [[1, true], [4, false], [30, true]]);
  assert.deepEqual(due({ mixed: 3, bio: 0, packaging: null }, bin(3), bin(0), bin(9)), [[0, true], [3, true], [9, true]]);
  assert.deepEqual(due({ mixed: "always", bio: 1 }, bin(30), bin(2)), [[2, false], [30, true]]);
});

test("bins without a date are left out", () => {
  assert.deepEqual(due({}, undefined, { attributes: {} }, bin(2)), [[2, true]]);
});

test("only picked bins are shown, all when none is picked", () => {
  assert.deepEqual(due({ bins: ["packaging", "mixed"], mixed: 3 }, bin(4), bin(1), bin(2)), [[2, true], [4, false]]);
  for (const bins of [[], null]) assert.equal(due({ bins }, bin(4), bin(1), bin(2)).length, 3);
});

test("an unknown bin is refused", () => {
  for (const bins of ["bio", ["glass"]]) assert.throws(() => new Card().setConfig({ bins }), /bins/);
});

test("a wrong number is refused, because it would hide the bin for good", () => {
  for (const days of ["3 dni", -1, 1.5]) assert.throws(() => new Card().setConfig({ bio: days }), /bio/);
});

test("an unknown style, icon size or count is refused", () => {
  for (const config of [{ style: "stars" }, { icon_size: "36px" }, { count: "many" }]) {
    assert.throws(() => new Card().setConfig(config), new RegExp(Object.keys(config)[0]));
  }
  new Card().setConfig({ style: "dots", icon_size: 96, count: 31, bio: 0, ...Card.getStubConfig() });
});

test("a number out of range is brought to the nearest allowed one, without changing the saved config", () => {
  const card = new Card();
  const config = Object.freeze({ icon_size: 200, count: 0 });
  card.setConfig(config);
  assert.deepEqual([card._config.icon_size, card._config.count], [96, 3]);
  card.setConfig({ icon_size: 48.6, count: null });
  assert.deepEqual([card._config.icon_size, card._config.count], [49, null]);
});

test("the bar has one segment a day, and one filled part when continuous", () => {
  const counted = (dni, config) => [segments(dni, config).match(/"on"/g)?.length ?? 0, segments(dni, config).match(/<i/g).length];
  assert.deepEqual(counted(4, {}), [10, 14]);
  assert.deepEqual(counted(0, { count: 7 }), [7, 7]);
  assert.deepEqual(counted(30, { style: "dots", count: 7 }), [0, 7]);
  assert.match(segments(3, { style: "bar", count: 10 }), /"on" style="flex: 7".*flex: 3/);
});

test("the card is offered for its bins and its update entity only", () => {
  const states = {
    "update.a": { attributes: { release_url: "https://github.com/awjt88/ha-komunala-vrhnika/releases/v1" } },
    "update.b": { attributes: { release_url: null } },
  };
  const offered = (id) => window.customCards[0].getEntitySuggestion({ states }, id) !== null;
  assert.deepEqual(["sensor.odvoz_bio", "update.a", "update.b", "sensor.other"].map(offered), [true, true, false, false]);
});

test("every picture can be recolored, without touching the sticker and the wheel", () => {
  for (const [kind, own] of [["mixed", "black"], ["bio", "green"], ["packaging", "yellow"]]) {
    const svg = readFileSync(new URL(`../custom_components/komunala_vrhnika/images/${kind}.svg`, import.meta.url), "utf8");
    for (const shade of COLORS[own].shades) assert.ok(svg.includes(shade), `${kind} ${shade}`);
    const wheel = (text) => text.match(/<g transform="translate\(548 708\)">[^]*?<\/g>/)[0];
    for (const color of Object.keys(COLORS)) {
      const painted = recolor(svg, own, color);
      for (const shade of COLORS[color].shades) assert.ok(painted.includes(shade), `${kind} ${color} ${shade}`);
      assert.equal(wheel(painted), wheel(svg));
    }
  }
});

test("an unknown color is refused", () => {
  for (const bio_color of ["pink", "toString", 3]) assert.throws(() => new Card().setConfig({ bio_color }), /bio_color/);
  new Card().setConfig({ bio_color: "brown", mixed_color: null });
});

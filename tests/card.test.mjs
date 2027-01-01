// Run: node --test tests/card.test.mjs
import assert from "node:assert/strict";
import test from "node:test";

globalThis.window = {};
globalThis.HTMLElement = class {};
globalThis.customElements = { whenDefined: async () => {}, define: (_, card) => (globalThis.Card = card) };
const { upcoming } = await import("../custom_components/komunala_vrhnika/card.js");

const bin = (dni) => ({ attributes: { dni } });
const due = (config, ...states) => upcoming(states, config).map((b) => [b.state.attributes.dni, b.due]);

test("a bin is due from the chosen number of days, always without one", () => {
  assert.deepEqual(due({ mixed: 3, bio: 1 }, bin(4), bin(1), bin(30)), [[1, true], [4, false], [30, true]]);
  assert.deepEqual(due({ mixed: 3, bio: 0, packaging: null }, bin(3), bin(0), bin(9)), [[0, true], [3, true], [9, true]]);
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

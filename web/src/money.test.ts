import { formatCents } from "./money.ts";
import assert from "node:assert/strict";
import { test } from "node:test";

test("zero", () => {
  assert.equal(formatCents(0), "$0.00");
  assert.equal(formatCents(0, { signed: true }), "$0.00");
});

test("a negative amount", () => {
  assert.equal(formatCents(-60000), "-$600.00");
  assert.equal(formatCents(-5), "-$0.05");
  assert.equal(formatCents(-60000, { signed: true }), "-$600.00");
});

test("an amount over a million dollars", () => {
  assert.equal(formatCents(123456789), "$1,234,567.89");
  assert.equal(formatCents(100000001, { signed: true }), "+$1,000,000.01");
  assert.equal(formatCents(-123456789012), "-$1,234,567,890.12");
});

test("anything that is not whole cents throws", () => {
  assert.throws(() => formatCents(0.5));
  assert.throws(() => formatCents(Number.NaN));
  assert.throws(() => formatCents(2 ** 53));
});

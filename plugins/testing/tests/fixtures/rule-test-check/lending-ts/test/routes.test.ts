import { test } from "node:test";
import assert from "node:assert/strict";
import { MemoryStore } from "../src/domain/store.ts";
import { handle } from "../src/http/routes.ts";

test("POST /reservations/:id/cancel refuses another member's reservation", () => {
  const store = new MemoryStore();
  store.reservationRows.push({ id: "r2", bookId: "b2", memberId: "m2", availableAt: null });
  const res = handle(store, { method: "POST", path: "/reservations/r2/cancel", actor: { id: "m1", role: "member" } });
  assert.equal(res.status, 403);
  assert.equal(store.reservations().length, 1);
});

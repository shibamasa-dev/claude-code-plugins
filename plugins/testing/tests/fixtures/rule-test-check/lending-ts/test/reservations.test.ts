import { test } from "node:test";
import assert from "node:assert/strict";
import { MemoryStore } from "../src/domain/store.ts";
import { cancelReservation, holdUntil } from "../src/domain/reservations.ts";

function storeWithTwoReservations() {
  const store = new MemoryStore();
  store.reservationRows.push(
    { id: "r1", bookId: "b1", memberId: "m1", availableAt: null },
    { id: "r2", bookId: "b2", memberId: "m2", availableAt: null },
  );
  return store;
}

test("a member cancels their own reservation", () => {
  const store = storeWithTwoReservations();
  cancelReservation(store, { id: "m1", role: "member" }, "r1");
  assert.deepEqual(store.reservations().map((r) => r.id), ["r2"]);
});

test("a member cannot cancel someone else's reservation", () => {
  const store = storeWithTwoReservations();
  assert.throws(() => cancelReservation(store, { id: "m1", role: "member" }, "r2"), { code: "FORBIDDEN" });
  assert.deepEqual(store.reservations().map((r) => r.id), ["r1", "r2"]);
});

test("a reservation is held for 3 days once the book is back", () => {
  const until = holdUntil({ id: "r1", bookId: "b1", memberId: "m1", availableAt: "2026-05-01T10:00:00.000Z" });
  assert.equal(until?.toISOString(), "2026-05-04T10:00:00.000Z");
});

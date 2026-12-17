import { test } from "node:test";
import assert from "node:assert/strict";
import { MemoryStore } from "../src/domain/store.ts";
import { canDeleteMember, deleteMember, publicProfile } from "../src/domain/members.ts";
import { borrow } from "../src/domain/loans.ts";
import { FakeStore } from "./fake-store.ts";

const ada = { id: "m1", name: "Ada", email: "ada@example.com", phone: "555-0101", role: "member" as const };
const lin = { id: "l1", name: "Lin", email: "lin@example.com", phone: "555-0199", role: "librarian" as const };

test("only a librarian may delete members", () => {
  assert.equal(canDeleteMember({ id: "l1", role: "librarian" }), true);
  assert.equal(canDeleteMember({ id: "m1", role: "member" }), false);
});

test("a member cannot delete a member account", () => {
  const store = new MemoryStore();
  store.members.set(ada.id, ada);
  assert.throws(() => deleteMember(store, { id: "m1", role: "member" }, "m1"), { code: "FORBIDDEN" });
  assert.ok(store.getMember("m1"));
});

test("deleting a member deletes their reservations", () => {
  const store = new FakeStore();
  deleteMember(store, { id: lin.id, role: "librarian" }, "m1");
  assert.ok(store.calls.includes("deleteReservationsOf"));
  assert.ok(store.calls.includes("deleteMember"));
});

test("deleting a member removes their loans", () => {
  const store = new MemoryStore();
  store.members.set(ada.id, ada);
  borrow(store, "m1", "b1", new Date("2026-05-01T10:00:00Z"));
  deleteMember(store, { id: lin.id, role: "librarian" }, "m1");
  assert.equal(store.loans().filter((l) => l.memberId === "m1").length, 0);
});

test("public profile shows the name", () => {
  const profile = publicProfile(ada);
  assert.equal(profile.name, "Ada");
});

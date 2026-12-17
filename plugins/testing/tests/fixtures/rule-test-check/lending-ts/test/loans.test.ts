import { test } from "node:test";
import assert from "node:assert/strict";
import { MemoryStore } from "../src/domain/store.ts";
import { borrow, listLoans, returnBook } from "../src/domain/loans.ts";

const may1 = new Date("2026-05-01T10:00:00Z");

test("a fourth loan is refused", () => {
  const store = new MemoryStore();
  borrow(store, "m1", "b1", may1);
  borrow(store, "m1", "b2", may1);
  borrow(store, "m1", "b3", may1);
  assert.throws(() => borrow(store, "m1", "b4", may1), { code: "LIMIT_REACHED" });
});

test("a book on loan cannot be lent again", () => {
  const store = new MemoryStore();
  borrow(store, "m1", "b1", may1);
  assert.throws(() => borrow(store, "m2", "b1", may1), { code: "ALREADY_ON_LOAN" });
});

test("returning a book closes the loan and records the date", () => {
  const store = new MemoryStore();
  const loan = borrow(store, "m1", "b1", may1);
  returnBook(store, loan.id, new Date("2026-05-10T09:00:00Z"));
  assert.equal(store.loans()[0].returnedAt, "2026-05-10T09:00:00.000Z");
  borrow(store, "m2", "b1", new Date("2026-05-11T09:00:00Z"));
});

test("a member with an overdue loan cannot borrow another book", () => {
  const store = new MemoryStore();
  borrow(store, "m1", "b1", may1);
  assert.throws(() => borrow(store, "m1", "b2", new Date("2026-06-30T10:00:00Z")), { code: "OVERDUE" });
});

test("listLoans returns the member's loans", () => {
  const store = new MemoryStore();
  borrow(store, "m1", "b1", may1);
  borrow(store, "m1", "b2", may1);
  assert.deepEqual(listLoans(store, "m1").map((l) => l.bookId), ["b1", "b2"]);
});

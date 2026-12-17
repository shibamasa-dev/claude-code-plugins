import { DomainError } from "./types.ts";
import type { Loan } from "./types.ts";
import type { Store } from "./store.ts";
import { LOAN_DAYS, LOAN_LIMIT } from "./limits.ts";

const DAY = 24 * 60 * 60 * 1000;

export function openLoansOf(store: Store, memberId: string): Loan[] {
  return store.loans().filter((l) => l.memberId === memberId && l.returnedAt === null);
}

export function hasOverdue(store: Store, memberId: string, now: Date): boolean {
  return openLoansOf(store, memberId).some((l) => new Date(l.dueAt) < now);
}

export function borrow(store: Store, memberId: string, bookId: string, now: Date): Loan {
  if (store.loans().some((l) => l.bookId === bookId && l.returnedAt === null)) {
    throw new DomainError("ALREADY_ON_LOAN");
  }
  const open = openLoansOf(store, memberId);
  if (open.length >= LOAN_LIMIT) throw new DomainError("LIMIT_REACHED");
  if (hasOverdue(store, memberId, now) && open.length >= 1) throw new DomainError("OVERDUE");
  const loan: Loan = {
    id: `loan-${store.loans().length + 1}`,
    bookId,
    memberId,
    borrowedAt: now.toISOString(),
    dueAt: new Date(now.getTime() + LOAN_DAYS * DAY).toISOString(),
    returnedAt: null,
  };
  store.addLoan(loan);
  return loan;
}

export function returnBook(store: Store, loanId: string, now: Date): void {
  store.closeLoan(loanId, now.toISOString());
}

export function listLoans(store: Store, memberId: string): Loan[] {
  return store.loans().filter((l) => l.memberId === memberId);
}

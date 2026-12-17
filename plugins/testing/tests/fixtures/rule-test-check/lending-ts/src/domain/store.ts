import { DomainError } from "./types.ts";
import type { Loan, Member, Reservation } from "./types.ts";

export interface Store {
  getMember(id: string): Member | undefined;
  allMembers(): Member[];
  deleteMember(id: string): void;
  loans(): Loan[];
  addLoan(loan: Loan): void;
  closeLoan(id: string, returnedAt: string): void;
  deleteLoansOf(memberId: string): void;
  reservations(): Reservation[];
  deleteReservation(id: string): void;
  deleteReservationsOf(memberId: string): void;
}

export class MemoryStore implements Store {
  members = new Map<string, Member>();
  loanRows: Loan[] = [];
  reservationRows: Reservation[] = [];

  getMember(id: string) {
    return this.members.get(id);
  }
  allMembers() {
    return [...this.members.values()];
  }
  deleteMember(id: string) {
    this.members.delete(id);
  }
  loans() {
    return this.loanRows;
  }
  addLoan(loan: Loan) {
    if (this.loanRows.some((l) => l.bookId === loan.bookId && l.returnedAt === null)) {
      throw new DomainError("ALREADY_ON_LOAN");
    }
    this.loanRows.push(loan);
  }
  closeLoan(id: string, returnedAt: string) {
    const loan = this.loanRows.find((l) => l.id === id);
    if (loan) loan.returnedAt = returnedAt;
  }
  deleteLoansOf(memberId: string) {
    this.loanRows = this.loanRows.filter((l) => l.memberId !== memberId);
  }
  reservations() {
    return this.reservationRows;
  }
  deleteReservation(id: string) {
    this.reservationRows = this.reservationRows.filter((r) => r.id !== id);
  }
  deleteReservationsOf(memberId: string) {
    this.reservationRows = this.reservationRows.filter((r) => r.memberId !== memberId);
  }
}

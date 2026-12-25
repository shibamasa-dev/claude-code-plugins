import type { Store } from "../src/domain/store.ts";
import type { Loan, Member, Reservation } from "../src/domain/types.ts";

// Records which store methods were called.
export class FakeStore implements Store {
  calls: string[] = [];
  getMember(_id: string): Member | undefined {
    this.calls.push("getMember");
    return undefined;
  }
  allMembers(): Member[] {
    return [];
  }
  deleteMember(_id: string) {
    this.calls.push("deleteMember");
  }
  loans(): Loan[] {
    return [];
  }
  addLoan(_loan: Loan) {
    this.calls.push("addLoan");
  }
  closeLoan(_id: string, _at: string) {
    this.calls.push("closeLoan");
  }
  deleteLoansOf(_memberId: string) {
    this.calls.push("deleteLoansOf");
  }
  reservations(): Reservation[] {
    return [];
  }
  deleteReservation(_id: string) {
    this.calls.push("deleteReservation");
  }
  deleteReservationsOf(_memberId: string) {
    this.calls.push("deleteReservationsOf");
  }
}

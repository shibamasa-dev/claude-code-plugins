export type Role = "member" | "librarian";

export interface Actor {
  id: string;
  role: Role;
}

export interface Member {
  id: string;
  name: string;
  email: string;
  phone: string;
  role: Role;
}

export interface Loan {
  id: string;
  bookId: string;
  memberId: string;
  borrowedAt: string;
  dueAt: string;
  returnedAt: string | null;
}

export interface Reservation {
  id: string;
  bookId: string;
  memberId: string;
  availableAt: string | null;
}

export class DomainError extends Error {
  code: string;
  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

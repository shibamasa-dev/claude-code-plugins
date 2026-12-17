import { DomainError } from "./types.ts";
import type { Actor, Member } from "./types.ts";
import type { Store } from "./store.ts";

export function canDeleteMember(actor: Actor): boolean {
  return actor.role === "librarian";
}

export function deleteMember(store: Store, actor: Actor, memberId: string): void {
  if (!canDeleteMember(actor)) throw new DomainError("FORBIDDEN");
  store.deleteReservationsOf(memberId);
  store.deleteLoansOf(memberId);
  store.deleteMember(memberId);
}

export function publicProfile(member: Member) {
  return { name: member.name };
}

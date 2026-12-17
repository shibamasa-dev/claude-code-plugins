import { DomainError } from "./types.ts";
import type { Actor, Reservation } from "./types.ts";
import type { Store } from "./store.ts";
import { RESERVATION_HOLD_DAYS } from "./limits.ts";

const DAY = 24 * 60 * 60 * 1000;

export function cancelReservation(store: Store, actor: Actor, reservationId: string): void {
  const reservation = store.reservations().find((r) => r.id === reservationId);
  if (!reservation) throw new DomainError("NOT_FOUND");
  if (reservation.memberId !== actor.id) throw new DomainError("FORBIDDEN");
  store.deleteReservation(reservationId);
}

export function holdUntil(reservation: Reservation): Date | null {
  if (!reservation.availableAt) return null;
  return new Date(new Date(reservation.availableAt).getTime() + RESERVATION_HOLD_DAYS * DAY);
}

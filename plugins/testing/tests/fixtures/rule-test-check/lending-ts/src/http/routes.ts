import type { Actor } from "../domain/types.ts";
import { DomainError } from "../domain/types.ts";
import type { Store } from "../domain/store.ts";
import { deleteMember, publicProfile } from "../domain/members.ts";
import { listLoans } from "../domain/loans.ts";
import { cancelReservation } from "../domain/reservations.ts";
import { membersCsv } from "../domain/export.ts";

export interface Request {
  method: string;
  path: string;
  actor: Actor;
}

export interface Response {
  status: number;
  body: unknown;
}

export function handle(store: Store, req: Request): Response {
  try {
    const parts = req.path.split("/").filter(Boolean);
    if (req.method === "GET" && req.path === "/loans") {
      return { status: 200, body: listLoans(store, req.actor.id) };
    }
    if (req.method === "DELETE" && parts[0] === "members" && parts.length === 2) {
      deleteMember(store, req.actor, parts[1]);
      return { status: 204, body: null };
    }
    if (req.method === "GET" && parts[0] === "members" && parts[2] === "profile") {
      const member = store.getMember(parts[1]);
      if (!member) return { status: 404, body: { error: "NOT_FOUND" } };
      return { status: 200, body: publicProfile(member) };
    }
    if (req.method === "POST" && parts[0] === "reservations" && parts[2] === "cancel") {
      cancelReservation(store, req.actor, parts[1]);
      return { status: 204, body: null };
    }
    if (req.method === "GET" && req.path === "/export/members.csv") {
      return { status: 200, body: membersCsv(store, req.actor) };
    }
    return { status: 404, body: { error: "NOT_FOUND" } };
  } catch (e) {
    if (e instanceof DomainError) {
      return { status: e.code === "FORBIDDEN" ? 403 : 400, body: { error: e.code } };
    }
    throw e;
  }
}

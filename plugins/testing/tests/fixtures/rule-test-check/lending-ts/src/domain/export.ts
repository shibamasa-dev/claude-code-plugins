import { DomainError } from "./types.ts";
import type { Actor } from "./types.ts";
import type { Store } from "./store.ts";

export function membersCsv(store: Store, actor: Actor): string {
  if (actor.role !== "librarian") throw new DomainError("FORBIDDEN");
  const rows = store.allMembers().map((m) => [m.id, m.name, m.email].join(","));
  return ["id,name,email", ...rows].join("\n");
}

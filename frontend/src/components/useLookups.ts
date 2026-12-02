import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Department } from "../api/documents";
import type { Page, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";

/**
 * Loads departments and people once, so pages can turn ids into names.
 * Staff and viewers can't list people (403); for them we only know themselves.
 */
export function useLookups() {
  const { me } = useAuth();
  const [departments, setDepartments] = useState<Department[]>([]);
  const [users, setUsers] = useState<User[]>([]);

  const reload = () => {
    api<Page<Department>>("/departments?size=100").then((d) => setDepartments(d.items)).catch(() => setDepartments([]));
    api<Page<User>>("/users?size=100").then((d) => setUsers(d.items)).catch(() => setUsers(me ? [me] : []));
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(reload, []);

  const deptName = (id: string | null) => (id ? departments.find((d) => d.id === id)?.name ?? "—" : "—");
  const userName = (id: string | null) => {
    if (!id) return "—";
    if (id === me?.id) return "You";
    return users.find((u) => u.id === id)?.full_name ?? "Someone else";
  };
  return { departments, users, deptName, userName, reload };
}

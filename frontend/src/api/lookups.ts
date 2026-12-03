// Departments and the people directory: used to show names instead of ids, and in pickers.
import { useQuery } from "@tanstack/react-query";
import type { Department, DirectoryEntry, Page } from "@/types";
import { api } from "./client";

export function useDepartments() {
  return useQuery({
    queryKey: ["departments"],
    queryFn: async () => (await api.get<Page<Department>>("/departments", { params: { size: 100 } })).data.items,
    staleTime: 5 * 60_000,
  });
}

/** Everyone in the organization (any role may read this — names, roles and departments only). */
export function useDirectory() {
  return useQuery({
    queryKey: ["directory"],
    queryFn: async () => (await api.get<Page<DirectoryEntry>>("/users/directory", { params: { size: 100 } })).data.items,
    staleTime: 5 * 60_000,
  });
}

/** Helpers to turn ids into names. */
export function useNames() {
  const { data: departments = [] } = useDepartments();
  const { data: people = [] } = useDirectory();
  return {
    departments,
    people,
    deptName: (id: string | null | undefined) => (id ? (departments.find((d) => d.id === id)?.name ?? "—") : "—"),
    personName: (id: string | null | undefined) => (id ? (people.find((p) => p.id === id)?.full_name ?? "—") : "—"),
  };
}

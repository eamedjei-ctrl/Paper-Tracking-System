/*
 * Dashboard data, from the backend's /dashboard/* endpoints.
 * Admins and owners see the whole organization; staff and viewers see their own department
 * (the backend decides — we just show what it returns).
 *
 * These endpoints don't publish typed responses in openapi.json yet, so the shapes below are
 * written from the real responses. Keep them in sync with backend/app/services/dashboard.py.
 */
import { useQuery } from "@tanstack/react-query";
import type { AuditEntry, DocStatus, Movement, Page } from "@/types";
import { api } from "./client";

export interface DashboardSummary {
  total: number;
  by_status: Record<DocStatus, number>;
  overdue: number;
  pending_acknowledgements: number;
  created_this_week: number;
  created_this_month: number;
}

export interface DepartmentStats {
  department_id: string | null;
  department_name: string;
  held: number;
  overdue: number;
  avg_processing: string | null;
  avg_time_to_acknowledge: string | null;
}

export interface Trends {
  period_days: number;
  total_created: number;
  total_completed: number;
  days: { date: string; created: number; completed: number }[];
}

export interface Bottlenecks {
  longest_held: {
    document_id: string;
    tracking_number: string;
    title: string;
    status: DocStatus;
    holder_name: string | null;
    department_name: string | null;
    held_since: string;
    held_seconds: number;
    held_for: string;
    is_overdue: boolean;
  }[];
  slowest_acknowledging_departments: { department_id: string; department_name: string; avg_time_to_acknowledge: string | null }[];
}

export interface BriefDoc {
  id: string;
  tracking_number: string;
  title: string;
  status: DocStatus;
  due_date: string | null;
  is_overdue: boolean;
}

export interface MyDesk {
  holding: number;
  pending_for_me: number;
  my_overdue: number;
  holding_items: BriefDoc[];
  pending_items: BriefDoc[];
  overdue_items: BriefDoc[];
}

const get = async <T,>(path: string, params?: object) => (await api.get<T>(path, { params })).data;

export const useDashboardSummary = () => useQuery({ queryKey: ["dashboard", "summary"], queryFn: () => get<DashboardSummary>("/dashboard/summary") });
export const useMyDesk = () => useQuery({ queryKey: ["dashboard", "my"], queryFn: () => get<MyDesk>("/dashboard/my") });
export const useByDepartment = () => useQuery({ queryKey: ["dashboard", "by-department"], queryFn: () => get<DepartmentStats[]>("/dashboard/by-department") });
export const useTrends = () => useQuery({ queryKey: ["dashboard", "trends"], queryFn: () => get<Trends>("/dashboard/trends", { period: "30d" }) });
export const useBottlenecks = (enabled: boolean) =>
  useQuery({ queryKey: ["dashboard", "bottlenecks"], queryFn: () => get<Bottlenecks>("/dashboard/bottlenecks"), enabled });
/** Last 20 actions (admins and owners only). */
export const useRecentActivity = (enabled: boolean) =>
  useQuery({ queryKey: ["dashboard", "recent-activity"], queryFn: () => get<AuditEntry[]>("/dashboard/recent-activity"), enabled });

/** Transfers waiting for me to confirm (Inbox badge). Refreshes every minute. */
export function usePendingForMeCount() {
  return useQuery({
    queryKey: ["dashboard", "pending-count"],
    queryFn: async () => (await get<Page<Movement>>("/movements/pending", { size: 1 })).total,
    refetchInterval: 60_000,
  });
}

// The summary cards must open the documents list with the right filter.
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { renderPage, signInAs } from "@/test/utils";
import DashboardPage from "./DashboardPage";

vi.mock("@/api/dashboard", () => {
  const ok = (data: unknown) => () => ({ data, isLoading: false, error: null });
  return {
    useDashboardSummary: ok({ total: 9, by_status: { received: 3, in_review: 2, approved: 1, rejected: 1, archived: 2 }, overdue: 4, pending_acknowledgements: 0 }),
    useMyDesk: ok({ holding: 0, pending_for_me: 2, my_overdue: 0, holding_items: [], pending_items: [], overdue_items: [] }),
    useTrends: ok(undefined),
    useByDepartment: ok([]),
    useBottlenecks: ok(undefined),
    useRecentActivity: ok([]),
  };
});

describe("Dashboard summary cards", () => {
  it("link to the matching filtered documents list", () => {
    signInAs("staff");
    renderPage(<DashboardPage />, { path: "/dashboard" });
    expect(screen.getByRole("link", { name: /Received\s*3/ })).toHaveAttribute("href", "/documents?status=received");
    expect(screen.getByRole("link", { name: /In review\s*2/ })).toHaveAttribute("href", "/documents?status=in_review");
    expect(screen.getByRole("link", { name: /Overdue\s*4/ })).toHaveAttribute("href", "/documents?overdue=true");
    expect(screen.getByRole("link", { name: /Pending for me\s*2/ })).toHaveAttribute("href", "/inbox");
  });
});

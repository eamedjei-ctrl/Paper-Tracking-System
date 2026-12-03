// Documents list: filters live in the URL (so they survive a reload), and viewers can't create.
import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderPage, signInAs } from "@/test/utils";
import DocumentsPage from "./DocumentsPage";

const useDocuments = vi.fn();
vi.mock("@/api/documents", () => ({
  useDocuments: (params: unknown) => useDocuments(params),
  useDocumentTypes: () => ({ data: ["Letter"] }),
}));
vi.mock("@/api/lookups", () => ({
  useNames: () => ({ departments: [], people: [], deptName: () => "Registry", personName: () => "Kofi" }),
}));

const doc = {
  id: "d1", tracking_number: "KIDO-2026-0001", title: "Budget memo", status: "received", priority: "high",
  current_holder_id: "u", current_department_id: "x", due_date: "2026-11-01", is_overdue: true,
  pending_movement_id: null, updated_at: "2026-12-01T10:00:00Z",
};

beforeEach(() => {
  useDocuments.mockReset();
  useDocuments.mockReturnValue({ data: { items: [doc], total: 1, page: 1, size: 25 }, isLoading: false, isFetching: false, error: null });
});

const lastParams = () => useDocuments.mock.calls.at(-1)![0];

describe("Documents list", () => {
  it("reads filters from the URL (so they survive a reload) and sends them to the API", () => {
    signInAs("staff");
    renderPage(<DocumentsPage />, { path: "/documents", url: "/documents?status=received&status=approved&overdue=true&sort=due_date&page=2" });
    expect(lastParams()).toMatchObject({ status: ["received", "approved"], overdue: true, sort: "due_date", page: 2 });
    expect(screen.getByRole("button", { name: "Remove filter Overdue only" })).toBeInTheDocument();
  });

  it("updates the URL when a filter chip is removed or the sort changes", () => {
    signInAs("staff");
    renderPage(<DocumentsPage />, { path: "/documents", url: "/documents?status=received&overdue=true&page=3" });
    fireEvent.click(screen.getByRole("button", { name: "Remove filter Overdue only" }));
    expect(screen.getByTestId("location").textContent).toBe("/documents?status=received");
    fireEvent.change(screen.getByLabelText("Sort"), { target: { value: "-priority" } });
    expect(screen.getByTestId("location").textContent).toBe("/documents?status=received&sort=-priority");
    expect(lastParams()).toMatchObject({ status: ["received"], sort: "-priority", page: 1 });
  });

  it("shows rows with status and an Overdue badge", () => {
    signInAs("staff");
    renderPage(<DocumentsPage />, { path: "/documents" });
    expect(screen.getAllByText("KIDO-2026-0001").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Overdue").length).toBeGreaterThan(0);
  });

  it("hides New document from viewers but shows it to staff", () => {
    signInAs("viewer");
    const { unmount } = renderPage(<DocumentsPage />, { path: "/documents" });
    expect(screen.queryByRole("link", { name: /New document/ })).not.toBeInTheDocument();
    unmount();
    signInAs("staff");
    renderPage(<DocumentsPage />, { path: "/documents" });
    expect(screen.getByRole("link", { name: /New document/ })).toBeInTheDocument();
  });
});

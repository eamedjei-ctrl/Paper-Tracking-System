// New document form: validation messages, then the success screen with the tracking number.
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { renderPage, signInAs } from "@/test/utils";
import NewDocumentPage from "./NewDocumentPage";

const mutate = vi.fn();
vi.mock("@/api/documents", () => ({
  useCreateDocument: () => ({ mutate, isPending: false, error: null }),
  useUploadAttachment: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useDocumentTypes: () => ({ data: [] }),
}));
vi.mock("@/api/lookups", () => ({ useDepartments: () => ({ data: [{ id: "dep1", name: "Registry" }] }) }));

describe("New document form", () => {
  it("asks for a title before sending anything", async () => {
    signInAs("staff");
    renderPage(<NewDocumentPage />, { path: "/documents/new" });
    fireEvent.click(screen.getByRole("button", { name: /Register document/ }));
    expect(await screen.findByText(/Give the document a title/)).toBeInTheDocument();
    expect(mutate).not.toHaveBeenCalled();
  });

  it("sends the form and shows the big tracking number", async () => {
    signInAs("staff");
    mutate.mockImplementation((_body, opts) => opts.onSuccess({ id: "d1", tracking_number: "KIDO-2026-0007", title: "Budget memo" }));
    renderPage(<NewDocumentPage />, { path: "/documents/new" });
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Budget memo" } });
    fireEvent.change(screen.getByLabelText("Priority"), { target: { value: "urgent" } });
    fireEvent.click(screen.getByRole("button", { name: /Register document/ }));
    await waitFor(() => expect(screen.getByTestId("tracking-number")).toHaveTextContent("KIDO-2026-0007"));
    expect(mutate.mock.calls[0][0]).toMatchObject({ title: "Budget memo", priority: "urgent", is_confidential: false, due_date: null });
    expect(screen.getByRole("button", { name: /Print QR label/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Transfer now/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Go to document/ })).toHaveAttribute("href", "/documents/d1");
  });
});

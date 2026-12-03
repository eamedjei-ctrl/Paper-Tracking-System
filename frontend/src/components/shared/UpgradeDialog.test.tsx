// A 402 PLAN_LIMIT_REACHED answer from the backend opens the "Upgrade your plan" dialog.
import { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { api } from "@/api/client";
import { renderPage, signInAs } from "@/test/utils";
import { UpgradeDialog } from "./UpgradeDialog";

describe("402 handling", () => {
  it("opens the upgrade dialog with the backend's message and details", async () => {
    signInAs("staff");
    api.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
      const res = {
        status: 402, statusText: "", headers: {}, config,
        data: { error: { code: "PLAN_LIMIT_REACHED", message: "Your plan allows 100 documents a month.", details: { limit: 100, used: 100 } } },
      };
      throw new AxiosError("fail", "402", config, null, res);
    };
    renderPage(<UpgradeDialog />);
    await expect(api.post("/documents", {})).rejects.toMatchObject({ status: 402 });
    expect(await screen.findByText("Upgrade your plan")).toBeInTheDocument();
    expect(screen.getByText("Your plan allows 100 documents a month.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "See plans" })).toBeInTheDocument();
  });
});

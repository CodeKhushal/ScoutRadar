import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../api/client";
import { MonitorsPage } from "../pages/MonitorsPage";
import type { Monitor } from "../types/api";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    activeWorkspace: {
      id: "ws-1",
      name: "Core API",
      slug: "core-api",
      owner_id: "u-1",
      role: "OWNER",
      created_at: "2026-12-25T00:00:00Z",
      updated_at: "2026-12-25T00:00:00Z",
    },
  }),
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      listMonitors: vi.fn(),
      createMonitor: vi.fn(),
      updateMonitor: vi.fn(),
      pauseMonitor: vi.fn(),
      resumeMonitor: vi.fn(),
      deleteMonitor: vi.fn(),
    },
  };
});

const sampleMonitor: Monitor = {
  id: "mon-1",
  workspace_id: "ws-1",
  name: "Payment API",
  description: null,
  target_url: "https://payments.example.com/health",
  http_method: "GET",
  check_interval_seconds: 60,
  timeout_seconds: 10,
  expected_status_codes: [200],
  failure_threshold: 3,
  recovery_threshold: 2,
  consecutive_failures: 0,
  consecutive_successes: 4,
  is_active: true,
  last_status: "HEALTHY",
  last_checked_at: "2026-12-25T18:00:00Z",
  next_check_at: "2026-12-25T18:01:00Z",
  created_at: "2026-12-25T17:00:00Z",
  updated_at: "2026-12-25T18:00:00Z",
};

describe("MonitorsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders monitors and pauses an active monitor", async () => {
    vi.mocked(api.listMonitors).mockResolvedValue({
      items: [sampleMonitor],
      total: 1,
      page: 1,
      page_size: 15,
    });
    vi.mocked(api.pauseMonitor).mockResolvedValue({ ...sampleMonitor, is_active: false });

    render(
      <MemoryRouter>
        <MonitorsPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Payment API")).toBeInTheDocument();
    expect(screen.getByText("Healthy")).toBeInTheDocument();

    await userEvent.click(screen.getByLabelText("Pause Payment API"));
    await waitFor(() => {
      expect(api.pauseMonitor).toHaveBeenCalledWith("mon-1");
    });
  });

  it("opens modal and creates a new monitor", async () => {
    vi.mocked(api.listMonitors).mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 15,
    });
    vi.mocked(api.createMonitor).mockResolvedValue(sampleMonitor);

    render(
      <MemoryRouter>
        <MonitorsPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText("No monitors found")).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: /Add monitor/i })[0]);

    await userEvent.type(screen.getByLabelText("Name"), "Auth API");
    await userEvent.type(screen.getByLabelText("Target URL"), "https://auth.example.com/ready");
    await userEvent.click(screen.getByRole("button", { name: "Create monitor" }));

    await waitFor(() => {
      expect(api.createMonitor).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Auth API",
          target_url: "https://auth.example.com/ready",
          http_method: "GET",
          expected_status_codes: [200],
        }),
      );
    });
  });
});

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../api/client";
import { IncidentDetailPage } from "../pages/IncidentDetailPage";
import type { IncidentDetail } from "../types/api";

const mockRefreshUnread = vi.fn();

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    activeWorkspace: { id: "ws-1", name: "Core", slug: "core", owner_id: "u-1", role: "OWNER" },
    refreshUnreadCount: mockRefreshUnread,
  }),
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      getIncident: vi.fn(),
      getMonitor: vi.fn(),
      acknowledgeIncident: vi.fn(),
      resolveIncident: vi.fn(),
      listAIProviders: vi.fn().mockResolvedValue({
        default_provider: "mock",
        embedding_provider: "local",
        providers: [
          {
            name: "mock",
            label: "Mock (Offline Demo)",
            default_model: "scoutradar-mock-v1",
            configured: true,
            supports_embeddings: false,
            is_default: true,
          },
        ],
      }),
      listInvestigations: vi.fn().mockResolvedValue([]),
      runInvestigation: vi.fn(),
    },
  };
});

const openIncident: IncidentDetail = {
  id: "inc-1",
  workspace_id: "ws-1",
  monitor_id: "mon-1",
  title: "Billing API is failing health checks",
  description: "Detected 3 consecutive failed checks.",
  severity: "HIGH",
  status: "OPEN",
  started_at: "2026-12-25T17:50:00Z",
  acknowledged_at: null,
  acknowledged_by: null,
  resolved_at: null,
  resolved_by: null,
  last_error_type: "UnexpectedStatus",
  last_error_message: "Expected status in [200], received 500",
  created_at: "2026-12-25T17:50:00Z",
  updated_at: "2026-12-25T17:50:00Z",
  events: [
    {
      id: "ev-1",
      incident_id: "inc-1",
      event_type: "CREATED",
      description: "Detected 3 consecutive failed checks.",
      metadata: {},
      created_at: "2026-12-25T17:50:00Z",
    },
  ],
};

describe("IncidentDetailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("acknowledges and resolves an incident", async () => {
    vi.mocked(api.getIncident).mockResolvedValue(openIncident);
    vi.mocked(api.getMonitor).mockResolvedValue({
      id: "mon-1",
      workspace_id: "ws-1",
      name: "Billing API",
      description: null,
      target_url: "https://billing.example.com/health",
      http_method: "GET",
      check_interval_seconds: 60,
      timeout_seconds: 10,
      expected_status_codes: [200],
      failure_threshold: 3,
      recovery_threshold: 2,
      consecutive_failures: 3,
      consecutive_successes: 0,
      is_active: true,
      last_status: "UNHEALTHY",
      last_checked_at: "2026-12-25T17:50:00Z",
      next_check_at: "2026-12-25T17:51:00Z",
      created_at: "2026-12-25T17:00:00Z",
      updated_at: "2026-12-25T17:50:00Z",
    });
    vi.mocked(api.acknowledgeIncident).mockResolvedValue({
      ...openIncident,
      status: "ACKNOWLEDGED",
      events: [
        ...openIncident.events,
        {
          id: "ev-2",
          incident_id: "inc-1",
          event_type: "ACKNOWLEDGED",
          description: "Incident acknowledged by user.",
          metadata: {},
          created_at: "2026-12-25T17:51:00Z",
        },
      ],
    });
    vi.mocked(api.resolveIncident).mockResolvedValue({
      ...openIncident,
      status: "RESOLVED",
      resolved_at: "2026-12-25T17:55:00Z",
      events: [
        ...openIncident.events,
        {
          id: "ev-3",
          incident_id: "inc-1",
          event_type: "RESOLVED",
          description: "Incident manually resolved by user.",
          metadata: {},
          created_at: "2026-12-25T17:55:00Z",
        },
      ],
    });

    render(
      <MemoryRouter initialEntries={["/incidents/inc-1"]}>
        <Routes>
          <Route path="/incidents/:id" element={<IncidentDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Billing API is failing health checks")).toBeInTheDocument();
    expect(screen.getByText("CREATED")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Acknowledge/i }));
    await waitFor(() => {
      expect(screen.getByText("ACKNOWLEDGED")).toBeInTheDocument();
    });

    await userEvent.click(screen.getByRole("button", { name: /Resolve/i }));
    await waitFor(() => {
      expect(screen.getByText("RESOLVED")).toBeInTheDocument();
      expect(mockRefreshUnread).toHaveBeenCalled();
    });
  });
});

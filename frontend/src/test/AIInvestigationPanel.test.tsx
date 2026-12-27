import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../api/client";
import { AIInvestigationPanel } from "../components/AIInvestigationPanel";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      listAIProviders: vi.fn(),
      listInvestigations: vi.fn(),
      runInvestigation: vi.fn(),
    },
  };
});

describe("AIInvestigationPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lets users switch LLM providers and renders evidence-cited results", async () => {
    vi.mocked(api.listAIProviders).mockResolvedValue({
      default_provider: "gemini",
      embedding_provider: "local",
      providers: [
        {
          name: "gemini",
          label: "Google Gemini",
          default_model: "gemini-2.5-flash",
          configured: true,
          supports_embeddings: true,
          is_default: true,
        },
        {
          name: "openai",
          label: "OpenAI / Compatible",
          default_model: "gpt-4o-mini",
          configured: true,
          supports_embeddings: true,
          is_default: false,
        },
      ],
    });
    vi.mocked(api.listInvestigations).mockResolvedValue([]);
    vi.mocked(api.runInvestigation).mockResolvedValue({
      id: "inv-1",
      workspace_id: "ws-1",
      incident_id: "inc-1",
      provider: "openai",
      model: "gpt-4o",
      prompt_question: "Why 503?",
      status: "COMPLETED",
      summary: "Endpoint returned repeated 503 responses.",
      confirmed_observations: ["HTTP 503 recorded [CHECK-1]"],
      hypotheses: ["Upstream overload (unconfirmed)"],
      suggested_steps: ["Check backend logs"],
      missing_information: ["Application traces"],
      cited_evidence_refs: ["CHECK-1"],
      error_message: null,
      created_by: "u-1",
      created_at: "2026-12-26T00:00:00Z",
      evidence: [
        {
          id: "ev-1",
          ref_id: "CHECK-1",
          evidence_type: "CHECK_RESULT",
          source_id: "chk-1",
          title: "Check UNHEALTHY (HTTP 503)",
          excerpt: "status=UNHEALTHY http=503",
          relevance_score: null,
        },
      ],
    });

    render(<AIInvestigationPanel incidentId="inc-1" />);

    const providerSelect = await screen.findByLabelText("LLM Provider");
    await userEvent.selectOptions(providerSelect, "openai");
    await userEvent.type(screen.getByLabelText(/Model/i), "gpt-4o");
    await userEvent.type(screen.getByLabelText("Investigation question"), "Why 503?");
    await userEvent.click(screen.getByRole("button", { name: /Investigate/i }));

    await waitFor(() => {
      expect(api.runInvestigation).toHaveBeenCalledWith("inc-1", {
        provider: "openai",
        model: "gpt-4o",
        question: "Why 503?",
        top_k: 4,
      });
    });

    expect(screen.getByText("Endpoint returned repeated 503 responses.")).toBeInTheDocument();
    expect(screen.getByText("HTTP 503 recorded [CHECK-1]")).toBeInTheDocument();
    expect(screen.getByText("Upstream overload (unconfirmed)")).toBeInTheDocument();
    expect(screen.getByText(/\[CHECK-1\] Check UNHEALTHY/i)).toBeInTheDocument();
  });
});

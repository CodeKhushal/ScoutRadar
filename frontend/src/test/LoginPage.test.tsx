import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "../api/client";
import { LoginPage } from "../pages/LoginPage";

const mockLogin = vi.fn();

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      ...actual.api,
      getOAuthProviders: vi.fn().mockResolvedValue({ google: false, github: true }),
    },
  };
});

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    login: mockLogin,
    user: null,
    workspaces: [],
    activeWorkspace: null,
    isLoading: false,
    unreadCount: 0,
  }),
}));

describe("LoginPage", () => {
  beforeEach(() => {
    mockLogin.mockReset();
    vi.mocked(api.getOAuthProviders).mockResolvedValue({ google: false, github: true });
  });

  it("shows Google and GitHub OAuth buttons and warns when unconfigured", async () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    expect(screen.getByRole("button", { name: /Continue with Google/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Continue with GitHub/i })).toBeInTheDocument();

    await waitFor(() => expect(api.getOAuthProviders).toHaveBeenCalled());
    await userEvent.click(screen.getByRole("button", { name: /Continue with Google/i }));
    expect(screen.getByRole("alert")).toHaveTextContent("GOOGLE_CLIENT_ID");
  });

  it("validates empty form submission", async () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Please enter your email and password.");
    expect(mockLogin).not.toHaveBeenCalled();
  });

  it("displays API error on invalid credentials", async () => {
    mockLogin.mockRejectedValueOnce(
      new ApiError(401, "INVALID_CREDENTIALS", "Invalid email or password"),
    );

    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );

    await userEvent.type(screen.getByLabelText("Email"), "ada@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrongpass");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Invalid email or password");
    });
  });
});

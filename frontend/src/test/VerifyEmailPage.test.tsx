import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "../api/client";
import { VerifyEmailPage } from "../pages/VerifyEmailPage";

const mockVerifyEmail = vi.fn();
const mockNavigate = vi.fn();

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual<typeof import("react-router-dom")>("react-router-dom");
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: { email: "ada@example.com", email_verified: false },
    verifyEmail: mockVerifyEmail,
  }),
}));

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    api: {
      resendVerification: vi.fn(),
    },
  };
});

describe("VerifyEmailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("validates 6-digit code and submits verification", async () => {
    mockVerifyEmail.mockResolvedValueOnce(undefined);

    render(
      <MemoryRouter initialEntries={["/verify-email?email=ada@example.com"]}>
        <VerifyEmailPage />
      </MemoryRouter>,
    );

    await userEvent.type(screen.getByLabelText("6-digit verification code"), "123");
    await userEvent.click(screen.getByRole("button", { name: "Verify email" }));
    expect(screen.getByRole("alert")).toHaveTextContent("6-digit");
    expect(mockVerifyEmail).not.toHaveBeenCalled();

    await userEvent.clear(screen.getByLabelText("6-digit verification code"));
    await userEvent.type(screen.getByLabelText("6-digit verification code"), "654321");
    await userEvent.click(screen.getByRole("button", { name: "Verify email" }));

    await waitFor(() => {
      expect(mockVerifyEmail).toHaveBeenCalledWith("ada@example.com", "654321");
      expect(mockNavigate).toHaveBeenCalledWith("/dashboard", { replace: true });
    });
  });

  it("shows API error and supports resend cooldown", async () => {
    mockVerifyEmail.mockRejectedValueOnce(
      new ApiError(400, "INVALID_OTP", "Invalid or expired verification code"),
    );
    vi.mocked(api.resendVerification).mockResolvedValueOnce({
      message: "If an unverified account exists for that email, a new verification code has been sent.",
    });

    render(
      <MemoryRouter initialEntries={["/verify-email?email=ada@example.com"]}>
        <VerifyEmailPage />
      </MemoryRouter>,
    );

    await userEvent.type(screen.getByLabelText("6-digit verification code"), "000000");
    await userEvent.click(screen.getByRole("button", { name: "Verify email" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Invalid or expired");
    });

    await userEvent.click(screen.getByRole("button", { name: "Resend code" }));
    await waitFor(() => {
      expect(api.resendVerification).toHaveBeenCalledWith({ email: "ada@example.com" });
      expect(screen.getByRole("button", { name: /Resend code in/i })).toBeDisabled();
    });
  });
});

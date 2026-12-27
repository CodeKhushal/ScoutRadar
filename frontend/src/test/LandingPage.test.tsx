import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { LandingPage } from "../pages/LandingPage";

describe("LandingPage", () => {
  it("renders hero CTA links and key product sections", () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: /Catch API failures early/i })).toBeInTheDocument();
    expect(screen.getByText(/Built for backend reliability/i)).toBeInTheDocument();
    expect(screen.getByText(/Bring your own LLM/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Get started/i })).toHaveAttribute("href", "/register");
    expect(screen.getByRole("link", { name: /Sign in with Google \/ GitHub/i })).toHaveAttribute(
      "href",
      "/login",
    );
  });
});

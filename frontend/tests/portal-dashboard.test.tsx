import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  refresh: vi.fn(),
  getCurrentUser: vi.fn(),
  signOut: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace, refresh: mocks.refresh }),
}));

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {
    status: number;

    constructor(message: string, status: number) {
      super(message);
      this.status = status;
    }
  },
  getCurrentUser: mocks.getCurrentUser,
  signOut: mocks.signOut,
}));

import PortalDashboard from "../src/components/portal/portal-dashboard";

describe("PortalDashboard", () => {
  beforeEach(() => {
    mocks.replace.mockReset();
    mocks.refresh.mockReset();
    mocks.getCurrentUser.mockReset();
    mocks.signOut.mockReset();
  });

  it("shows navigation for the user's assigned role", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: "Alex Manager",
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    render(<PortalDashboard />);

    expect(
      await screen.findByRole("heading", { name: "Good to see you, Alex Manager." }),
    ).toBeInTheDocument();

    const navigation = screen.getByRole("navigation", { name: "Portal sections" });
    expect(within(navigation).getByRole("button", { name: "Rooms" })).toBeInTheDocument();
    expect(within(navigation).queryByRole("button", { name: "Team & roles" })).not.toBeInTheDocument();
  });
});

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  replace: vi.fn(),
  refresh: vi.fn(),
  getCurrentUser: vi.fn(),
  signOut: vi.fn(),
  getAttendance: vi.fn(),
  getStudents: vi.fn(),
  getBranches: vi.fn(),
  getHostels: vi.fn(),
  getRooms: vi.fn(),
  createHostel: vi.fn(),
  createBranch: vi.fn(),
  createStudent: vi.fn(),
  createRoom: vi.fn(),
  addRoomBed: vi.fn(),
  assignStudentBed: vi.fn(),
  markAttendance: vi.fn(),
  updateAttendance: vi.fn(),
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
  getAttendance: mocks.getAttendance,
  getStudents: mocks.getStudents,
  getBranches: mocks.getBranches,
  getHostels: mocks.getHostels,
  getRooms: mocks.getRooms,
  createHostel: mocks.createHostel,
  createBranch: mocks.createBranch,
  createStudent: mocks.createStudent,
  createRoom: mocks.createRoom,
  addRoomBed: mocks.addRoomBed,
  assignStudentBed: mocks.assignStudentBed,
  markAttendance: mocks.markAttendance,
  updateAttendance: mocks.updateAttendance,
}));

import PortalDashboard from "../src/components/portal/portal-dashboard";

describe("PortalDashboard", () => {
  beforeEach(() => {
    mocks.replace.mockReset();
    mocks.refresh.mockReset();
    mocks.getCurrentUser.mockReset();
    mocks.signOut.mockReset();
    mocks.getAttendance.mockReset();
    mocks.getStudents.mockReset();
    mocks.getBranches.mockReset();
    mocks.getHostels.mockReset();
    mocks.getRooms.mockReset();
    mocks.createHostel.mockReset();
    mocks.createBranch.mockReset();
    mocks.createStudent.mockReset();
    mocks.createRoom.mockReset();
    mocks.addRoomBed.mockReset();
    mocks.assignStudentBed.mockReset();
    mocks.markAttendance.mockReset();
    mocks.updateAttendance.mockReset();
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
    expect(within(navigation).getByRole("button", { name: "Attendance" })).toBeInTheDocument();
    expect(within(navigation).queryByRole("button", { name: "Team & roles" })).not.toBeInTheDocument();
  });

  it("clears stale sign-out progress when the browser restores the portal", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.signOut.mockResolvedValue(undefined);

    render(<PortalDashboard />);
    const signOutButton = await screen.findByRole("button", { name: "Sign out" });
    expect(signOutButton).toBeEnabled();

    fireEvent.click(signOutButton);
    await waitFor(() => expect(mocks.signOut).toHaveBeenCalledOnce());
    expect(await screen.findByRole("button", { name: "Signing out…" })).toBeDisabled();

    const pageshow = new Event("pageshow");
    Object.defineProperty(pageshow, "persisted", { value: true });
    window.dispatchEvent(pageshow);

    expect(await screen.findByRole("button", { name: "Sign out" })).toBeEnabled();
  });

  it("shows a student's attendance without staff mutation controls", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 8,
      username: "student",
      email: null,
      nickname: "Sam Student",
      avatar: null,
      is_active: true,
      roles: ["student"],
    });
    mocks.getAttendance.mockResolvedValue([{
      id: 3,
      student_user_id: 8,
      branch_id: 2,
      status: "check_in",
      punctuality: "on_time",
      occurred_at: "2026-12-23T12:00:00Z",
      created_by_user_id: 4,
      updated_by_user_id: 4,
    }]);
    mocks.getStudents.mockResolvedValue([{
      user_id: 8,
      branch_id: 2,
      username: "student",
      nickname: "Sam Student",
    }]);

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, Sam Student." });
    fireEvent.click(screen.getByRole("button", { name: "Attendance" }));

    expect(await screen.findByText("Check-in")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark next check-in/out" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Update" })).not.toBeInTheDocument();
    expect(mocks.getAttendance).toHaveBeenCalledOnce();
  });

  it("keeps guardian attendance read-only", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 9,
      username: "guardian",
      email: null,
      nickname: "Pat Guardian",
      avatar: null,
      is_active: true,
      roles: ["parent_guardian"],
    });
    mocks.getAttendance.mockResolvedValue([{
      id: 3,
      student_user_id: 8,
      branch_id: 2,
      status: "check_in",
      punctuality: "on_time",
      occurred_at: "2026-12-23T12:00:00Z",
      created_by_user_id: 4,
      updated_by_user_id: 4,
    }]);
    mocks.getStudents.mockResolvedValue([{
      user_id: 8,
      branch_id: 2,
      username: "student",
      nickname: "Sam Student",
    }]);

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, Pat Guardian." });
    fireEvent.click(screen.getByRole("button", { name: "Attendance" }));

    expect(await screen.findByText("Check-in")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark next check-in/out" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Update" })).not.toBeInTheDocument();
  });

  it("shows attendance marking and correction controls to a branch manager", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: "Alex Manager",
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.getAttendance.mockResolvedValue([{
      id: 3,
      student_user_id: 8,
      branch_id: 2,
      status: "check_in",
      punctuality: "on_time",
      occurred_at: "2026-12-23T12:00:00Z",
      created_by_user_id: 4,
      updated_by_user_id: 4,
    }]);
    mocks.getStudents.mockResolvedValue([{
      user_id: 8,
      branch_id: 2,
      username: "student",
      nickname: "Sam Student",
    }]);

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, Alex Manager." });
    fireEvent.click(screen.getByRole("button", { name: "Attendance" }));

    expect(await screen.findByRole("button", { name: "Mark next check-in/out" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Update" })).toBeEnabled();
    expect(screen.getByText("Sam Student")).toBeInTheDocument();
  });

  it("shows administrator navigation for a super administrator", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 5,
      username: "super_admin",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["super_admin"],
    });
    render(<PortalDashboard />);

    expect(await screen.findByText("Super administrator portal")).toBeInTheDocument();
    const navigation = screen.getByRole("navigation", { name: "Portal sections" });
    expect(within(navigation).getByRole("button", { name: "Team & roles" })).toBeInTheDocument();
  });

  it("lets staff filter rooms by occupancy", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: "Alex Manager",
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.getBranches.mockResolvedValue([]);
    mocks.getRooms.mockResolvedValue([]);
    mocks.getStudents.mockResolvedValue([]);

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, Alex Manager." });
    fireEvent.click(screen.getByRole("button", { name: "Rooms" }));

    const filter = await screen.findByRole("combobox", { name: "Show rooms" });
    fireEvent.change(filter, { target: { value: "full" } });

    await waitFor(() => expect(mocks.getRooms).toHaveBeenLastCalledWith("full"));
    expect(await screen.findByText("No rooms match this occupancy filter.")).toBeInTheDocument();
  });

  it("lets a super admin create a hostel with its admin account", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 5,
      username: "super_admin",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["super_admin"],
    });
    mocks.getHostels.mockResolvedValue([]);
    mocks.getBranches.mockResolvedValue([]);
    mocks.createHostel.mockResolvedValue({});

    render(<PortalDashboard />);
    await screen.findByText("Super administrator portal");
    fireEvent.click(screen.getByRole("button", { name: "Branches" }));

    fireEvent.change(await screen.findByLabelText("Hostel name"), {
      target: { value: "North Hostel" },
    });
    fireEvent.change(screen.getByLabelText("Admin username"), {
      target: { value: "north-admin" },
    });
    fireEvent.change(screen.getByLabelText("Admin temporary password"), {
      target: { value: "north-admin-secure-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create hostel" }));

    await waitFor(() =>
      expect(mocks.createHostel).toHaveBeenCalledWith({
        name: "North Hostel",
        admin: {
          username: "north-admin",
          password: "north-admin-secure-password",
          email: null,
        },
      }),
    );
    expect(await screen.findByText("Hostel and admin created.")).toBeInTheDocument();
  });

  it("lets an admin create a branch and manager in an owned hostel", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 6,
      username: "admin",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["admin"],
    });
    mocks.getHostels.mockResolvedValue([{ id: 11, name: "North Hostel", owner_user_id: 6 }]);
    mocks.getBranches.mockResolvedValue([]);
    mocks.createBranch.mockResolvedValue({});

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, admin." });
    fireEvent.click(screen.getByRole("button", { name: "Branches" }));

    fireEvent.change(await screen.findByLabelText("Hostel"), {
      target: { value: "11" },
    });
    fireEvent.change(screen.getByLabelText("Branch name"), {
      target: { value: "North Annex" },
    });
    fireEvent.change(screen.getByLabelText("Manager username"), {
      target: { value: "north-manager" },
    });
    fireEvent.change(screen.getByLabelText("Manager temporary password"), {
      target: { value: "north-manager-secure-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create branch" }));

    await waitFor(() =>
      expect(mocks.createBranch).toHaveBeenCalledWith(11, {
        name: "North Annex",
        address: null,
        manager: {
          username: "north-manager",
          password: "north-manager-secure-password",
          email: null,
        },
      }),
    );
    expect(await screen.findByText("Branch and manager created.")).toBeInTheDocument();
  });

  it("filters residents by branch and shows account and bed details in a table", async () => {
    const branch = {
      id: 2,
      hostel_id: 1,
      name: "North Branch",
      address: "North district",
      manager_user_id: 4,
    };
    const student = {
      user_id: 8,
      branch_id: 2,
      username: "sam.student",
      nickname: "Sam Student",
      email: "sam@example.com",
      is_active: true,
    };
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.getBranches.mockResolvedValue([branch]);
    mocks.getStudents.mockResolvedValue([student]);
    mocks.getRooms.mockResolvedValue([{
      id: 3,
      branch_id: 2,
      room_number: "101",
      floor: "1",
      capacity: 1,
      occupied_beds: 1,
      available_beds: 0,
      occupancy_status: "full",
      is_full: true,
      beds: [{ id: 7, room_id: 3, branch_id: 2, label: "A", student_user_id: 8 }],
    }]);

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, manager." });
    fireEvent.click(screen.getByRole("button", { name: "Residents" }));

    fireEvent.click(await screen.findByRole("button", { name: "View residents for North Branch" }));

    expect(await screen.findByRole("table", { name: "Residents in North Branch" })).toBeInTheDocument();
    await waitFor(() => {
      expect(mocks.getStudents).toHaveBeenLastCalledWith(2);
      expect(mocks.getRooms).toHaveBeenLastCalledWith(undefined, 2);
    });
    const table = screen.getByRole("table", { name: "Residents in North Branch" });
    expect(within(table).getByText("Sam Student")).toBeInTheDocument();
    expect(within(table).getByText("sam.student")).toBeInTheDocument();
    expect(within(table).getByText("sam@example.com")).toBeInTheDocument();
    expect(within(table).getByText("101")).toBeInTheDocument();
    expect(within(table).getByText("A")).toBeInTheDocument();
    expect(within(table).getByText("Active")).toBeInTheDocument();
  });

  it("lets a manager create students, rooms, beds, and bed assignments", async () => {
    const branch = {
      id: 2,
      hostel_id: 1,
      name: "North Branch",
      address: null,
      manager_user_id: 4,
    };
    const student = {
      user_id: 8,
      branch_id: 2,
      username: "student",
      nickname: "Sam",
    };
    const room = {
      id: 3,
      branch_id: 2,
      room_number: "101",
      floor: "1",
      capacity: 1,
      occupied_beds: 0,
      available_beds: 1,
      occupancy_status: "empty",
      is_full: false,
      beds: [{ id: 7, room_id: 3, branch_id: 2, label: "A", student_user_id: null }],
    };
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.getBranches.mockResolvedValue([branch]);
    mocks.getStudents.mockResolvedValue([student]);
    mocks.getRooms.mockResolvedValue([room]);
    mocks.createStudent.mockResolvedValue(student);
    mocks.createRoom.mockResolvedValue(room);
    mocks.addRoomBed.mockResolvedValue({});
    mocks.assignStudentBed.mockResolvedValue({});

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, manager." });
    fireEvent.click(screen.getByRole("button", { name: "Residents" }));

    fireEvent.change(await screen.findByLabelText("Branch"), {
      target: { value: "2" },
    });
    fireEvent.change(screen.getByLabelText("Student username"), {
      target: { value: "student" },
    });
    fireEvent.change(screen.getByLabelText("Student temporary password"), {
      target: { value: "student-secure-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create student" }));

    await waitFor(() =>
      expect(mocks.createStudent).toHaveBeenCalledWith(2, {
        username: "student",
        password: "student-secure-password",
        email: null,
        nickname: null,
      }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Rooms" }));
    fireEvent.change(await screen.findByLabelText("Branch"), {
      target: { value: "2" },
    });
    fireEvent.change(await screen.findByLabelText("Room number"), {
      target: { value: "101" },
    });
    fireEvent.change(screen.getByLabelText("Bed labels (comma or newline separated)"), {
      target: { value: "A, B" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create room" }));

    await waitFor(() =>
      expect(mocks.createRoom).toHaveBeenCalledWith(2, {
        room_number: "101",
        floor: null,
        bed_labels: ["A", "B"],
      }),
    );

    fireEvent.click(await screen.findByText("Beds and actions (1)"));
    fireEvent.change(await screen.findByLabelText("Assign bed A"), {
      target: { value: "8" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Assign" }));
    await waitFor(() => expect(mocks.assignStudentBed).toHaveBeenCalledWith(8, 7));

    fireEvent.change(screen.getByRole("textbox", { name: "Add bed to room 101" }), {
      target: { value: "C" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add bed" }));
    await waitFor(() => expect(mocks.addRoomBed).toHaveBeenCalledWith(3, "C"));
  });

  it("opens a branch room list and keeps bed actions inside each room", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.getBranches.mockResolvedValue([{
      id: 2,
      hostel_id: 1,
      name: "North Branch",
      address: null,
      manager_user_id: 4,
    }]);
    mocks.getRooms.mockResolvedValue([{
      id: 3,
      branch_id: 2,
      room_number: "101",
      floor: "1",
      capacity: 1,
      occupied_beds: 0,
      available_beds: 1,
      occupancy_status: "empty",
      is_full: false,
      beds: [{ id: 7, room_id: 3, branch_id: 2, label: "A", student_user_id: null }],
    }]);
    mocks.getStudents.mockResolvedValue([]);

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, manager." });
    fireEvent.click(screen.getByRole("button", { name: "Branches" }));
    fireEvent.click(await screen.findByRole("button", { name: "View rooms for North Branch" }));

    expect(await screen.findByRole("heading", { name: "North Branch rooms" })).toBeInTheDocument();
    expect(mocks.getRooms).toHaveBeenCalledWith(undefined, 2);
    expect(mocks.getStudents).toHaveBeenCalledWith(2);
    expect(screen.getByText("Room 101 · Floor 1")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Beds and actions (1)"));
    expect(await screen.findByLabelText("Assign a student to bed A in room 101")).toBeInTheDocument();
  });

  it("shows the backend error when a staff creation action is denied", async () => {
    const branch = {
      id: 2,
      hostel_id: 1,
      name: "North Branch",
      address: null,
      manager_user_id: 4,
    };
    mocks.getCurrentUser.mockResolvedValue({
      id: 4,
      username: "manager",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["manager"],
    });
    mocks.getBranches.mockResolvedValue([branch]);
    mocks.getStudents.mockResolvedValue([]);
    mocks.createStudent.mockRejectedValue(new Error("You are not allowed to create students."));

    render(<PortalDashboard />);
    await screen.findByRole("heading", { name: "Good to see you, manager." });
    fireEvent.click(screen.getByRole("button", { name: "Residents" }));

    fireEvent.change(await screen.findByLabelText("Branch"), {
      target: { value: "2" },
    });
    fireEvent.change(screen.getByLabelText("Student username"), {
      target: { value: "student" },
    });
    fireEvent.change(screen.getByLabelText("Student temporary password"), {
      target: { value: "student-secure-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create student" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "You are not allowed to create students.",
    );
    expect(screen.queryByText("Student account created.")).not.toBeInTheDocument();
  });
});

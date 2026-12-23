export interface PortalUser {
  id: number;
  username: string;
  email: string | null;
  nickname: string | null;
  avatar: string | null;
  is_active: boolean;
  roles: string[];
}

export interface AttendanceRecord {
  id: number;
  student_user_id: number;
  branch_id: number;
  status: "check_in" | "check_out";
  punctuality: "on_time" | "late" | null;
  occurred_at: string;
  created_by_user_id: number;
  updated_by_user_id: number;
}

export interface StudentSummary {
  user_id: number;
  branch_id: number;
  username: string;
  nickname: string | null;
}

export interface RoomSummary {
  id: number;
  branch_id: number;
  room_number: string;
  floor: string | null;
  capacity: number | null;
  occupied_beds: number | null;
  available_beds: number | null;
  occupancy_status: RoomOccupancyStatus | null;
  is_full: boolean | null;
  beds: {
    id: number;
    room_id: number;
    branch_id: number;
    label: string;
    student_user_id: number | null;
  }[];
}

export type RoomOccupancyStatus = "empty" | "partially_occupied" | "full";

export interface BranchSummary {
  id: number;
  hostel_id: number;
  name: string;
  address: string | null;
  manager_user_id: number;
}

export interface HostelSummary {
  id: number;
  name: string;
  owner_user_id: number;
}

export interface AccountInput {
  username: string;
  password: string;
  email?: string | null;
}

export interface CreateHostelInput {
  name: string;
  admin: AccountInput;
}

export interface CreateBranchInput {
  name: string;
  address?: string | null;
  manager: AccountInput;
}

export interface CreateStudentInput extends AccountInput {
  nickname?: string | null;
}

export interface CreateRoomInput {
  room_number: string;
  floor?: string | null;
  bed_labels: string[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const apiBaseUrl = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1"
).replace(/\/$/, "");

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...options,
    credentials: "include",
    cache: "no-store",
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail =
      typeof body === "object" &&
      body !== null &&
      "detail" in body &&
      typeof body.detail === "string"
        ? body.detail
        : response.statusText || "The request could not be completed.";
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function signIn(username: string, password: string) {
  return request<PortalUser>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function getCurrentUser() {
  return request<PortalUser>("/auth/me");
}

export function signOut() {
  return request<void>("/auth/logout", { method: "POST" });
}

export function getAttendance() {
  return request<AttendanceRecord[]>("/attendance");
}

export function markAttendance(student_user_id: number) {
  return request<AttendanceRecord>("/attendance/mark", {
    method: "POST",
    body: JSON.stringify({ student_user_id }),
  });
}

export function updateAttendance(id: number, occurred_at: string) {
  return request<AttendanceRecord>(`/attendance/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ occurred_at }),
  });
}

export function getStudents() {
  return request<StudentSummary[]>("/students");
}

export function getRooms(occupancyStatus?: RoomOccupancyStatus) {
  const query = occupancyStatus
    ? `?occupancy_status=${encodeURIComponent(occupancyStatus)}`
    : "";
  return request<RoomSummary[]>(`/rooms${query}`);
}

export function getBranches() {
  return request<BranchSummary[]>("/branches");
}

export function getHostels() {
  return request<HostelSummary[]>("/hostels");
}

export function createHostel(payload: CreateHostelInput) {
  return request<HostelSummary>("/hostels", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function createBranch(hostelId: number, payload: CreateBranchInput) {
  return request<BranchSummary>(`/hostels/${hostelId}/branches`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function createStudent(branchId: number, payload: CreateStudentInput) {
  return request<StudentSummary>(`/branches/${branchId}/students`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function createRoom(branchId: number, payload: CreateRoomInput) {
  return request<RoomSummary>(`/branches/${branchId}/rooms`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function addRoomBed(roomId: number, label: string) {
  return request<RoomSummary["beds"][number]>(`/rooms/${roomId}/beds`, {
    method: "POST",
    body: JSON.stringify({ label }),
  });
}

export function assignStudentBed(studentId: number, bedId: number) {
  return request<RoomSummary["beds"][number]>(`/students/${studentId}/bed`, {
    method: "PUT",
    body: JSON.stringify({ bed_id: bedId }),
  });
}

"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AttendanceRecord,
  BranchSummary,
  createBranch,
  createHostel,
  createRoom,
  createStudent,
  addRoomBed,
  assignStudentBed,
  getAttendance,
  getBranches,
  getHostels,
  getRooms,
  getStudents,
  HostelSummary,
  markAttendance,
  RoomSummary,
  RoomOccupancyStatus,
  StudentSummary,
  updateAttendance,
} from "@/services/api";

type WorkspaceSection = "Attendance" | "Branches" | "Residents" | "Rooms" | "My room" | "My student";

interface HostelWorkspaceProps {
  section: WorkspaceSection;
  role: string;
}

const staffRoles = new Set(["super_admin", "admin", "manager"]);
const pakistanTimeZone = "Etc/GMT-5";

function formValue(data: FormData, name: string) {
  return String(data.get(name) ?? "");
}

function formId(data: FormData, name: string) {
  const value = Number(formValue(data, name));
  if (!Number.isInteger(value) || value < 1) {
    throw new Error("Choose a valid branch or hostel.");
  }
  return value;
}

function formatAttendanceTime(value: string) {
  return new Intl.DateTimeFormat("en-PK", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: pakistanTimeZone,
  }).format(new Date(value));
}

function toLocalDateTimeInput(value: string) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: pakistanTimeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(value));
  const values = Object.fromEntries(parts.map(({ type, value: part }) => [type, part]));
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`;
}

function describeError(reason: unknown) {
  return reason instanceof Error ? reason.message : "The request could not be completed.";
}

export default function HostelWorkspace({ section, role }: HostelWorkspaceProps) {
  const canManageAttendance = staffRoles.has(role);
  const canManageRooms = canManageAttendance;
  const canManageBranches = role === "super_admin" || role === "admin";
  const [attendance, setAttendance] = useState<AttendanceRecord[]>([]);
  const [students, setStudents] = useState<StudentSummary[]>([]);
  const [branches, setBranches] = useState<BranchSummary[]>([]);
  const [hostels, setHostels] = useState<HostelSummary[]>([]);
  const [rooms, setRooms] = useState<RoomSummary[]>([]);
  const [occupancyFilter, setOccupancyFilter] = useState<"all" | RoomOccupancyStatus>("all");
  const [selectedStudent, setSelectedStudent] = useState("");
  const [busy, setBusy] = useState(false);
  const [loadResult, setLoadResult] = useState<{
    section: WorkspaceSection;
    error: string;
  } | null>(null);
  const [actionError, setActionError] = useState<{
    section: WorkspaceSection;
    message: string;
  } | null>(null);
  const [actionNotice, setActionNotice] = useState<{
    section: WorkspaceSection;
    message: string;
  } | null>(null);
  const loading = loadResult?.section !== section;
  const error =
    (loadResult?.section === section ? loadResult.error : "") ||
    (actionError?.section === section ? actionError.message : "");

  const refreshAttendance = useCallback(async () => {
    const records = await getAttendance();
    setAttendance(records);
  }, []);

  useEffect(() => {
    let active = true;
    async function loadSection() {
      let loadError = "";
      try {
        if (section === "Attendance") {
          const [records, residentList] = await Promise.all([
            getAttendance(),
            getStudents(),
          ]);
          if (active) {
            setAttendance(records);
            setStudents(residentList);
          }
        } else if (section === "Branches") {
          const [branchResults, hostelResults] = await Promise.all([
            getBranches(),
            canManageBranches ? getHostels() : Promise.resolve([]),
          ]);
          if (active) {
            setBranches(branchResults);
            setHostels(hostelResults);
          }
        } else if (section === "Residents") {
          const [residentList, branchResults] = await Promise.all([
            getStudents(),
            getBranches(),
          ]);
          if (active) {
            setStudents(residentList);
            setBranches(branchResults);
          }
        } else if (section === "Rooms" && canManageRooms) {
          const [roomResults, branchResults, residentList] = await Promise.all([
            getRooms(occupancyFilter === "all" ? undefined : occupancyFilter),
            getBranches(),
            getStudents(),
          ]);
          if (active) {
            setRooms(roomResults);
            setBranches(branchResults);
            setStudents(residentList);
          }
        } else if (section === "Rooms" || section === "My room" || section === "My student") {
          const results = await getRooms();
          if (active) setRooms(results);
        } else {
          const results = await getBranches();
          if (active) setBranches(results);
        }
      } catch (reason) {
        loadError = describeError(reason);
      } finally {
        if (active) setLoadResult({ section, error: loadError });
      }
    }

    void loadSection();
    return () => {
      active = false;
    };
  }, [canManageAttendance, canManageBranches, canManageRooms, occupancyFilter, section]);

  async function submitWorkspaceAction(
    event: FormEvent<HTMLFormElement>,
    action: (data: FormData) => Promise<void>,
    successMessage: string,
  ) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setActionError(null);
    setActionNotice(null);
    try {
      await action(new FormData(form));
      form.reset();
      setActionNotice({ section, message: successMessage });
    } catch (reason) {
      setActionError({ section, message: describeError(reason) });
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateHostel(data: FormData) {
    await createHostel({
      name: formValue(data, "hostel_name").trim(),
      admin: {
        username: formValue(data, "admin_username").trim(),
        password: formValue(data, "admin_password"),
        email: formValue(data, "admin_email").trim() || null,
      },
    });
    setHostels(await getHostels());
  }

  async function handleCreateBranch(data: FormData) {
    await createBranch(formId(data, "hostel_id"), {
      name: formValue(data, "branch_name").trim(),
      address: formValue(data, "branch_address").trim() || null,
      manager: {
        username: formValue(data, "manager_username").trim(),
        password: formValue(data, "manager_password"),
        email: formValue(data, "manager_email").trim() || null,
      },
    });
    setBranches(await getBranches());
  }

  async function handleCreateStudent(data: FormData) {
    await createStudent(formId(data, "branch_id"), {
      username: formValue(data, "student_username").trim(),
      password: formValue(data, "student_password"),
      email: formValue(data, "student_email").trim() || null,
      nickname: formValue(data, "student_nickname").trim() || null,
    });
    setStudents(await getStudents());
  }

  async function handleCreateRoom(data: FormData) {
    const bedLabels = formValue(data, "bed_labels")
      .split(/[,\n]/)
      .map((label) => label.trim())
      .filter(Boolean);
    await createRoom(formId(data, "branch_id"), {
      room_number: formValue(data, "room_number").trim(),
      floor: formValue(data, "floor").trim() || null,
      bed_labels: bedLabels,
    });
    setRooms(await getRooms(occupancyFilter === "all" ? undefined : occupancyFilter));
  }

  async function handleAddBed(event: FormEvent<HTMLFormElement>, roomId: number) {
    await submitWorkspaceAction(
      event,
      async (data) => {
        await addRoomBed(roomId, formValue(data, "bed_label").trim());
        setRooms(await getRooms(occupancyFilter === "all" ? undefined : occupancyFilter));
      },
      "Bed added.",
    );
  }

  async function handleAssignBed(event: FormEvent<HTMLFormElement>, bedId: number) {
    await submitWorkspaceAction(
      event,
      async (data) => {
        await assignStudentBed(formId(data, "student_user_id"), bedId);
        setRooms(await getRooms(occupancyFilter === "all" ? undefined : occupancyFilter));
      },
      "Student assigned to bed.",
    );
  }

  async function handleMark(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const studentId = Number(selectedStudent);
    if (!Number.isInteger(studentId) || studentId <= 0) return;

    setBusy(true);
    setActionError(null);
    try {
      await markAttendance(studentId);
      await refreshAttendance();
    } catch (reason) {
      setActionError({ section, message: describeError(reason) });
    } finally {
      setBusy(false);
    }
  }

  async function handleCorrection(event: FormEvent<HTMLFormElement>, recordId: number) {
    event.preventDefault();
    const localDateTime = new FormData(event.currentTarget).get("occurred_at");
    if (typeof localDateTime !== "string" || !localDateTime) return;

    setBusy(true);
    setActionError(null);
    try {
      await updateAttendance(recordId, `${localDateTime}:00+05:00`);
      await refreshAttendance();
    } catch (reason) {
      setActionError({ section, message: describeError(reason) });
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <p className="workspace-message" role="status">Loading {section.toLowerCase()}…</p>;
  }

  return (
    <section className="workspace-panel" aria-label={`${section} workspace`}>
      <div className="workspace-panel-heading">
        <div>
          <h2>{section}</h2>
          <p>
            {section === "Attendance"
              ? "Times are shown in UTC+05:00."
              : `Information available to your ${role.replace("_", " ")} account.`}
          </p>
        </div>
      </div>

      {error && <p className="inline-error" role="alert">{error}</p>}
      {actionNotice?.section === section && (
        <p className="workspace-success" role="status">{actionNotice.message}</p>
      )}

      {section === "Attendance" && (
        <>
          {canManageAttendance && (
            <form className="workspace-action" onSubmit={handleMark}>
              <label htmlFor="attendance-student">Mark attendance for</label>
              <select
                id="attendance-student"
                value={selectedStudent}
                onChange={(event) => setSelectedStudent(event.target.value)}
                required
              >
                <option value="">Select a student</option>
                {students.map((student) => (
                  <option key={student.user_id} value={student.user_id}>
                    {student.nickname || student.username} (ID {student.user_id})
                  </option>
                ))}
              </select>
              <button className="button-primary" type="submit" disabled={busy || students.length === 0}>
                {busy ? "Saving…" : "Mark next check-in/out"}
              </button>
            </form>
          )}

          {attendance.length === 0 ? (
            <p className="workspace-message">No attendance records are available to this account.</p>
          ) : (
            <div className="workspace-table-wrap">
              <table className="workspace-table">
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Branch</th>
                    <th>Status</th>
                    <th>Punctuality</th>
                    <th>Time (UTC+05:00)</th>
                    {canManageAttendance && <th>Correction</th>}
                  </tr>
                </thead>
                <tbody>
                  {attendance.map((record) => {
                    const student = students.find((item) => item.user_id === record.student_user_id);
                    return (
                      <tr key={record.id}>
                        <td>{student?.nickname || student?.username || `Student ${record.student_user_id}`}</td>
                        <td>{record.branch_id}</td>
                        <td>{record.status === "check_in" ? "Check-in" : "Check-out"}</td>
                        <td>{record.punctuality === "late" ? "Late" : record.punctuality === "on_time" ? "On time" : "—"}</td>
                        <td>{formatAttendanceTime(record.occurred_at)}</td>
                        {canManageAttendance && (
                          <td>
                            <form
                              className="workspace-correction"
                              aria-label={`Correct attendance record ${record.id}`}
                              onSubmit={(event) => void handleCorrection(event, record.id)}
                            >
                              <input
                                aria-label="Corrected time in UTC+05:00"
                                type="datetime-local"
                                name="occurred_at"
                                defaultValue={toLocalDateTimeInput(record.occurred_at)}
                                required
                              />
                              <button className="button-secondary" type="submit" disabled={busy}>
                                Update
                              </button>
                            </form>
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {section === "Branches" && (
        <>
          {role === "super_admin" && (
            <section className="workspace-form-section" aria-label="Create hostel">
              <h3 className="workspace-subheading">Create hostel and admin</h3>
              <form
                className="workspace-form"
                onSubmit={(event) =>
                  void submitWorkspaceAction(event, handleCreateHostel, "Hostel and admin created.")
                }
              >
                <label>Hostel name<input name="hostel_name" minLength={1} maxLength={120} required /></label>
                <label>Admin username<input name="admin_username" minLength={3} maxLength={40} autoComplete="username" required /></label>
                <label>Admin email (optional)<input name="admin_email" type="email" autoComplete="email" /></label>
                <label>Admin temporary password<input name="admin_password" type="password" minLength={12} maxLength={128} autoComplete="new-password" required /></label>
                <button className="button-primary" type="submit" disabled={busy}>
                  {busy ? "Creating…" : "Create hostel"}
                </button>
              </form>
            </section>
          )}

          {canManageBranches && (
            <section className="workspace-form-section" aria-label="Create branch">
              <h3 className="workspace-subheading">Create branch and manager</h3>
              {hostels.length === 0 ? (
                <p className="workspace-message">Create a hostel before adding a branch.</p>
              ) : (
                <form
                  className="workspace-form"
                  onSubmit={(event) =>
                    void submitWorkspaceAction(event, handleCreateBranch, "Branch and manager created.")
                  }
                >
                  <label>Hostel
                    <select name="hostel_id" defaultValue="" required>
                      <option value="" disabled>Select a hostel</option>
                      {hostels.map((hostel) => (
                        <option key={hostel.id} value={hostel.id}>{hostel.name}</option>
                      ))}
                    </select>
                  </label>
                  <label>Branch name<input name="branch_name" minLength={1} maxLength={120} required /></label>
                  <label>Address (optional)<input name="branch_address" maxLength={500} /></label>
                  <label>Manager username<input name="manager_username" minLength={3} maxLength={40} autoComplete="username" required /></label>
                  <label>Manager email (optional)<input name="manager_email" type="email" autoComplete="email" /></label>
                  <label>Manager temporary password<input name="manager_password" type="password" minLength={12} maxLength={128} autoComplete="new-password" required /></label>
                  <button className="button-primary" type="submit" disabled={busy}>
                    {busy ? "Creating…" : "Create branch"}
                  </button>
                </form>
              )}
            </section>
          )}

          {role === "super_admin" && hostels.length > 0 && (
            <ul className="workspace-list" aria-label="Hostels">
              {hostels.map((hostel) => (
                <li key={hostel.id}>
                  <strong>{hostel.name}</strong>
                  <span>Admin account #{hostel.owner_user_id}</span>
                </li>
              ))}
            </ul>
          )}

          <h3 className="workspace-subheading">Branches</h3>
          {branches.length === 0 ? (
            <p className="workspace-message">No branches are available to this account.</p>
          ) : (
            <ul className="workspace-list">
              {branches.map((branch) => (
                <li key={branch.id}>
                  <strong>{branch.name}</strong>
                  <span>{branch.address || "No address provided"} · Manager #{branch.manager_user_id}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {section === "Residents" && (
        <>
          {canManageRooms && (
            <section className="workspace-form-section" aria-label="Create student">
              <h3 className="workspace-subheading">Add student</h3>
              {branches.length === 0 ? (
                <p className="workspace-message">Create or assign a branch before adding students.</p>
              ) : (
                <form
                  className="workspace-form"
                  onSubmit={(event) =>
                    void submitWorkspaceAction(event, handleCreateStudent, "Student account created.")
                  }
                >
                  <label>Branch
                    <select name="branch_id" defaultValue="" required>
                      <option value="" disabled>Select a branch</option>
                      {branches.map((branch) => (
                        <option key={branch.id} value={branch.id}>{branch.name}</option>
                      ))}
                    </select>
                  </label>
                  <label>Student username<input name="student_username" minLength={3} maxLength={40} autoComplete="username" required /></label>
                  <label>Display name (optional)<input name="student_nickname" maxLength={40} /></label>
                  <label>Email (optional)<input name="student_email" type="email" autoComplete="email" /></label>
                  <label>Student temporary password<input name="student_password" type="password" minLength={12} maxLength={128} autoComplete="new-password" required /></label>
                  <button className="button-primary" type="submit" disabled={busy}>
                    {busy ? "Creating…" : "Create student"}
                  </button>
                </form>
              )}
            </section>
          )}

          <h3 className="workspace-subheading">Students</h3>
          {students.length === 0 ? (
            <p className="workspace-message">No students are available to this account.</p>
          ) : (
            <ul className="workspace-list">
              {students.map((student) => (
                <li key={student.user_id}>
                  <strong>{student.nickname || student.username}</strong>
                  <span>{student.username} · Branch #{student.branch_id}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {(section === "Rooms" || section === "My room" || section === "My student") && (
        <>
        <h3 className="workspace-subheading">
          {section === "My room" ? "Assigned room and bed" : section === "My student" ? "Linked students' rooms" : "Rooms"}
        </h3>
        {section === "Rooms" && canManageRooms && (
          <label className="workspace-action" htmlFor="room-occupancy-filter">
            Show rooms
            <select
              id="room-occupancy-filter"
              value={occupancyFilter}
              onChange={(event) => {
                const value = event.target.value;
                if (
                  value === "empty" ||
                  value === "partially_occupied" ||
                  value === "full"
                ) {
                  setOccupancyFilter(value);
                } else {
                  setOccupancyFilter("all");
                }
              }}
            >
              <option value="all">All occupancy states</option>
              <option value="empty">Empty</option>
              <option value="partially_occupied">Space available</option>
              <option value="full">Full</option>
            </select>
          </label>
        )}
        {section === "Rooms" && canManageRooms && (
          <section className="workspace-form-section" aria-label="Create room">
            <h3 className="workspace-subheading">Create room and beds</h3>
            {branches.length === 0 ? (
              <p className="workspace-message">Create or assign a branch before adding rooms.</p>
            ) : (
              <form
                className="workspace-form"
                onSubmit={(event) =>
                  void submitWorkspaceAction(event, handleCreateRoom, "Room and beds created.")
                }
              >
                <label>Branch
                  <select name="branch_id" defaultValue="" required>
                    <option value="" disabled>Select a branch</option>
                    {branches.map((branch) => (
                      <option key={branch.id} value={branch.id}>{branch.name}</option>
                    ))}
                  </select>
                </label>
                <label>Room number<input name="room_number" minLength={1} maxLength={40} required /></label>
                <label>Floor (optional)<input name="floor" maxLength={40} /></label>
                <label className="workspace-form-wide">Bed labels (comma or newline separated)
                  <textarea name="bed_labels" rows={2} placeholder="A, B, C" required />
                </label>
                <button className="button-primary" type="submit" disabled={busy}>
                  {busy ? "Creating…" : "Create room"}
                </button>
              </form>
            )}
          </section>
        )}
        {rooms.length === 0 ? (
          <p className="workspace-message">
            {section === "Rooms" && occupancyFilter !== "all"
              ? "No rooms match this occupancy filter."
              : "No rooms are available to this account."}
          </p>
        ) : (
          <ul className="workspace-list">
            {rooms.map((room) => (
              <li key={room.id}>
                <strong>Room {room.room_number}{room.floor ? ` · Floor ${room.floor}` : ""}</strong>
                {room.capacity !== null && room.occupied_beds !== null && room.available_beds !== null && (
                  <span>
                    {room.occupancy_status === "empty"
                      ? "Empty"
                      : room.occupancy_status === "full"
                        ? "Full"
                        : "Space available"}
                    {" · "}{room.occupied_beds}/{room.capacity} beds occupied
                    {" · "}{room.available_beds} available
                  </span>
                )}
                <span>
                  {room.beds.map((bed) => `Bed ${bed.label}${bed.student_user_id ? ` · Student ${bed.student_user_id}` : " · Available"}`).join(" | ")}
                </span>
                {canManageRooms && room.beds.map((bed) => (
                  <div className="workspace-bed-actions" key={bed.id}>
                    {bed.student_user_id !== null ? (
                      <span>Bed {bed.label} is assigned to student #{bed.student_user_id}</span>
                    ) : (
                      <form
                        className="workspace-inline-form"
                        aria-label={`Assign a student to bed ${bed.label} in room ${room.room_number}`}
                        onSubmit={(event) => void handleAssignBed(event, bed.id)}
                      >
                        <label>Assign bed {bed.label}
                          <select name="student_user_id" defaultValue="" required>
                            <option value="" disabled>Select a student</option>
                            {students
                              .filter((student) => student.branch_id === room.branch_id)
                              .map((student) => (
                                <option key={student.user_id} value={student.user_id}>
                                  {student.nickname || student.username}
                                </option>
                              ))}
                          </select>
                        </label>
                        <button className="button-secondary" type="submit" disabled={busy || students.every((student) => student.branch_id !== room.branch_id)}>
                          Assign
                        </button>
                      </form>
                    )}
                  </div>
                ))}
                {canManageRooms && (
                  <form
                    className="workspace-inline-form"
                    aria-label={`Add bed to room ${room.room_number}`}
                    onSubmit={(event) => void handleAddBed(event, room.id)}
                  >
                    <label>Add bed to room {room.room_number}
                      <input name="bed_label" minLength={1} maxLength={40} required />
                    </label>
                    <button className="button-secondary" type="submit" disabled={busy}>
                      Add bed
                    </button>
                  </form>
                )}
              </li>
            ))}
          </ul>
        )}
        </>
      )}
    </section>
  );
}

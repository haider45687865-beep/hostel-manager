"use client";

import { FormEvent } from "react";
import { RoomSummary, StudentSummary } from "@/services/api";

interface RoomInventoryProps {
  rooms: RoomSummary[];
  students: StudentSummary[];
  canManageRooms: boolean;
  busy: boolean;
  onAssignBed: (event: FormEvent<HTMLFormElement>, bedId: number) => void;
  onAddBed: (event: FormEvent<HTMLFormElement>, roomId: number) => void;
}

export default function RoomInventory({
  rooms,
  students,
  canManageRooms,
  busy,
  onAssignBed,
  onAddBed,
}: RoomInventoryProps) {
  return (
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
          <details className="workspace-room-details">
            <summary>Beds and actions ({room.beds.length})</summary>
            <ul className="workspace-bed-list">
              {room.beds.map((bed) => (
                <li key={bed.id}>
                  <strong>Bed {bed.label}</strong>
                  {!canManageRooms && (
                    <span>
                      {bed.student_user_id !== null
                        ? `Assigned to student #${bed.student_user_id}`
                        : "Available"}
                    </span>
                  )}
                  {canManageRooms && (
                    <div className="workspace-bed-actions">
                      {bed.student_user_id !== null ? (
                        <span>Assigned to student #{bed.student_user_id}</span>
                      ) : (
                        <form
                          className="workspace-inline-form"
                          aria-label={`Assign a student to bed ${bed.label} in room ${room.room_number}`}
                          onSubmit={(event) => onAssignBed(event, bed.id)}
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
                          <button
                            className="button-secondary"
                            type="submit"
                            disabled={busy || students.every((student) => student.branch_id !== room.branch_id)}
                          >
                            Assign
                          </button>
                        </form>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
            {canManageRooms && (
              <form
                className="workspace-inline-form"
                aria-label={`Add bed to room ${room.room_number}`}
                onSubmit={(event) => onAddBed(event, room.id)}
              >
                <label>Add bed to room {room.room_number}
                  <input name="bed_label" minLength={1} maxLength={40} required />
                </label>
                <button className="button-secondary" type="submit" disabled={busy}>
                  Add bed
                </button>
              </form>
            )}
          </details>
        </li>
      ))}
    </ul>
  );
}

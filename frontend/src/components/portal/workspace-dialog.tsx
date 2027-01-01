"use client";

import { ReactNode } from "react";

interface WorkspaceDialogProps {
  title: string;
  children: ReactNode;
  onClose: () => void;
}

export default function WorkspaceDialog({ title, children, onClose }: WorkspaceDialogProps) {
  return (
    <div className="workspace-dialog-scrim">
      <div className="workspace-dialog" role="dialog" aria-modal="true" aria-label={title}>
        <header className="workspace-dialog-header">
          <h3>{title}</h3>
          <button className="text-button" type="button" onClick={onClose}>
            Close
          </button>
        </header>
        {children}
      </div>
    </div>
  );
}

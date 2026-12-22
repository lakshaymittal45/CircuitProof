import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { authState, mockAuth, mockSignOut, mockSyncFirebaseSession } = vi.hoisted(() => ({
  authState: {
    observer: null as null | ((user: unknown) => void),
  },
  mockAuth: { currentUser: null as unknown },
  mockSignOut: vi.fn(),
  mockSyncFirebaseSession: vi.fn(),
}));

vi.mock("firebase/auth", () => ({
  GoogleAuthProvider: class {
    setCustomParameters() {}
  },
  browserLocalPersistence: {},
  onAuthStateChanged: vi.fn((_auth, observer) => {
    authState.observer = observer;
    observer(null);
    return vi.fn();
  }),
  setPersistence: vi.fn(),
  signInWithPopup: vi.fn(),
  signInWithRedirect: vi.fn(),
  signOut: mockSignOut,
}));

vi.mock("../lib/firebase", () => ({
  auth: mockAuth,
  firebaseConfigured: true,
}));

vi.mock("../services/api", () => ({
  api: { syncFirebaseSession: mockSyncFirebaseSession },
}));

import { AuthProvider, useAuth } from "./AuthContext";

function AuthStateProbe() {
  const { firebaseUser, profile, loading, logout } = useAuth();
  return (
    <div>
      <span>{loading ? "loading" : firebaseUser ? `signed-in:${profile?.firebase_uid}` : "signed-out"}</span>
      <button onClick={() => void logout()}>Logout</button>
    </div>
  );
}

describe("Firebase auth session lifecycle", () => {
  beforeEach(() => {
    authState.observer = null;
    mockAuth.currentUser = null;
    mockSignOut.mockReset().mockResolvedValue(undefined);
    mockSyncFirebaseSession.mockReset().mockResolvedValue({
      user: { firebase_uid: "restored-firebase-uid" },
    });
    localStorage.clear();
  });

  it("restores a Firebase user only after the backend profile sync succeeds", async () => {
    localStorage.setItem("circuitproof.access_token", "obsolete-token");
    render(
      <AuthProvider>
        <AuthStateProbe />
      </AuthProvider>,
    );
    expect(await screen.findByText("signed-out")).toBeInTheDocument();
    expect(localStorage.getItem("circuitproof.access_token")).toBeNull();

    const restoredUser = { getIdToken: vi.fn().mockResolvedValue("fresh-id-token") };
    act(() => {
      mockAuth.currentUser = restoredUser;
      authState.observer?.(restoredUser);
    });

    expect(await screen.findByText("signed-in:restored-firebase-uid")).toBeInTheDocument();
    expect(mockSyncFirebaseSession).toHaveBeenCalledOnce();
  });

  it("signs out of Firebase and clears the authenticated profile", async () => {
    render(
      <AuthProvider>
        <AuthStateProbe />
      </AuthProvider>,
    );
    const restoredUser = { getIdToken: vi.fn().mockResolvedValue("fresh-id-token") };
    act(() => {
      mockAuth.currentUser = restoredUser;
      authState.observer?.(restoredUser);
    });
    await screen.findByText("signed-in:restored-firebase-uid");

    fireEvent.click(screen.getByRole("button", { name: "Logout" }));

    await waitFor(() => expect(screen.getByText("signed-out")).toBeInTheDocument());
    expect(mockSignOut).toHaveBeenCalledWith(mockAuth);
  });
});

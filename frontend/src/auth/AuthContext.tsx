import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import {
  GoogleAuthProvider,
  browserLocalPersistence,
  onAuthStateChanged,
  setPersistence,
  signInWithPopup,
  signInWithRedirect,
  signOut,
  type User as FirebaseUser,
  type UserCredential,
} from "firebase/auth";
import { auth, firebaseConfigured } from "../lib/firebase";
import { api } from "../services/api";

interface AuthContextValue {
  firebaseUser: FirebaseUser | null;
  profile: any | null;
  sessionError: string | null;
  loading: boolean;
  firebaseConfigured: boolean;
  signInWithGoogle: () => Promise<UserCredential>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [firebaseUser, setFirebaseUser] = useState<FirebaseUser | null>(null);
  const [profile, setProfile] = useState<any | null>(null);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!auth) {
      setLoading(false);
      return;
    }
    let active = true;
    let sessionVersion = 0;
    localStorage.removeItem("circuitproof.access_token");
    const unsubscribe = onAuthStateChanged(auth, (user) => {
      const version = ++sessionVersion;
      setLoading(true);
      setFirebaseUser(null);
      setProfile(null);
      setSessionError(null);
      if (!user) {
        setLoading(false);
        return;
      }
      void api.syncFirebaseSession().then(({ user: syncedProfile }) => {
        if (active && version === sessionVersion) {
          setFirebaseUser(user);
          setProfile(syncedProfile);
        }
      }).catch((error: unknown) => {
        const message = error instanceof Error
          ? error.message
          : "The backend could not verify the Firebase session.";
        if (active && version === sessionVersion) {
          setSessionError(message);
          console.error("CircuitProof Firebase session failed:", message);
        }
      }).finally(() => {
        if (active && version === sessionVersion) setLoading(false);
      });
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, []);

  const signInWithGoogle = async () => {
    if (!auth) {
      throw new Error("Firebase is not configured. Add the VITE_FIREBASE_* values to frontend/.env.local.");
    }
    await setPersistence(auth, browserLocalPersistence);
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: "select_account" });
    try {
      return await signInWithPopup(auth, provider);
    } catch (error: any) {
      if (error?.code === "auth/popup-blocked") {
        await signInWithRedirect(auth, provider);
        return Promise.reject(error);
      }
      throw error;
    }
  };

  const logout = async () => {
    try {
      if (auth) await signOut(auth);
    } finally {
      localStorage.removeItem("circuitproof.access_token");
      setFirebaseUser(null);
      setProfile(null);
      setSessionError(null);
    }
  };

  const value = useMemo(
    () => ({ firebaseUser, profile, sessionError, loading, firebaseConfigured, signInWithGoogle, logout }),
    [firebaseUser, profile, sessionError, loading],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
};

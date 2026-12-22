import React, { useEffect, useRef, useState } from "react";
import { ArrowLeft, Phone, ShieldCheck } from "lucide-react";
import {
  RecaptchaVerifier,
  signInWithPhoneNumber,
  type ConfirmationResult,
} from "firebase/auth";
import { auth, firebaseConfigured } from "../../lib/firebase";
import { useAuth } from "../../auth/AuthContext";

export const AuthPage: React.FC<{ onAuthenticated: () => void; onBack?: () => void }> = ({ onAuthenticated, onBack }) => {
  const { signInWithGoogle, sessionError } = useAuth();
  const [method, setMethod] = useState<"google" | "phone">("google");
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [confirmation, setConfirmation] = useState<ConfirmationResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [resendSeconds, setResendSeconds] = useState(0);
  const recaptchaRef = useRef<HTMLDivElement>(null);
  const verifierRef = useRef<RecaptchaVerifier | null>(null);

  useEffect(() => {
    if (!resendSeconds) return;
    const timer = window.setInterval(() => {
      setResendSeconds((value) => value > 0 ? value - 1 : 0);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [resendSeconds]);

  const googleSignIn = async () => {
    setBusy(true);
    setError("");
    try {
      await signInWithGoogle();
      onAuthenticated();
    } catch (e: any) {
      if (e?.code === "auth/popup-closed-by-user" || e?.code === "auth/cancelled-popup-request") {
        setError("Sign-in was cancelled. You can try again.");
      } else if (e?.code === "auth/popup-blocked") {
        setError("Your browser blocked the sign-in popup. CircuitProof will try redirect sign-in.");
      } else if (e?.code === "auth/unauthorized-domain") {
        setError("This domain is not authorized in Firebase Authentication.");
      } else if (e?.code?.startsWith("auth/invalid")) {
        setError("The Firebase configuration or sign-in credential is invalid.");
      } else {
        setError(e instanceof Error ? e.message : "Google sign-in failed.");
      }
    } finally {
      setBusy(false);
    }
  };

  const sendOtp = async (event?: React.FormEvent) => {
    event?.preventDefault();
    if (!auth) {
      setError("Firebase Authentication is not configured.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      if (!verifierRef.current) {
        verifierRef.current = new RecaptchaVerifier(auth, recaptchaRef.current!, {
          size: "normal",
        });
        await verifierRef.current.render();
      }
      const result = await signInWithPhoneNumber(auth, phone, verifierRef.current);
      setConfirmation(result);
      setResendSeconds(60);
    } catch (e: any) {
      verifierRef.current?.clear();
      verifierRef.current = null;
      setError(e?.code === "auth/invalid-phone-number"
        ? "Enter a valid international phone number, for example +1 555 123 4567."
        : e instanceof Error ? e.message : "Could not send the verification code.");
    } finally {
      setBusy(false);
    }
  };

  const verifyOtp = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!confirmation) return;
    setBusy(true);
    setError("");
    try {
      await confirmation.confirm(otp);
      onAuthenticated();
    } catch (e: any) {
      setError(e?.code === "auth/invalid-verification-code"
        ? "The verification code is invalid or expired."
        : e instanceof Error ? e.message : "Could not verify the code.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="grid min-h-screen place-items-center bg-slate-950 px-4 py-10 text-slate-100">
      <section className="w-full max-w-md space-y-5 rounded-2xl border border-slate-800 bg-slate-900 p-7 shadow-2xl">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-xs font-bold uppercase tracking-[0.2em] text-sky-400">CircuitProof</div>
            <h1 className="mt-2 text-2xl font-semibold">Welcome to CircuitProof</h1>
            <p className="mt-1 text-sm text-slate-400">Sign in to your engineering workspace.</p>
          </div>
          {onBack && <button type="button" onClick={onBack} className="rounded-lg p-2 text-slate-400 hover:bg-slate-800" aria-label="Back"><ArrowLeft className="h-5 w-5" /></button>}
        </div>

        {(error || sessionError) && <div role="alert" className="rounded-lg border border-red-800 bg-red-950 p-3 text-sm text-red-200">{error || sessionError}</div>}

        {!firebaseConfigured && (
          <div className="rounded-lg border border-amber-800 bg-amber-950/50 p-3 text-xs text-amber-200">
            Firebase web configuration is missing. Paste the registered Web App values into <code>frontend/.env.local</code>.
          </div>
        )}

        <button
          type="button"
          disabled={busy || !firebaseConfigured}
          onClick={googleSignIn}
          className="flex w-full items-center justify-center gap-3 rounded-lg border border-slate-700 bg-white px-4 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span className="grid h-5 w-5 place-items-center rounded-full border border-slate-300 text-xs font-bold text-sky-600">G</span>
          {busy ? "Connecting..." : "Continue with Google"}
        </button>

        <div className="flex items-center gap-3 text-[10px] uppercase tracking-wider text-slate-500"><span className="h-px flex-1 bg-slate-800" />or<span className="h-px flex-1 bg-slate-800" /></div>

        <button
          type="button"
          onClick={() => { setMethod(method === "phone" ? "google" : "phone"); setError(""); setConfirmation(null); }}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 px-4 py-3 text-sm font-semibold text-slate-300 hover:bg-slate-800"
        >
          <Phone className="h-4 w-4" />Continue with Phone Number
        </button>

        {method === "phone" && (
          confirmation ? (
            <form onSubmit={verifyOtp} className="space-y-3">
              <div className="flex items-center gap-2 rounded-lg border border-sky-900 bg-sky-950/50 p-3 text-xs text-sky-200"><ShieldCheck className="h-4 w-4" />Code sent to {phone}</div>
              <input required inputMode="numeric" value={otp} onChange={(e) => setOtp(e.target.value)} placeholder="6-digit code" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-3 text-center text-lg tracking-[0.35em]" />
              <button disabled={busy} className="w-full rounded-lg bg-sky-600 px-4 py-3 text-sm font-semibold disabled:opacity-50">{busy ? "Verifying..." : "Verify code"}</button>
              <button type="button" disabled={resendSeconds > 0} onClick={() => void sendOtp()} className="w-full text-xs text-sky-400 disabled:text-slate-500">{resendSeconds > 0 ? `Resend available in ${resendSeconds}s` : "Resend code"}</button>
            </form>
          ) : (
            <form onSubmit={sendOtp} className="space-y-3">
              <input required value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+1 555 123 4567" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-3 text-sm" />
              <div ref={recaptchaRef} />
              <button disabled={busy} className="w-full rounded-lg bg-sky-600 px-4 py-3 text-sm font-semibold disabled:opacity-50">{busy ? "Sending..." : "Send verification code"}</button>
            </form>
          )
        )}

        <p className="text-center text-[11px] leading-5 text-slate-500">
          By continuing, you agree to the <a className="text-sky-400 hover:underline" href="/terms">Terms</a> and <a className="text-sky-400 hover:underline" href="/privacy">Privacy Policy</a>.
        </p>
      </section>
    </main>
  );
};

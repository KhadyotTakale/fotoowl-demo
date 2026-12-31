"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** Says nothing while all is well, and speaks up when the app cannot be reached. */
export function BackendStatus() {
  const [connected, setConnected] = useState(true);

  useEffect(() => {
    let active = true;
    const check = () =>
      api<{ status: string }>("/health", { signal: AbortSignal.timeout(3000) })
        .then((body) => body.status === "ok")
        .catch(() => false)
        .then((result) => active && setConnected(result));
    check();
    const timer = setInterval(check, 5000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  if (connected) return null;
  return (
    <p
      role="alert"
      className="mt-2 rounded-2xl bg-navy px-5 py-3 text-center text-sm text-surface"
    >
      The backend is not running. This page continues by itself once it is back.
    </p>
  );
}

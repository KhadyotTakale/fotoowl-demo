"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export function BackendStatus() {
  const [connected, setConnected] = useState<boolean | null>(null);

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

  return (
    <p role="status" className="flex items-center gap-2.5 text-sm text-quiet">
      <span
        aria-hidden
        className={`size-2 rounded-full ${
          connected === null
            ? "bg-line"
            : connected
              ? "bg-emerald-600"
              : "bg-red-600"
        }`}
      />
      {connected === null
        ? "Checking the backend"
        : connected
          ? "Backend connected"
          : "Backend not reachable"}
    </p>
  );
}

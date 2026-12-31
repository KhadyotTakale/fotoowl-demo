import { connection } from "next/server";
import { Suspense } from "react";
import { isBackendConnected } from "@/lib/backend";

async function BackendStatus() {
  // Check on every visit, not once when the app is built.
  await connection();
  const connected = await isBackendConnected();

  return (
    <p role="status" className="flex items-center gap-3">
      <span
        aria-hidden
        className={`size-2 rounded-full ${connected ? "bg-emerald-600" : "bg-red-600"}`}
      />
      {connected ? "Backend connected" : "Backend not reachable"}
    </p>
  );
}

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-6 px-6">
      <h1 className="text-center text-4xl font-light tracking-tight">
        AI Wedding Album Maker
      </h1>
      <Suspense fallback={<p role="status">Checking the backend</p>}>
        <BackendStatus />
      </Suspense>
    </main>
  );
}

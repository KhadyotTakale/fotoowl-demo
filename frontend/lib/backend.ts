const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

/** Ask the backend if it is running. Any error or a slow answer counts as "no". */
export async function isBackendConnected(): Promise<boolean> {
  try {
    const response = await fetch(`${BACKEND_URL}/health`, {
      signal: AbortSignal.timeout(3000),
    });
    if (!response.ok) return false;
    const body = await response.json();
    return body?.status === "ok";
  } catch {
    return false;
  }
}

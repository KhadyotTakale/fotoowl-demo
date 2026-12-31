"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Progress } from "@/components/progress";
import { Results } from "@/components/results";
import { Problem } from "@/components/ui";
import { type AlbumStatus, type Photo, api, messageOf } from "@/lib/api";

/** Follows the work, and opens the album by itself when it is made for the first time. */
export function AlbumView({ albumId }: { albumId: string }) {
  const [status, setStatus] = useState<AlbumStatus | null>(null);
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const [round, setRound] = useState(0);
  const router = useRouter();
  const making = useRef(false);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    let seen = "";

    async function check() {
      try {
        let next = await api<AlbumStatus>(`/albums/${albumId}/status`);
        if (next.state === "ready" && !next.has_album) {
          making.current = true;
          next = await api<AlbumStatus>(`/albums/${albumId}/build`, {
            method: "POST",
          });
        }
        // The photo details only change when a step is finished.
        const now = `${next.state} ${next.done_steps.join()}`;
        const found =
          now !== seen && next.done_steps.includes("clean")
            ? await api<Photo[]>(`/albums/${albumId}/photos`)
            : null;
        if (!active) return;
        if (next.state === "ready" && making.current) {
          making.current = false; // Next.js keeps this screen, and the user may come back
          router.replace(`/albums/${albumId}/book`);
          return;
        }
        seen = now;
        setStatus(next);
        if (found) setPhotos(found);
        setProblem(null);
        if (next.state === "running") timer = setTimeout(check, 500);
      } catch (error) {
        if (!active) return;
        setProblem(messageOf(error));
        timer = setTimeout(check, 3000);
      }
    }
    check();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [albumId, round, router]);

  async function start(work: "rerun" | "build") {
    try {
      await api(`/albums/${albumId}/${work}`, { method: "POST" });
      making.current = true;
      setRound(round + 1);
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <div className="space-y-8">
      <Problem>{problem}</Problem>
      {status && status.state !== "ready" && (
        <Progress
          albumId={albumId}
          status={status}
          photos={photos}
          onTryAgain={() => start("rerun")}
        />
      )}
      {status?.state === "ready" && (
        <Results
          albumId={albumId}
          photos={photos}
          skipped={status.skipped}
          outdated={status.outdated}
          onUpdateAlbum={() => start("build")}
          onChange={(changed) =>
            setPhotos((old) =>
              old.map((photo) => (photo.id === changed.id ? changed : photo)),
            )
          }
        />
      )}
    </div>
  );
}

"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Progress } from "@/components/progress";
import { Results } from "@/components/results";
import { type AlbumStatus, type Photo, api, messageOf } from "@/lib/api";

export function AlbumView({ albumId }: { albumId: string }) {
  const [status, setStatus] = useState<AlbumStatus | null>(null);
  const [photos, setPhotos] = useState<Photo[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;

    async function check() {
      try {
        const next = await api<AlbumStatus>(`/albums/${albumId}/status`);
        const found =
          next.state === "ready"
            ? await api<Photo[]>(`/albums/${albumId}/photos`)
            : null;
        if (!active) return;
        setStatus(next);
        setPhotos(found);
        setProblem(null);
        if (next.state === "running") timer = setTimeout(check, 700);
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
  }, [albumId, round]);

  async function tryAgain() {
    try {
      await api(`/albums/${albumId}/rerun`, { method: "POST" });
      setRound(round + 1);
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <div className="space-y-12">
      <Link href="/" className="text-sm text-quiet hover:text-ink">
        New album
      </Link>
      {problem && (
        <p role="alert" className="text-henna">
          {problem}
        </p>
      )}
      {status && status.state !== "ready" && (
        <Progress status={status} onTryAgain={tryAgain} />
      )}
      {status && photos && (
        <Results
          albumId={albumId}
          photos={photos}
          skipped={status.skipped}
          onChange={(changed) =>
            setPhotos(photos.map((old) => (old.id === changed.id ? changed : old)))
          }
        />
      )}
    </div>
  );
}

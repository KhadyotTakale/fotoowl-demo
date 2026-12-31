"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Progress } from "@/components/progress";
import { Results } from "@/components/results";
import { type AlbumStatus, type Photo, api, messageOf } from "@/lib/api";

export function AlbumView({ albumId }: { albumId: string }) {
  const [status, setStatus] = useState<AlbumStatus | null>(null);
  const [photos, setPhotos] = useState<Photo[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [round, setRound] = useState(0);
  const router = useRouter();
  const making = useRef(false);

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
        if (next.state === "ready" && making.current) {
          router.push(`/albums/${albumId}/book`);
          return;
        }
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
  }, [albumId, round, router]);

  async function start(work: "rerun" | "build") {
    try {
      await api(`/albums/${albumId}/${work}`, { method: "POST" });
      making.current = work === "build" || status?.step === "build";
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
        <Progress status={status} onTryAgain={() => start("rerun")} />
      )}
      {status && photos && (
        <Results
          albumId={albumId}
          photos={photos}
          skipped={status.skipped}
          onMakeAlbum={() => start("build")}
          onChange={(changed) =>
            setPhotos(photos.map((old) => (old.id === changed.id ? changed : old)))
          }
        />
      )}
    </div>
  );
}

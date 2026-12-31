"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, Icon, Problem, look } from "@/components/ui";
import { type Sample, api, messageOf } from "@/lib/api";

export function UploadForm() {
  const router = useRouter();
  const [busy, setBusy] = useState<"upload" | "sample" | null>(null);
  const [dragging, setDragging] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [sample, setSample] = useState<Sample | null>(null);

  useEffect(() => {
    api<Sample>("/sample")
      .then(setSample)
      .catch(() => setSample(null));
    // Next.js keeps this screen while an album is open. Unlock it for the next visit.
    return () => setBusy(null);
  }, []);

  async function start(kind: "upload" | "sample", path: string, body?: FormData) {
    if (busy) return;
    setBusy(kind);
    setProblem(null);
    try {
      const album = await api<{ album_id: string }>(path, {
        method: "POST",
        body,
      });
      router.push(`/albums/${album.album_id}`);
    } catch (error) {
      setProblem(messageOf(error));
      setBusy(null);
    }
  }

  function upload(files: FileList | null) {
    if (!files?.length) return;
    const body = new FormData();
    for (const file of files) body.append("file", file);
    start("upload", "/albums", body);
  }

  return (
    <div className="space-y-5">
      <label
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          upload(event.dataTransfer.files);
        }}
        className={`flex cursor-pointer flex-col items-center gap-5 rounded-3xl border-2 border-dashed px-8 py-10 shadow-card transition focus-within:border-navy ${
          dragging
            ? "border-gold bg-gold-soft/30"
            : "border-ink/15 bg-surface hover:border-gold"
        }`}
      >
        <span className={look.primary}>
          {busy === "upload" ? "Uploading…" : "Choose photos"}
          <Icon name="upload" />
        </span>
        <span className="text-quiet">
          or drop them here. JPG, PNG or one ZIP, up to 500 photos
        </span>
        <input
          type="file"
          multiple
          accept=".zip,.jpg,.jpeg,.png"
          aria-label="Choose photos"
          disabled={busy !== null}
          className="sr-only"
          onChange={(event) => {
            upload(event.target.files);
            event.target.value = "";
          }}
        />
      </label>
      {sample && sample.photos > 0 && (
        <Button
          kind="text"
          disabled={busy !== null}
          onClick={() => start("sample", "/sample")}
        >
          {busy === "sample"
            ? "Opening the sample…"
            : `No photos at hand? Try a real wedding with ${sample.photos} photos`}
        </Button>
      )}
      <Problem>{problem}</Problem>
    </div>
  );
}

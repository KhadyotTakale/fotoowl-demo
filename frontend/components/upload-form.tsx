"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, messageOf } from "@/lib/api";

export function UploadForm() {
  const router = useRouter();
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function upload(file: File | undefined) {
    if (!file || uploading) return;
    setUploading(true);
    setProblem(null);
    const body = new FormData();
    body.append("file", file);
    try {
      const album = await api<{ album_id: string }>("/albums", {
        method: "POST",
        body,
      });
      router.push(`/albums/${album.album_id}`);
    } catch (error) {
      setProblem(messageOf(error));
      setUploading(false);
    }
  }

  return (
    <div className="space-y-3">
      <label
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          upload(event.dataTransfer.files[0]);
        }}
        className={`flex cursor-pointer flex-col items-start gap-4 border p-8 transition-colors focus-within:border-henna sm:flex-row sm:items-center sm:justify-between ${
          dragging ? "border-henna bg-henna/5" : "border-line"
        }`}
      >
        <span>
          <span className="block text-lg">Drop a ZIP of photos here</span>
          <span className="text-sm text-quiet">JPG or PNG, up to 500 photos</span>
        </span>
        <span className="bg-ink px-6 py-3 text-paper">
          {uploading ? "Uploading…" : "Choose ZIP"}
        </span>
        <input
          type="file"
          accept=".zip,application/zip"
          disabled={uploading}
          className="sr-only"
          onChange={(event) => {
            upload(event.target.files?.[0]);
            event.target.value = "";
          }}
        />
      </label>
      {problem && (
        <p role="alert" className="text-henna">
          {problem}
        </p>
      )}
    </div>
  );
}

"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Spread } from "@/components/spread";
import { type Album, api, messageOf } from "@/lib/api";

/** One album page and nothing else, so it can be saved as a picture. */
export function PrintPage({
  albumId,
  number,
}: {
  albumId: string;
  number: number;
}) {
  const [album, setAlbum] = useState<Album | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const size =
    useSearchParams().get("photos") === "original" ? "original" : "image";

  useEffect(() => {
    api<Album>(`/albums/${albumId}`)
      .then(setAlbum)
      .catch((error) => setProblem(messageOf(error)));
  }, [albumId]);

  const page = album?.pages.find((item) => item.page === number);
  if (page)
    return <Spread albumId={albumId} page={page} fold={false} size={size} />;
  return <p>{problem ?? (album ? "Page not found" : "")}</p>;
}

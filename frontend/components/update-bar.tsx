"use client";

import { useEffect, useState } from "react";
import { Button, Icon } from "@/components/ui";
import { type Album, api } from "@/lib/api";

/** Appears after a correction, so it is always clear how to bring it into the album. */
export function UpdateBar({
  albumId,
  text,
  onUpdate,
}: {
  albumId: string;
  text: string;
  onUpdate: () => void;
}) {
  const [edited, setEdited] = useState(false);

  useEffect(() => {
    api<Album>(`/albums/${albumId}`)
      .then((album) => setEdited(album.version > 1))
      .catch(() => setEdited(false));
  }, [albumId]);

  return (
    <div className="sticky bottom-5 z-20 mx-auto flex w-fit max-w-full animate-arrive flex-wrap items-center justify-center gap-x-5 gap-y-3 rounded-3xl border border-line bg-surface py-3 pr-3 pl-6 shadow-album">
      <p role="status">
        {text}
        {edited && (
          <span className="block text-sm text-quiet">
            All pages are designed again, so your own page changes are
            replaced. You can undo this.
          </span>
        )}
      </p>
      <Button kind="primary" onClick={onUpdate}>
        Update the album <Icon name="arrow" />
      </Button>
    </div>
  );
}

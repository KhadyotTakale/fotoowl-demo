export const CEREMONIES = [
  "haldi",
  "mehndi",
  "shaadi",
  "reception",
  "bidaai",
  "other",
] as const;

export type Ceremony = (typeof CEREMONIES)[number];

export type Photo = {
  id: number;
  file_name: string;
  taken_at: string | null;
  width: number;
  height: number;
  ceremony: Ceremony | null;
  ceremony_score: number | null;
  ceremony_source: "clip" | "trained" | "time" | "user" | null;
  ceremony_scores: Partial<Record<Ceremony, number>>;
  needs_review: boolean;
  repeat_group: number | null;
  is_spare: boolean;
};

export type AlbumStatus = {
  album_id: string;
  state: "running" | "ready" | "failed";
  step: string | null;
  done_steps: string[];
  error: string | null;
  skipped: { file_name: string; reason: string }[];
  has_album: boolean;
  progress: string | null;
  credit: Credit | null;
  outdated: boolean;
};

export type Credit = {
  author: string;
  author_link: string;
  licence: string;
  licence_link: string;
};

export type Sample = {
  photos: number;
  credit: Credit;
  album_id: string | null;
};

/** A change made by clicking. The backend checks it like any other change. */
export type Action =
  | { action: "remove_photo" | "swap_photo" | "make_bigger" | "set_hero"; page: number; photo_id: number }
  | { action: "simplify_page"; page: number };

/** Call the backend. Throws an Error with a message that can be shown to the user. */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new Error("The app cannot be reached. Is it running?");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : "The backend is not answering. Start it and try again.",
    );
  }
  return response.json();
}

export function sendJson(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export function photoUrl(
  albumId: string,
  photoId: number,
  size: "image" | "original" = "image",
): string {
  return `/api/albums/${albumId}/photos/${photoId}/${size}`;
}

/** Start work on a finished album and wait until it is done. */
export async function runJob(
  albumId: string,
  job: "review" | "print",
  onProgress: (progress: string | null) => void,
): Promise<void> {
  await api(`/albums/${albumId}/${job}`, { method: "POST" });
  await follow(albumId, onProgress);
}

/** Wait for work that is already running, for example after a refresh. */
export async function follow(
  albumId: string,
  onProgress: (progress: string | null) => void,
): Promise<void> {
  let status = await api<AlbumStatus>(`/albums/${albumId}/status`);
  while (status.state === "running") {
    onProgress(status.progress);
    await new Promise((done) => setTimeout(done, 700));
    status = await api<AlbumStatus>(`/albums/${albumId}/status`);
  }
  if (status.error) throw new Error(status.error);
}

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export type Box = { x: number; y: number; w: number; h: number };

export type AlbumPage = {
  page: number;
  ceremony: Ceremony;
  title: string;
  template: string;
  photos: number[];
  placements: { photo_id: number; box: Box; crop: Box }[];
  text: Box;
  colour: string;
};

export type Album = {
  album_id: string;
  version: number;
  planned_by: "ai" | "rules";
  pages: AlbumPage[];
};

/** One of the user's albums on the first screen. */
export type AlbumCard = {
  album_id: string;
  photos: number;
  pages: number;
  first_page: AlbumPage | null;
};

export type Look = {
  page: number;
  look: number;
  score: number;
  reason: string;
  fix: string;
  kept: boolean;
  picture: string;
};

export type ChatAnswer = { changed: boolean; reply: string; page: number | null };

export type FaceRef = { photo_id: number; face: number };

export type Person = { id: number; name: string; faces: FaceRef[] };

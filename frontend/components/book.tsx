"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArtDirector } from "@/components/art-director";
import { Chat } from "@/components/chat";
import { PhotoTools } from "@/components/photo-tools";
import { Spread } from "@/components/spread";
import { Button, Icon, type IconName, Problem, look } from "@/components/ui";
import {
  type Action,
  type Album,
  type AlbumStatus,
  type ChatAnswer,
  type Look,
  api,
  follow,
  messageOf,
  runJob,
  sendJson,
} from "@/lib/api";

type Work = "review" | "print" | "change";

function download(address: string) {
  const link = document.createElement("a");
  link.href = address;
  link.download = "album-print.zip";
  link.click();
}

const PRINT_READY =
  "Your print files are ready: one JPG for each page, 36 × 12 inches.";

/** Pages where a later look was kept, which means the art director made them better. */
const improvedPages = (looks: Look[]) =>
  looks.filter((item) => item.kept && item.look > 1).map((item) => item.page);

function reviewReply(looks: Look[], pages: number): string {
  const better = improvedPages(looks);
  if (better.length === 0)
    return "The art director looked at every page and changed nothing.";
  const names =
    better.length === pages
      ? "every page"
      : `page${better.length === 1 ? "" : "s"} ${better.join(", ")}`;
  return `The art director improved ${names}. See why below.`;
}

export function Book({ albumId }: { albumId: string }) {
  const [album, setAlbum] = useState<Album | null>(null);
  const [looks, setLooks] = useState<Look[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const [reply, setReply] = useState<string | null>(null);
  const [work, setWork] = useState<Work | null>(null);
  const [progress, setProgress] = useState<string | null>(null);
  const [current, setCurrent] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const router = useRouter();

  const load = useCallback(async () => {
    const [nextAlbum, nextLooks] = await Promise.all([
      api<Album>(`/albums/${albumId}`),
      api<Look[]>(`/albums/${albumId}/reviews`),
    ]);
    setAlbum(nextAlbum);
    setLooks(nextLooks);
    return reviewReply(nextLooks, nextAlbum.pages.length);
  }, [albumId]);

  useEffect(() => {
    let active = true;

    /** Work may already be running when this page opens, so show the album and follow it. */
    async function open() {
      const status = await api<AlbumStatus>(`/albums/${albumId}/status`);
      if (!active) return;
      if (!status.has_album) {
        router.replace(`/albums/${albumId}`);
        return;
      }
      const running = status.state === "running";
      const job = status.step === "review" || status.step === "print";
      if (!running) return void (await load());
      if (job) {
        await load();
        if (!active) return;
        setWork(status.step === "review" ? "review" : "print");
      }
      try {
        await follow(albumId, (text) => active && setProgress(text));
        const reply = await load();
        if (active && status.step === "review") setReply(reply);
        if (active && status.step === "print") setReply(PRINT_READY);
      } finally {
        if (active && job) {
          setWork(null);
          setProgress(null);
        }
      }
    }
    open().catch((error) => active && setProblem(messageOf(error)));
    return () => {
      active = false;
    };
  }, [albumId, load, router]);

  const last = album ? album.pages.length - 1 : 0;
  const index = Math.min(current, last);

  const goTo = useCallback((next: number) => {
    setCurrent(next);
    setPicked(null);
  }, []);

  useEffect(() => {
    function press(event: KeyboardEvent) {
      if (event.target instanceof HTMLInputElement) return;
      if (event.key === "ArrowRight") goTo(Math.min(index + 1, last));
      if (event.key === "ArrowLeft") goTo(Math.max(index - 1, 0));
      if (event.key === "Escape") setPicked(null);
    }
    window.addEventListener("keydown", press);
    return () => window.removeEventListener("keydown", press);
  }, [goTo, index, last]);

  /** One thing at a time. Says what happened, and never leaves the buttons locked. */
  async function run(kind: Work, task: () => Promise<string>) {
    if (work) return;
    setWork(kind);
    setProblem(null);
    setReply(null);
    try {
      setReply(await task());
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setWork(null);
      setProgress(null);
    }
  }

  async function send(path: "chat" | "change", body: object) {
    let changed = false;
    await run("change", async () => {
      const answer = await api<ChatAnswer>(
        `/albums/${albumId}/${path}`,
        sendJson("POST", { request_id: crypto.randomUUID(), ...body }),
      );
      changed = answer.changed;
      await load(); // also when refused: the album may have changed in another tab
      if (changed) {
        setPicked(null);
        if (answer.page) setCurrent(answer.page - 1);
      }
      return answer.reply;
    });
    return changed;
  }

  const undo = () =>
    run("change", async () => {
      await api(`/albums/${albumId}/undo`, { method: "POST" });
      await load();
      setPicked(null);
      return "Undone.";
    });

  const review = () =>
    run("review", async () => {
      await runJob(albumId, "review", setProgress);
      const reply = await load();
      const seen = await api<Look[]>(`/albums/${albumId}/reviews`);
      setPicked(null);
      setCurrent((now) => (improvedPages(seen)[0] ?? now + 1) - 1);
      return reply;
    });

  const print = () =>
    run("print", async () => {
      await runJob(albumId, "print", setProgress);
      download(`/api/albums/${albumId}/print`);
      return PRINT_READY;
    });

  if (!album)
    return problem ? (
      <Problem>{problem}</Problem>
    ) : (
      <div className="grid aspect-[3/1] w-full animate-pulse place-items-center rounded-2xl bg-ink/5">
        <p className="text-lg text-quiet">Opening the album…</p>
      </div>
    );

  const page = album.pages[index];
  const better = new Set(improvedPages(looks));
  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold tracking-[-0.02em] md:text-[34px]">
          Your album
          <span
            aria-live="polite"
            className="ml-4 text-lg font-normal text-quiet tabular-nums"
          >
            Page {index + 1} of {album.pages.length}
          </span>
        </h1>
        <div className="flex flex-wrap gap-3">
          <Button onClick={undo} disabled={work !== null || album.version < 2}>
            <Icon name="undo" /> Undo
          </Button>
          <Button onClick={review} disabled={work !== null}>
            <Icon name="spark" />
            {work === "review"
              ? (progress ?? "Looking…")
              : "Ask the art director"}
          </Button>
          <Button kind="primary" onClick={print} disabled={work !== null}>
            {work === "print" ? (progress ?? "Preparing…") : "Download for print"}
            <Icon name="download" />
          </Button>
        </div>
      </header>

      <div className="relative">
        <div
          className={`overflow-hidden rounded-md shadow-album transition-opacity ${
            work === "change" ? "opacity-60" : ""
          }`}
        >
          <div key={`${index}-${album.version}`} className="animate-turn">
            <Spread
              albumId={albumId}
              page={page}
              picked={picked}
              onPick={(photoId) =>
                setPicked(picked === photoId ? null : photoId)
              }
            />
          </div>
        </div>
        <Turn side="left" disabled={index === 0} onClick={() => goTo(index - 1)} />
        <Turn
          side="right"
          disabled={index === last}
          onClick={() => goTo(index + 1)}
        />
      </div>

      <div className="flex min-h-13 flex-col items-center justify-center gap-3 text-center">
        {picked !== null && (
          <PhotoTools
            page={page.page}
            photoId={picked}
            busy={work !== null}
            onAction={(action: Action) => send("change", { action })}
            onClose={() => setPicked(null)}
          />
        )}
        <Problem>{problem}</Problem>
        {!problem && (reply || picked === null) && (
          <p role="status" className={reply ? "font-medium" : "text-quiet"}>
            {reply ?? "Click a photo to change it"}
          </p>
        )}
      </div>

      <ol className="flex gap-3 overflow-x-auto px-1 py-2">
        {album.pages.map((item, place) => (
          <li key={item.page} className="w-28 shrink-0">
            <button
              type="button"
              aria-label={`Go to page ${item.page}`}
              aria-current={place === index ? "page" : undefined}
              onClick={() => goTo(place)}
              className={`block w-full cursor-pointer overflow-hidden rounded-lg ring-2 transition ${
                place === index ? "ring-gold" : "ring-line hover:ring-ink/25"
              }`}
            >
              <Spread albumId={albumId} page={item} />
            </button>
            <p className="mt-2 flex items-center justify-center gap-1.5 text-xs text-quiet tabular-nums">
              {item.page}
              {better.has(item.page) && (
                <Icon name="spark" className="size-3 text-earth" />
              )}
            </p>
          </li>
        ))}
      </ol>

      <Chat
        busy={work !== null}
        onSend={(message) => send("chat", { message, page: page.page })}
      />
      <ArtDirector
        albumId={albumId}
        looks={looks.filter((item) => item.page === page.page)}
      />
    </div>
  );
}

function Turn({
  side,
  disabled,
  onClick,
}: {
  side: "left" | "right";
  disabled: boolean;
  onClick: () => void;
}) {
  const left = side === "left";
  const icon: IconName = left ? "back" : "arrow";
  return (
    <button
      type="button"
      aria-label={left ? "Previous page" : "Next page"}
      disabled={disabled}
      onClick={onClick}
      className={`${look.card} absolute top-1/2 grid size-12 -translate-y-1/2 cursor-pointer place-items-center rounded-full transition hover:bg-gold disabled:pointer-events-none disabled:opacity-0 ${
        left ? "-left-3 xl:-left-6" : "-right-3 xl:-right-6"
      }`}
    >
      <Icon name={icon} className="size-5" />
    </button>
  );
}

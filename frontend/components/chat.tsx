"use client";

import { type FormEvent, useState } from "react";
import { type ChatAnswer, api, messageOf, sendJson } from "@/lib/api";

const IDEAS = [
  "Add a photo of the sacred fire",
  "This page is too crowded",
  "Haldi che ajun photo taka",
];

export function Chat({
  albumId,
  page,
  canUndo,
  locked,
  onChange,
}: {
  albumId: string;
  page: number;
  canUndo: boolean;
  locked: boolean;
  onChange: (page: number | null) => Promise<void>;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [reply, setReply] = useState<string | null>(null);

  async function run(work: () => Promise<string>) {
    setBusy(true);
    setReply(null);
    try {
      setReply(await work());
    } catch (error) {
      setReply(messageOf(error));
    } finally {
      setBusy(false);
    }
  }

  function send(event: FormEvent) {
    event.preventDefault();
    const message = text.trim();
    if (!message || busy || locked) return;
    run(async () => {
      const answer = await api<ChatAnswer>(
        `/albums/${albumId}/chat`,
        sendJson("POST", { request_id: crypto.randomUUID(), message, page }),
      );
      if (answer.changed) {
        setText("");
        await onChange(answer.page);
      }
      return answer.reply;
    });
  }

  function undo() {
    run(async () => {
      await api(`/albums/${albumId}/undo`, { method: "POST" });
      await onChange(null);
      return "The last change is undone.";
    });
  }

  return (
    <section aria-label="Change the album" className="space-y-3">
      <form onSubmit={send} className="flex gap-3">
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={500}
          aria-label="What should change?"
          placeholder="Type a change, in any language"
          className="min-w-0 flex-1 border border-line bg-paper px-4 py-3 placeholder:text-quiet"
        />
        <button
          type="submit"
          disabled={busy || locked || !text.trim()}
          className="cursor-pointer bg-ink px-6 py-3 text-paper disabled:cursor-default disabled:opacity-40"
        >
          {busy ? "Working…" : "Change"}
        </button>
        <button
          type="button"
          onClick={undo}
          disabled={busy || locked || !canUndo}
          className="cursor-pointer border border-line px-5 py-3 disabled:cursor-default disabled:opacity-40"
        >
          Undo
        </button>
      </form>
      {reply ? (
        <p role="status">{reply}</p>
      ) : (
        <p className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-sm text-quiet">
          Try:
          {IDEAS.map((idea) => (
            <button
              key={idea}
              type="button"
              onClick={() => setText(idea)}
              className="cursor-pointer underline decoration-line underline-offset-4 hover:text-ink"
            >
              {idea}
            </button>
          ))}
        </p>
      )}
    </section>
  );
}

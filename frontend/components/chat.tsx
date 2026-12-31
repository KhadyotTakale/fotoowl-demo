"use client";

import { type FormEvent, useState } from "react";
import { Button, Icon, look } from "@/components/ui";

const IDEAS = [
  "Add a photo of the sacred fire",
  "This page is too crowded",
  "Haldi che ajun photo taka",
];

/** Type a change. A suggestion is sent with one click. */
export function Chat({
  busy,
  onSend,
}: {
  busy: boolean;
  onSend: (message: string) => Promise<boolean>;
}) {
  const [text, setText] = useState("");

  async function send(event: FormEvent) {
    event.preventDefault();
    const message = text.trim();
    if (message && !busy && (await onSend(message))) setText("");
  }

  return (
    <section aria-label="Change the album" className="mx-auto max-w-3xl">
      <form
        onSubmit={send}
        className="flex items-center gap-2 rounded-full border border-line bg-surface p-2 pl-6 shadow-card transition focus-within:border-navy"
      >
        <Icon name="spark" className="size-5 text-earth" />
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={500}
          aria-label="What should change?"
          placeholder="Say what to change, in any language"
          className="min-w-0 flex-1 bg-transparent px-2 text-lg outline-none placeholder:text-quiet"
        />
        <Button kind="primary" type="submit" disabled={busy || !text.trim()}>
          {busy ? "Working…" : "Change"}
        </Button>
      </form>
      <div className="mt-4 flex flex-wrap justify-center gap-2">
        {IDEAS.map((idea) => (
          <button
            key={idea}
            type="button"
            disabled={busy}
            onClick={() => onSend(idea)}
            className={`${look.chip} cursor-pointer transition hover:border-gold hover:text-ink disabled:cursor-default disabled:opacity-50`}
          >
            {idea}
          </button>
        ))}
      </div>
    </section>
  );
}

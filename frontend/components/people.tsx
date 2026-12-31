"use client";

import Image from "next/image";
import Link from "next/link";
import { type FormEvent, useEffect, useState } from "react";
import {
  type FaceRef,
  type Person,
  api,
  messageOf,
  sendJson,
} from "@/lib/api";

const FIRST = 12;
const IDEAS = ["Bride", "Groom", "Mother", "Father", "Sister", "Brother"];

export function People({ albumId }: { albumId: string }) {
  const [people, setPeople] = useState<Person[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    api<Person[]>(`/albums/${albumId}/people`)
      .then(setPeople)
      .catch((error) => setProblem(messageOf(error)));
  }, [albumId]);

  async function change(path: string, init: RequestInit) {
    setProblem(null);
    try {
      setPeople(await api<Person[]>(`/albums/${albumId}/people/${path}`, init));
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  return (
    <div className="space-y-10">
      <Link
        href={`/albums/${albumId}`}
        className="text-sm text-quiet hover:text-ink"
      >
        Back to the photos
      </Link>
      <header className="space-y-3">
        <h1 className="font-display text-5xl">Who is who</h1>
        <p className="max-w-2xl text-quiet">
          Name the people who matter, and leave the others empty. If one person
          has two groups, give both the same name to join them. Names are sent
          to the online AI, so a role such as Mother is enough.
        </p>
      </header>
      {problem && (
        <p role="alert" className="text-henna">
          {problem}
        </p>
      )}
      {people?.length === 0 && (
        <p>No person was found in more than one photo.</p>
      )}
      <datalist id="roles">
        {IDEAS.map((idea) => (
          <option key={idea} value={idea} />
        ))}
      </datalist>
      <ul className="space-y-10">
        {people?.map((person) => (
          <Group
            key={`${person.id}-${person.name}`}
            albumId={albumId}
            person={person}
            onName={(name) =>
              change(`${person.id}`, sendJson("PATCH", { name }))
            }
            onRemove={(face) =>
              change(`${person.id}/faces/${face.photo_id}/${face.face}`, {
                method: "DELETE",
              })
            }
          />
        ))}
      </ul>
    </div>
  );
}

function Group({
  albumId,
  person,
  onName,
  onRemove,
}: {
  albumId: string;
  person: Person;
  onName: (name: string) => void;
  onRemove: (face: FaceRef) => void;
}) {
  const [name, setName] = useState(person.name);
  const [all, setAll] = useState(false);
  const photos = new Set(person.faces.map((face) => face.photo_id)).size;
  const label = person.name || `person ${person.id}`;
  const shown = all ? person.faces : person.faces.slice(0, FIRST);

  function save(event: FormEvent) {
    event.preventDefault();
    onName(name);
  }

  return (
    <li className="space-y-4 border-t border-line pt-6">
      <form onSubmit={save} className="flex flex-wrap items-center gap-4">
        <input
          list="roles"
          value={name}
          maxLength={30}
          onChange={(event) => setName(event.target.value)}
          aria-label={`Name of ${label}`}
          placeholder="Who is this?"
          className="w-64 border border-line bg-paper px-3 py-2 font-display text-xl placeholder:text-quiet"
        />
        {name.trim() !== person.name && (
          <button
            type="submit"
            className="cursor-pointer bg-ink px-5 py-2 text-paper"
          >
            Save
          </button>
        )}
        <span className="text-sm text-quiet">
          In {photos} photo{photos === 1 ? "" : "s"}
        </span>
      </form>
      <ul className="flex flex-wrap gap-3">
        {shown.map((face) => (
          <li key={`${face.photo_id}-${face.face}`} className="relative">
            <Image
              unoptimized
              src={`/api/albums/${albumId}/photos/${face.photo_id}/faces/${face.face}`}
              alt={`Face in photo ${face.photo_id}`}
              width={160}
              height={160}
              className="size-20"
            />
            <button
              type="button"
              onClick={() => onRemove(face)}
              aria-label={`Photo ${face.photo_id} is not ${label}`}
              title="Not this person"
              className="absolute right-0 top-0 size-6 cursor-pointer bg-paper text-sm leading-none"
            >
              ×
            </button>
          </li>
        ))}
        {person.faces.length > shown.length && (
          <li>
            <button
              type="button"
              onClick={() => setAll(true)}
              className="h-20 cursor-pointer border border-line px-4 text-sm"
            >
              Show all {person.faces.length}
            </button>
          </li>
        )}
      </ul>
    </li>
  );
}

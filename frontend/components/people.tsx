"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import { Button, Icon, Problem, look } from "@/components/ui";
import { UpdateBar } from "@/components/update-bar";
import {
  type AlbumStatus,
  type FaceRef,
  type Person,
  api,
  messageOf,
  sendJson,
} from "@/lib/api";

const FIRST = 6;
const ROLES = ["Bride", "Groom", "Mother", "Father", "Sister", "Brother"];

export function People({ albumId }: { albumId: string }) {
  const [people, setPeople] = useState<Person[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [changed, setChanged] = useState(false);
  const router = useRouter();

  useEffect(() => {
    api<Person[]>(`/albums/${albumId}/people`)
      .then(setPeople)
      .catch((error) => setProblem(messageOf(error)));
    api<AlbumStatus>(`/albums/${albumId}/status`)
      .then((status) => setChanged(status.outdated))
      .catch(() => null);
  }, [albumId]);

  async function change(path: string, init: RequestInit) {
    setProblem(null);
    try {
      setPeople(await api<Person[]>(`/albums/${albumId}/people/${path}`, init));
      setChanged(true);
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  async function update() {
    try {
      await api(`/albums/${albumId}/build`, { method: "POST" });
      setChanged(false);
      router.push(`/albums/${albumId}/book`);
    } catch (error) {
      setProblem(messageOf(error));
    }
  }

  const taken = new Set(people?.map((person) => person.name));
  return (
    <div className="space-y-8">
      <header className="space-y-3">
        <h1 className="text-4xl font-semibold tracking-[-0.03em] md:text-[54px] md:leading-tight">
          Who is who
        </h1>
        <p className="max-w-2xl text-lg text-quiet">
          Name the people who matter and skip the rest. Give two groups the same
          name to join them. Names go to the online AI as text, so a role is
          enough. Faces stay on this computer.
        </p>
      </header>
      <Problem>{problem}</Problem>
      {people?.length === 0 && (
        <p className={`${look.card} p-8 text-quiet`}>
          Nobody was found in more than one photo.
        </p>
      )}
      <ul className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {people?.map((person) => (
          <Group
            key={`${person.id}-${person.name}`}
            albumId={albumId}
            person={person}
            ideas={ROLES.filter((role) => !taken.has(role)).slice(0, 4)}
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
      {changed && <UpdateBar albumId={albumId} text="Saved." onUpdate={update} />}
    </div>
  );
}

function Group({
  albumId,
  person,
  ideas,
  onName,
  onRemove,
}: {
  albumId: string;
  person: Person;
  ideas: string[];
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
    <li className={`${look.card} space-y-5 p-6`}>
      <form onSubmit={save} className="flex items-center gap-3">
        <input
          value={name}
          maxLength={30}
          onChange={(event) => setName(event.target.value)}
          aria-label={`Name of ${label}`}
          placeholder="Who is this?"
          className="h-11 min-w-0 flex-1 rounded-full border border-line bg-canvas px-5 text-lg font-semibold placeholder:font-normal placeholder:text-quiet"
        />
        {name.trim() !== person.name ? (
          <Button type="submit" className="h-11">
            Save
          </Button>
        ) : (
          <span className={look.chip}>
            {photos} photo{photos === 1 ? "" : "s"}
          </span>
        )}
      </form>
      {!person.name && (
        <div className="flex flex-wrap gap-2">
          {ideas.map((role) => (
            <button
              key={role}
              type="button"
              aria-label={`${label} is the ${role}`}
              onClick={() => onName(role)}
              className={`${look.chip} cursor-pointer transition hover:border-gold hover:bg-gold-soft/30 hover:text-ink`}
            >
              {role}
            </button>
          ))}
        </div>
      )}
      <ul className="flex flex-wrap gap-2">
        {shown.map((face) => (
          <li
            key={`${face.photo_id}-${face.face}`}
            className="group relative size-16"
          >
            <Image
              unoptimized
              src={`/api/albums/${albumId}/photos/${face.photo_id}/faces/${face.face}`}
              alt={`Face in photo ${face.photo_id}`}
              width={160}
              height={160}
              className="size-16 rounded-full object-cover"
            />
            <button
              type="button"
              onClick={() => onRemove(face)}
              aria-label={`Photo ${face.photo_id} is not ${label}`}
              title="Not this person"
              className="absolute -top-0.5 -right-0.5 grid size-6 cursor-pointer place-items-center rounded-full border border-line bg-surface opacity-0 transition group-hover:opacity-100 focus-visible:opacity-100 pointer-coarse:opacity-100"
            >
              <Icon name="close" className="size-3" />
            </button>
          </li>
        ))}
        {person.faces.length > shown.length && (
          <li>
            <button
              type="button"
              onClick={() => setAll(true)}
              aria-label={`Show all ${person.faces.length} faces`}
              className="size-16 cursor-pointer rounded-full border border-line font-label text-sm font-semibold text-quiet transition hover:text-ink"
            >
              +{person.faces.length - shown.length}
            </button>
          </li>
        )}
      </ul>
    </li>
  );
}

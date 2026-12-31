import type { Credit } from "@/lib/api";

/** Open-licence photos are never shown without this line. */
export function CreditLine({ credit }: { credit: Credit }) {
  return (
    <p className="text-sm text-quiet">
      Sample photos of one real wedding by{" "}
      <a className="underline underline-offset-4" href={credit.author_link}>
        {credit.author}
      </a>
      ,{" "}
      <a className="underline underline-offset-4" href={credit.licence_link}>
        {credit.licence}
      </a>
    </p>
  );
}

import { Suspense } from "react";
import { Book } from "@/components/book";

async function Album({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Book albumId={id} />;
}

export default function BookPage({ params }: PageProps<"/albums/[id]/book">) {
  return (
    <main className="mx-auto flex w-full max-w-[84rem] flex-1 flex-col px-6 pt-9 sm:px-10">
      <Suspense>
        <Album params={params} />
      </Suspense>
    </main>
  );
}

import { Suspense } from "react";
import { Book } from "@/components/book";

async function Album({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Book albumId={id} />;
}

export default function BookPage({ params }: PageProps<"/albums/[id]/book">) {
  return (
    <main className="mx-auto flex w-full max-w-[110rem] flex-1 flex-col justify-center px-6 py-8">
      <Suspense>
        <Album params={params} />
      </Suspense>
    </main>
  );
}

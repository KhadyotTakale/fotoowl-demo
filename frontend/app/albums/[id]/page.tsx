import { Suspense } from "react";
import { AlbumView } from "@/components/album-view";

async function Album({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <AlbumView albumId={id} />;
}

export default function AlbumPage({ params }: PageProps<"/albums/[id]">) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-12">
      <Suspense>
        <Album params={params} />
      </Suspense>
    </main>
  );
}

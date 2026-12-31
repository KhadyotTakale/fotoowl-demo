import { Suspense } from "react";
import { People } from "@/components/people";

async function Loaded({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <People albumId={id} />;
}

export default function PeoplePage({
  params,
}: PageProps<"/albums/[id]/people">) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-12">
      <Suspense>
        <Loaded params={params} />
      </Suspense>
    </main>
  );
}

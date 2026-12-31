import { Suspense } from "react";
import { PrintPage } from "@/components/print-page";

async function OnePage({
  params,
}: {
  params: Promise<{ id: string; page: string }>;
}) {
  const { id, page } = await params;
  return <PrintPage albumId={id} number={Number(page)} />;
}

export default function Print({ params }: PageProps<"/print/[id]/[page]">) {
  return (
    <main>
      <Suspense>
        <OnePage params={params} />
      </Suspense>
    </main>
  );
}

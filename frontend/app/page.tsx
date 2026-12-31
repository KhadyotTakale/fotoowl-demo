import { BackendStatus } from "@/components/backend-status";
import { UploadForm } from "@/components/upload-form";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center gap-10 px-6 py-16">
      <div className="space-y-4">
        <h1 className="font-display text-5xl leading-tight text-balance sm:text-6xl">
          From chosen photos to a finished album
        </h1>
        <p className="max-w-xl text-lg text-quiet">
          Upload the couple&rsquo;s chosen photos as one ZIP. They are sorted by
          ceremony, and near-identical shots are set aside.
        </p>
      </div>
      <UploadForm />
      <BackendStatus />
    </main>
  );
}

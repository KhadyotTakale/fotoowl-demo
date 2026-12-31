import { Suspense } from "react";
import { Disclaimer } from "@/components/disclaimer";
import { MyAlbums } from "@/components/my-albums";
import { SampleAlbum } from "@/components/sample-album";
import { TopBar } from "@/components/top-bar";
import { Icon, type IconName, look } from "@/components/ui";
import { UploadForm } from "@/components/upload-form";

const PARTS: [IconName, string, string, string][] = [
  [
    "photos",
    "Sort",
    "Every photo finds its ceremony",
    "Haldi, mehndi, shaadi and more. Near-identical shots are set aside, and faces are grouped by person.",
  ],
  [
    "book",
    "Design",
    "Pages are laid out for print",
    "No detected face is cut or lost in the fold. An AI art director can review each page and improve it.",
  ],
  [
    "spark",
    "Change",
    "Click a photo, or just say it",
    "Ask for changes in English, Hindi or Marathi. Every change can be undone.",
  ],
];

export default function Home() {
  return (
    <>
      <Suspense>
        <TopBar />
      </Suspense>
      <main className="mx-auto w-full max-w-7xl flex-1 px-6">
        <section className="flex flex-col items-center pt-16 pb-20 text-center">
          <p className={`${look.chip} ${look.micro} text-ink`}>
            <Icon name="spark" className="size-3.5 text-gold" />
            AI wedding albums
          </p>
          <h1 className="mt-7 max-w-4xl text-5xl leading-[1.04] font-semibold tracking-[-0.04em] text-balance md:text-7xl lg:text-[84px]">
            From chosen photos to a finished album
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-7 text-quiet text-pretty">
            Drop in the photos the couple picked. A print-ready album, arranged
            by ceremony, opens by itself.
          </p>
          <div className="mt-10 w-full max-w-2xl">
            <UploadForm />
          </div>
        </section>
        <MyAlbums />
        <SampleAlbum />
        <section id="how" className="scroll-mt-28 pb-24">
          <h2 className="text-center text-3xl font-semibold tracking-[-0.02em] md:text-[34px]">
            One upload does most of the work
          </h2>
          <ol className="mt-10 grid gap-5 md:grid-cols-3">
            {PARTS.map(([icon, label, title, text]) => (
              <li key={label} className={`${look.card} p-7`}>
                <span className="grid size-11 place-items-center rounded-2xl bg-gold-soft/50 text-earth">
                  <Icon name={icon} className="size-5" />
                </span>
                <p className={`${look.micro} mt-6 text-quiet`}>{label}</p>
                <h3 className="mt-2 text-xl font-semibold">{title}</h3>
                <p className="mt-2 leading-6 text-quiet">{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </main>
      <footer className="mx-auto w-full max-w-7xl px-6 pb-10">
        <Disclaimer />
      </footer>
    </>
  );
}

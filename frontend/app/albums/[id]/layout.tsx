import { Suspense } from "react";
import { AlbumFooter } from "@/components/album-footer";
import { TopBar } from "@/components/top-bar";

export default function AlbumLayout({ children }: LayoutProps<"/albums/[id]">) {
  return (
    <>
      <Suspense>
        <TopBar />
      </Suspense>
      {children}
      <Suspense>
        <AlbumFooter />
      </Suspense>
    </>
  );
}

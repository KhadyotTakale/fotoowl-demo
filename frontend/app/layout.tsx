import type { Metadata } from "next";
import { Bodoni_Moda, Inter_Tight, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const inter = Inter_Tight({
  variable: "--font-inter-tight",
  subsets: ["latin"],
});
const jakarta = Plus_Jakarta_Sans({
  variable: "--font-jakarta",
  subsets: ["latin"],
});
const bodoni = Bodoni_Moda({ variable: "--font-bodoni", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Album Maker: from chosen photos to a finished album",
  description: "Turns chosen wedding photos into an album arranged by ceremony.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jakarta.variable} ${bodoni.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}

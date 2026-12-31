"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { CreditLine } from "@/components/credit-line";
import { Disclaimer } from "@/components/disclaimer";
import { type AlbumStatus, type Credit, api } from "@/lib/api";

export function AlbumFooter() {
  const { id } = useParams<{ id: string }>();
  const [credit, setCredit] = useState<Credit | null>(null);

  useEffect(() => {
    api<AlbumStatus>(`/albums/${id}/status`)
      .then((status) => setCredit(status.credit))
      .catch(() => setCredit(null));
  }, [id]);

  return (
    <footer className="mx-auto flex w-full max-w-7xl flex-wrap justify-between gap-x-8 gap-y-2 px-6 pt-16 pb-10">
      {credit && <CreditLine credit={credit} />}
      <Disclaimer />
    </footer>
  );
}

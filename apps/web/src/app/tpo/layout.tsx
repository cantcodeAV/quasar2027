import type { Metadata } from "next";
import { AppShell } from "@/components/app-shell";

export const metadata: Metadata = { title: "Placement office" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell portal="tpo">{children}</AppShell>;
}

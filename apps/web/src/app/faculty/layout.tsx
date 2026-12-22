import type { Metadata } from "next";
import { AppShell } from "@/components/app-shell";

export const metadata: Metadata = { title: "Faculty" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell portal="faculty">{children}</AppShell>;
}

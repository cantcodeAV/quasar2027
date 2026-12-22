import type { Metadata } from "next";
import { AppShell } from "@/components/app-shell";

export const metadata: Metadata = { title: "Student" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell portal="student">{children}</AppShell>;
}

"use client";
import { PortalError } from "@/components/boundary";
export default function PageError({ reset }: { reset: () => void }) { return <PortalError reset={reset} />; }

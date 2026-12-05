import type { Metadata } from "next";
import { AppShell } from "@/components";
import "./globals.css";

export const metadata: Metadata = {
  title: "SANKET — Universal Grievance Triage & Routing",
  description:
    "Structured AI for Natural-language Knowledge Extraction & Triage",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}

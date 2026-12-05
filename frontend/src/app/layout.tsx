import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SANKET — System Health & Foundation",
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
      <body>{children}</body>
    </html>
  );
}

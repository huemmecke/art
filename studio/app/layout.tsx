import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Werkarchiv Studio",
  description: "Katalog-Backend und Projektboard für das Werkarchiv",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="de">
      <body>{children}</body>
    </html>
  );
}

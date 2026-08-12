import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Ryuma Dashboard",
  description: "Advanced Autonomous Voice Agent System",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased">
        <div className="scanline"></div>
        {children}
      </body>
    </html>
  );
}

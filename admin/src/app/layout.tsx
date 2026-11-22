import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { MotionConfig } from "motion/react";
import "./globals.css";
import { ToastProvider } from "@/components/ui";

const sans = Geist({ variable: "--font-sans-face", subsets: ["latin"] });
const mono = Geist_Mono({ variable: "--font-mono-face", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "PaperTrail Admin", template: "%s · PaperTrail Admin" },
  robots: { index: false },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} antialiased`}>
      <body className="min-h-dvh bg-paper text-ink">
        <MotionConfig reducedMotion="user"><ToastProvider>{children}</ToastProvider></MotionConfig>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "learningAssist",
  description: "英語ライブ配信のリアルタイム字幕・翻訳表示",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ja">
      <body>{children}</body>
    </html>
  );
}

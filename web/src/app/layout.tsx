import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import ClientLayout from "./ClientLayout";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "TUA - The UAP Archive",
  description:
    "The largest searchable collection of declassified UAP/UFO documents, congressional testimony, military reports, sighting databases, and video evidence. 150,000+ records from 40+ government sources.",
  keywords: [
    "UAP",
    "UFO",
    "declassified",
    "documents",
    "FOIA",
    "AARO",
    "Blue Book",
    "intelligence",
    "sightings",
    "disclosure",
    "Congress",
    "Pentagon",
    "TUA",
  ],
  icons: {
    icon: "/icon.svg",
  },
  metadataBase: new URL("https://uap.jasonpaulmichaels.co"),
  openGraph: {
    title: "The UAP Archive",
    description:
      "150,000+ declassified UAP/UFO records from 40+ government agencies. Full-text search, AI analysis, 149K sightings map, and 65 declassified videos.",
    type: "website",
    siteName: "The UAP Archive",
    url: "https://uap.jasonpaulmichaels.co",
    images: [
      {
        url: "/og-image.jpg",
        width: 1200,
        height: 675,
        alt: "The UAP Archive - Declassified Document Portal",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "The UAP Archive",
    description:
      "150,000+ declassified UAP/UFO records, 149K sighting reports, 65 videos, 83K images. The largest open-source UAP research portal.",
    images: ["/og-image.jpg"],
  },
  robots: {
    index: true,
    follow: true,
  },
  alternates: {
    canonical: "https://uap.jasonpaulmichaels.co",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "The UAP Archive",
    url: "https://uap.jasonpaulmichaels.co",
    description:
      "The largest searchable collection of declassified UAP/UFO documents, congressional testimony, military reports, sighting databases, and video evidence.",
    potentialAction: {
      "@type": "SearchAction",
      target: "https://uap.jasonpaulmichaels.co/search?q={search_term_string}",
      "query-input": "required name=search_term_string",
    },
  };

  return (
    <html lang="en" className={`${inter.variable} h-full`}>
      <head>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
        />
      </head>
      <body className="min-h-full antialiased">
        <ClientLayout>{children}</ClientLayout>
      </body>
    </html>
  );
}

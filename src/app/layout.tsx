import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Fédération de Danse - Annuaire',
  description: 'Annuaire des structures de danse en France',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}

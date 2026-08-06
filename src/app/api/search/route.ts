import { NextRequest, NextResponse } from 'next/server';
import { readFileSync } from 'fs';
import { join } from 'path';

function normalise(s: string): string {
  return s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
}

export async function POST(request: NextRequest) {
  try {
    const { dances, department, filename, statuts } = await request.json();

    const csvFilename = filename || 'structures.csv';
    const csvPath = join(process.cwd(), 'public', 'data', csvFilename);
    const csvContent = readFileSync(csvPath, 'utf-8');

    const lines = csvContent.split('\n');
    const results = [];

    for (let i = 1; i < lines.length; i++) {
      const line = lines[i].trim();
      if (!line) continue;

      const parts = line.split(';').map((p) => p.replace(/^"|"$/g, ''));

      if (parts.length < 13) continue;

      const [nom, statut, , adresse, cp, ville, email, telephone, site, lat, lon, , dancesList] =
        parts;

      if (department && !cp.startsWith(department)) continue;

      if (statuts && statuts.length > 0 && !statuts.includes(statut)) continue;

      const structureDances = dancesList
        .split('|')
        .map((d) => d.trim())
        .filter(Boolean);

      const hasAllDances = dances.every((selectedDance: string) =>
        structureDances.some((d) => normalise(d) === normalise(selectedDance))
      );

      if (hasAllDances) {
        results.push({
          n: nom,
          a: adresse,
          cp,
          v: ville,
          e: email,
          t: telephone,
          w: site,
          lat: lat ? parseFloat(lat) : null,
          lon: lon ? parseFloat(lon) : null,
          d: structureDances,
          u: '',
        });
      }
    }

    return NextResponse.json({ results });
  } catch (error) {
    console.error('Search error:', error);
    return NextResponse.json(
      { error: 'Search failed' },
      { status: 500 }
    );
  }
}

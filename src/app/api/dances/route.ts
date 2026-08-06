import { NextRequest, NextResponse } from 'next/server';
import { readFileSync } from 'fs';
import { join } from 'path';

export async function GET() {
  try {
    const csvPath = join(process.cwd(), 'public', 'data', 'structures.csv');
    const csvContent = readFileSync(csvPath, 'utf-8');

    const lines = csvContent.split('\n');
    const dances = new Set<string>();

    for (let i = 1; i < lines.length; i++) {
      const line = lines[i].trim();
      if (!line) continue;

      const parts = line.split(';').map((p) => p.replace(/^"|"$/g, ''));
      if (parts.length < 13) continue;

      const dancesList = parts[12];
      dancesList
        .split('|')
        .map((d) => d.trim())
        .filter(Boolean)
        .forEach((d) => dances.add(d));
    }

    const sortedDances = Array.from(dances).sort();
    return NextResponse.json({ dances: sortedDances });
  } catch (error) {
    console.error('Dances error:', error);
    return NextResponse.json(
      { error: 'Failed to fetch dances' },
      { status: 500 }
    );
  }
}

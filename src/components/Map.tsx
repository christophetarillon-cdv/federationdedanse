'use client';

import { useState, useEffect } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

interface Structure {
  n: string;
  a: string;
  cp: string;
  v: string;
  lat: number | null;
  lon: number | null;
  t: string;
  e: string;
}

interface MapProps {
  structures: Structure[];
  selectedStructureName?: string;
}

const defaultIcon = new L.Icon({
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

function MapController({ structures, selectedStructureName }: { structures: Structure[]; selectedStructureName?: string }) {
  const map = useMap();

  useEffect(() => {
    if (selectedStructureName) {
      const structure = structures.find((s) => s.n === selectedStructureName);
      if (structure && structure.lat && structure.lon) {
        map.flyTo([structure.lat, structure.lon], 14);
      }
    }
  }, [selectedStructureName, structures, map]);

  return null;
}

export default function Map({ structures, selectedStructureName }: MapProps) {
  const structuresWithCoords = structures.filter((s) => s.lat && s.lon);

  if (structuresWithCoords.length === 0) {
    return (
      <div className="w-full h-96 bg-gray-200 rounded flex items-center justify-center text-gray-600">
        Pas de données de localisation
      </div>
    );
  }

  // Calculer le centre de la carte (moyenne des coordonnées)
  const center: [number, number] = [
    structuresWithCoords.reduce((sum, s) => sum + (s.lat || 0), 0) /
      structuresWithCoords.length,
    structuresWithCoords.reduce((sum, s) => sum + (s.lon || 0), 0) /
      structuresWithCoords.length,
  ];

  return (
    <MapContainer center={center} zoom={6} style={{ height: '384px', width: '100%' }}>
      <MapController structures={structuresWithCoords} selectedStructureName={selectedStructureName} />
      <TileLayer
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; OpenStreetMap contributors'
      />
      {structuresWithCoords.map((s, i) => (
        <Marker key={i} position={[s.lat!, s.lon!]} icon={defaultIcon}>
          <Popup>
            <div className="min-w-48">
              <h4 className="font-bold text-sm">{s.n}</h4>
              <p className="text-xs text-gray-600">{s.a}</p>
              <p className="text-xs text-gray-600">
                {s.cp} {s.v}
              </p>
              {s.t && (
                <p className="text-xs mt-2">
                  <a href={`tel:${s.t}`} className="text-blue-600 hover:underline">
                    📞 {s.t}
                  </a>
                </p>
              )}
              {s.e && (
                <p className="text-xs">
                  <a href={`mailto:${s.e}`} className="text-blue-600 hover:underline">
                    ✉️ {s.e}
                  </a>
                </p>
              )}
            </div>
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}

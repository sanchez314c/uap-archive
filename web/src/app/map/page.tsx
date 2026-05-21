'use client';

import { useEffect, useRef, useState } from 'react';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:47143/api';

interface HeatmapPoint {
  lat: number;
  lng: number;
  count: number;
}

export default function MapPage() {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInstance = useRef<L.Map | null>(null);
  const [totalPoints, setTotalPoints] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (mapInstance.current) return;
    if (!mapRef.current) return;

    import('leaflet').then(async (L) => {
      const map = L.map(mapRef.current!, {
        center: [39.0, -98.5],
        zoom: 4,
        zoomControl: true,
        attributionControl: true,
      });

      L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 19,
      }).addTo(map);

      mapInstance.current = map;

      try {
        const res = await fetch(`${API_URL}/sightings/heatmap?grid=1`);
        const data = await res.json();
        const points: HeatmapPoint[] = data.points || [];

        const maxCount = Math.max(...points.map((p: HeatmapPoint) => p.count), 1);

        points.forEach((pt: HeatmapPoint) => {
          const intensity = Math.min(pt.count / maxCount, 1);
          const radius = 4 + intensity * 20;
          const opacity = 0.3 + intensity * 0.5;

          L.circleMarker([pt.lat, pt.lng], {
            radius,
            fillColor: '#14b8a6',
            color: '#0d9488',
            weight: 1,
            opacity: 0.6,
            fillOpacity: opacity,
          })
            .bindPopup(
              `<div style="color:#e8e8ec;background:#141518;padding:8px;border-radius:6px;font-size:12px;">` +
              `<strong>${pt.count.toLocaleString()} sightings</strong><br/>` +
              `Grid: ${pt.lat.toFixed(1)}, ${pt.lng.toFixed(1)}</div>`,
              { className: 'dark-popup' }
            )
            .addTo(map);
        });

        setTotalPoints(points.reduce((sum: number, p: HeatmapPoint) => sum + p.count, 0));
      } catch (e) {
        console.error('Failed to load heatmap:', e);
      } finally {
        setLoading(false);
      }
    });

    return () => {
      if (mapInstance.current) {
        mapInstance.current.remove();
        mapInstance.current = null;
      }
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      <div className="p-6 pb-0">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-1">Sighting Map</h1>
        <p className="text-sm text-[var(--text-secondary)] mb-4">
          Geographic distribution of {totalPoints.toLocaleString()} reported UAP sightings
        </p>
      </div>

      <div className="flex-1 relative m-6 mt-4 rounded-xl overflow-hidden border border-[var(--glass-border)]">
        <link
          rel="stylesheet"
          href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
          crossOrigin=""
        />

        <div ref={mapRef} className="w-full h-full min-h-[600px]" />

        {/* Stats overlay */}
        <div className="absolute top-4 right-4 z-[1000]">
          <div className="glass-card-static p-4 max-w-xs">
            <div className="flex items-center gap-2 mb-2">
              <div className={`w-2 h-2 rounded-full ${loading ? 'bg-[var(--warning)]' : 'bg-[var(--success)]'}`} />
              <span className="text-xs font-medium text-[var(--text-heading)]">
                {loading ? 'Loading...' : `${totalPoints.toLocaleString()} Sightings`}
              </span>
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              {loading ? 'Fetching heatmap data...' : 'GEIPAN geocoded sightings. NUFORC data pending geocoding.'}
            </p>
          </div>
        </div>

        {/* Filter overlay */}
        <div className="absolute top-4 left-4 z-[1000]">
          <div className="glass-card-static p-4 w-56">
            <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
              Filters
            </h3>
            <div className="space-y-3">
              <div>
                <label className="text-[10px] text-[var(--text-dim)] uppercase">Date Range</label>
                <div className="flex gap-1 mt-1">
                  <input type="date" className="glass-input text-[10px] p-1.5 flex-1" />
                  <input type="date" className="glass-input text-[10px] p-1.5 flex-1" />
                </div>
              </div>
              <div>
                <label className="text-[10px] text-[var(--text-dim)] uppercase">Shape</label>
                <select className="glass-input text-xs mt-1">
                  <option className="bg-[var(--bg-card)]">All shapes</option>
                  <option className="bg-[var(--bg-card)]">Light</option>
                  <option className="bg-[var(--bg-card)]">Triangle</option>
                  <option className="bg-[var(--bg-card)]">Circle</option>
                  <option className="bg-[var(--bg-card)]">Sphere</option>
                  <option className="bg-[var(--bg-card)]">Disk</option>
                  <option className="bg-[var(--bg-card)]">Oval</option>
                </select>
              </div>
              <div>
                <label className="text-[10px] text-[var(--text-dim)] uppercase">Source</label>
                <select className="glass-input text-xs mt-1">
                  <option className="bg-[var(--bg-card)]">All sources</option>
                  <option className="bg-[var(--bg-card)]">NUFORC</option>
                  <option className="bg-[var(--bg-card)]">GEIPAN</option>
                </select>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

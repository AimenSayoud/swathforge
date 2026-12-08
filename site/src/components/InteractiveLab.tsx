'use client';

import { useState } from 'react';
import demoAtlas from '../../public/data/demo_atlas.json';

interface TimePoint {
  date: string;
  ndvi: number | null;
  ndvi_p10: number | null;
  ndvi_p90: number | null;
  s2_valid_pct: number;
  ndwi: number | null;
  rvi: number | null;
  s1_valid_pct: number;
  vv_db: number | null;
}

interface AoiExport {
  id: string;
  name: string;
  country: string;
  ecosystem: string;
  area_km2: number;
  timeseries: TimePoint[];
  zarr_variables: string[];
  zarr_time_steps: number;
}

const AOIS = demoAtlas.aois as AoiExport[];

export function InteractiveLab() {
  const [aoiId, setAoiId] = useState<string>(AOIS[0]?.id ?? 'biebrza-pl');
  const [swipePct, setSwipePct] = useState<number>(52);
  const [selectedEpoch, setSelectedEpoch] = useState<number>(1); // Cloudy spring acquisition by default

  const aoi = AOIS.find((a) => a.id === aoiId) ?? AOIS[0];
  const series = aoi.timeseries;
  const epoch = series[selectedEpoch] ?? series[0];

  const toPath = (key: 'ndvi' | 'rvi') =>
    series
      .map((pt, idx) => {
        const x = 32 + (idx / Math.max(1, series.length - 1)) * 412;
        const val = Math.max(0, Math.min(1, pt[key] ?? 0));
        const y = 148 - val * 116;
        return `${idx === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
      })
      .join(' ');

  return (
    <div className="lab-card">
      <div className="lab-tabs" role="group" aria-label="Select European benchmark AOI">
        {AOIS.map((a) => (
          <button
            key={a.id}
            type="button"
            className={`lab-tab ${aoiId === a.id ? 'active' : ''}`}
            onClick={() => setAoiId(a.id)}
          >
            {a.name} ({a.area_km2} km²)
          </button>
        ))}
      </div>

      <div className="lab-grid">
        {/* Left: Interactive Optical vs All-Weather SAR Split-Screen Swipe */}
        <div className="lab-panel">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.74rem', color: 'var(--ink-muted)' }}>
              SWIPE: <strong style={{ color: 'var(--accent)' }}>S2 OPTICAL (LEFT)</strong> vs{' '}
              <strong style={{ color: 'var(--signal)' }}>S1 SAR RVI (RIGHT)</strong>
            </span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--ink-muted)' }}>
              {epoch.date}
            </span>
          </div>

          <input
            type="range"
            min={5}
            max={95}
            value={swipePct}
            aria-label="Swipe split between Sentinel-2 optical and Sentinel-1 SAR layers"
            onChange={(e) => setSwipePct(Number.parseInt(e.target.value, 10))}
            style={{ width: '100%', marginBottom: '0.7rem' }}
          />

          <svg
            viewBox="0 0 460 190"
            style={{ width: '100%', height: 'auto', display: 'block', borderRadius: '6px', border: '1px solid var(--border)' }}
            role="img"
            aria-label="Split-screen Sentinel-2 optical cloud mask versus Sentinel-1 SAR continuity"
          >
            <defs>
              <clipPath id="clip-optical">
                <rect x="0" y="0" width={(460 * swipePct) / 100} height="190" />
              </clipPath>
              <clipPath id="clip-sar">
                <rect x={(460 * swipePct) / 100} y="0" width={460 - (460 * swipePct) / 100} height="190" />
              </clipPath>
            </defs>

            {/* Right layer: All-weather Sentinel-1 SAR RVI (100% valid pixels) */}
            <g clipPath="url(#clip-sar)">
              <rect x="0" y="0" width="460" height="190" fill="#0f293a" />
              <ellipse cx="230" cy="98" rx="145" ry="62" fill="#0e7490" fillOpacity="0.65" />
              <ellipse cx="230" cy="98" rx="82" ry="36" fill="#2dd4bf" fillOpacity="0.55" />
              <path d="M 35 162 Q 160 110, 290 132 T 435 66" fill="none" stroke="#99f6e4" strokeWidth="2.2" strokeOpacity="0.6" />
              <text x="446" y="24" textAnchor="end" fill="#5eead4" fontSize="10" fontWeight="700" fontFamily="var(--font-mono)">
                S1 C-BAND RVI · {epoch.s1_valid_pct.toFixed(0)}% VALID
              </text>
            </g>

            {/* Left layer: Sentinel-2 Optical NDVI with SCL cloud dropout on cloudy dates */}
            <g clipPath="url(#clip-optical)">
              <rect x="0" y="0" width="460" height="190" fill="#143326" />
              <ellipse cx="230" cy="98" rx="145" ry="62" fill="#059669" fillOpacity="0.65" />
              <ellipse cx="230" cy="98" rx="82" ry="36" fill="#34d399" fillOpacity="0.55" />
              {epoch.s2_valid_pct < 65 && (
                <g>
                  <path
                    d="M 0 0 L 295 0 L 245 190 L 0 190 Z"
                    fill="#cbd5e1"
                    fillOpacity="0.82"
                  />
                  <text x="16" y="96" fill="#334155" fontSize="11" fontWeight="700" fontFamily="var(--font-mono)">
                    SCL CLOUD MASKED (NaN)
                  </text>
                  <text x="16" y="114" fill="#475569" fontSize="10" fontFamily="var(--font-mono)">
                    Only {epoch.s2_valid_pct.toFixed(1)}% optical pixels clear
                  </text>
                </g>
              )}
              <text x="14" y="24" fill="#a7f3d0" fontSize="10" fontWeight="700" fontFamily="var(--font-mono)">
                S2 L2A NDVI · {epoch.s2_valid_pct.toFixed(0)}% CLEAR
              </text>
            </g>

            {/* Divider line */}
            <line
              x1={(460 * swipePct) / 100}
              y1="0"
              x2={(460 * swipePct) / 100}
              y2="190"
              stroke="#ffffff"
              strokeWidth="2.2"
            />
          </svg>

          <div className="lab-kv-grid">
            <div className="lab-kv">
              <span>S2 Mean NDVI</span>
              <strong>{epoch.ndvi?.toFixed(3) ?? '—'}</strong>
            </div>
            <div className="lab-kv">
              <span>S2 Clear Pixels</span>
              <strong>{epoch.s2_valid_pct.toFixed(1)}%</strong>
            </div>
            <div className="lab-kv">
              <span>S1 Mean RVI</span>
              <strong>{epoch.rvi?.toFixed(3) ?? '—'}</strong>
            </div>
            <div className="lab-kv">
              <span>S1 VV Backscatter</span>
              <strong>{epoch.vv_db?.toFixed(2) ?? '—'} dB</strong>
            </div>
          </div>
        </div>

        {/* Right: Real Exported Multi-Date Time-Series Chart (click any epoch) */}
        <div className="lab-panel">
          <p className="eyebrow" style={{ marginBottom: '0.45rem' }}>
            EXPORTED ZONAL TIME-SERIES ({aoi.ecosystem.toUpperCase()})
          </p>
          <svg viewBox="0 0 470 176" style={{ width: '100%', height: 'auto', display: 'block' }} role="img" aria-label="Multi-date NDVI and SAR RVI time series">
            {[0.2, 0.5, 0.8].map((v) => {
              const y = 148 - v * 116;
              return (
                <g key={v}>
                  <line x1="32" y1={y} x2="448" y2={y} stroke="var(--border)" strokeDasharray="3 3" />
                  <text x="26" y={y + 3} textAnchor="end" className="svg-sub">{v.toFixed(1)}</text>
                </g>
              );
            })}

            <path d={toPath('ndvi')} fill="none" stroke="var(--accent)" strokeWidth="2.2" />
            <path d={toPath('rvi')} fill="none" stroke="var(--signal)" strokeWidth="2.2" strokeDasharray="5 3" />

            {series.map((pt, idx) => {
              const x = 32 + (idx / Math.max(1, series.length - 1)) * 412;
              const ny = 148 - Math.max(0, Math.min(1, pt.ndvi ?? 0)) * 116;
              const isSelected = idx === selectedEpoch;
              return (
                <g
                  key={pt.date}
                  onClick={() => setSelectedEpoch(idx)}
                  style={{ cursor: 'pointer' }}
                >
                  {pt.s2_valid_pct < 65 && (
                    <rect x={x - 14} y="20" width="28" height="128" fill="var(--signal)" fillOpacity="0.12" rx="3" />
                  )}
                  <circle
                    cx={x}
                    cy={ny}
                    r={isSelected ? 6 : 4}
                    fill={isSelected ? 'var(--ink)' : 'var(--accent)'}
                    stroke="var(--surface)"
                    strokeWidth="1.5"
                  />
                  <text x={x} y="166" textAnchor="middle" className="svg-sub">
                    {pt.date.slice(5)}
                  </text>
                </g>
              );
            })}
          </svg>

          <p className="muted-copy" style={{ fontSize: '0.8rem', marginTop: '0.65rem' }}>
            Click any date point above to inspect that epoch. Shaded columns mark cloud-obscured Sentinel-2 passes (<strong>04-14</strong> &amp; <strong>09-11</strong>). Data exported directly by <code>eo-atlas demo-export</code> into <code>{aoi.zarr_time_steps}</code>-step Zarr cube ({aoi.zarr_variables.join(', ')}).
          </p>
        </div>
      </div>
    </div>
  );
}

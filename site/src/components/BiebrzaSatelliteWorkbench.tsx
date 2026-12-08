'use client';

import { useState } from 'react';
import realBiebrza from '../../public/data/real_biebrza_2025.json';

interface SceneRecord {
  date: string;
  sensor: string;
  stac_id: string;
  ndvi_mean: number | null;
  ndwi_mean: number | null;
  ndmi_mean: number | null;
  valid_pct: number;
  rvi_mean: number | null;
  vv_db_mean: number | null;
}

const S2_SCENES = realBiebrza.s2_series as SceneRecord[];
const S1_SCENES = realBiebrza.s1_series as SceneRecord[];

export function BiebrzaSatelliteWorkbench() {
  const [swipePct, setSwipePct] = useState<number>(50);
  const [sensorTab, setSensorTab] = useState<'s2' | 's1'>('s2');
  const [selectedIdx, setSelectedIdx] = useState<number>(0);

  const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? '';
  const activeList = sensorTab === 's2' ? S2_SCENES : S1_SCENES;
  const activeScene = activeList[selectedIdx] ?? activeList[0];

  const switchSensor = (next: 's2' | 's1') => {
    setSensorTab(next);
    setSelectedIdx(0);
  };

  return (
    <div className="lab-card">
      {/* Top toolbar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '1rem',
          flexWrap: 'wrap',
          borderBottom: '1px solid var(--border)',
          paddingBottom: '1rem',
          marginBottom: '1.25rem',
        }}
      >
        <div>
          <strong style={{ fontFamily: 'var(--font-display)', fontSize: '1.02rem' }}>
            {realBiebrza.aoi_name}
          </strong>
          <span
            style={{
              marginLeft: '0.75rem',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.78rem',
              color: 'var(--ink-muted)',
            }}
          >
            BBOX [{realBiebrza.bbox.join(', ')}] · Planetary Computer STAC
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
          {[
            { label: 'Full S2 NDVI', val: 98 },
            { label: '50 / 50 Split', val: 50 },
            { label: 'Full S1 SAR', val: 2 },
          ].map((preset) => (
            <button
              key={preset.label}
              type="button"
              className={`lab-tab ${Math.abs(swipePct - preset.val) < 4 ? 'active' : ''}`}
              onClick={() => setSwipePct(preset.val)}
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main 60/40 Split Workbench */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
          gap: '1.5rem',
          alignItems: 'start',
        }}
      >
        {/* Left: Real Satellite Map Split-Screen Comparator */}
        <div style={{ minWidth: 0 }}>
          <div
            style={{
              position: 'relative',
              width: '100%',
              aspectRatio: '4 / 3',
              overflow: 'hidden',
              borderRadius: '10px',
              border: '1px solid var(--border-strong)',
              background: '#0b1220',
            }}
            role="img"
            aria-label="Interactive split-screen comparison between real 2025 Copernicus Sentinel-2 L2A NDVI and Sentinel-1 C-band SAR RVI over Biebrza Marshes"
          >
            <img
              src={`${basePath}/maps/biebrza_s1_rvi.png`}
              alt="Real 2025 Sentinel-1 C-band SAR RVI over Biebrza Marshes"
              style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' }}
            />
            <img
              src={`${basePath}/maps/biebrza_s2_ndvi.png`}
              alt="Real 2025 Sentinel-2 L2A NDVI over Biebrza Marshes"
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                clipPath: `inset(0 ${100 - swipePct}% 0 0)`,
              }}
            />

            <span
              style={{
                position: 'absolute',
                top: '0.75rem',
                left: '0.75rem',
                background: 'rgba(11, 15, 20, 0.84)',
                color: '#6ee7b7',
                padding: '0.28rem 0.6rem',
                borderRadius: '6px',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.73rem',
                fontWeight: 600,
              }}
            >
              S2 L2A NDVI · {realBiebrza.best_s2.date} ({realBiebrza.best_s2.clear_pct.toFixed(0)}% clear)
            </span>

            <span
              style={{
                position: 'absolute',
                top: '0.75rem',
                right: '0.75rem',
                background: 'rgba(11, 15, 20, 0.84)',
                color: '#7dd3fc',
                padding: '0.28rem 0.6rem',
                borderRadius: '6px',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.73rem',
                fontWeight: 600,
              }}
            >
              S1 RTC SAR RVI · {realBiebrza.best_s1.date} ({realBiebrza.best_s1.valid_pct.toFixed(0)}% valid)
            </span>

            <div
              style={{
                position: 'absolute',
                top: 0,
                bottom: 0,
                left: `${swipePct}%`,
                width: '2px',
                background: '#ffffff',
                boxShadow: '0 0 8px rgba(0,0,0,0.75)',
              }}
            />
          </div>

          <div style={{ marginTop: '0.85rem' }}>
            <label
              htmlFor="swathforge-swipe-slider"
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '0.8rem',
                color: 'var(--ink-muted)',
                marginBottom: '0.35rem',
              }}
            >
              <span>Drag to compare Optical NDVI (left) vs. C-band SAR RVI (right)</span>
              <span style={{ fontFamily: 'var(--font-mono)', fontVariantNumeric: 'tabular-nums' }}>
                {swipePct}%
              </span>
            </label>
            <input
              id="swathforge-swipe-slider"
              type="range"
              min={0}
              max={100}
              value={swipePct}
              onChange={(e) => setSwipePct(Number.parseInt(e.target.value, 10))}
              style={{ width: '100%' }}
            />
          </div>
        </div>

        {/* Right: Real 2025 STAC Acquisition Inspector */}
        <div className="lab-panel" style={{ minWidth: 0 }}>
          <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
            <button
              type="button"
              className={`lab-tab ${sensorTab === 's2' ? 'active' : ''}`}
              onClick={() => switchSensor('s2')}
            >
              Sentinel-2 L2A ({S2_SCENES.length} scenes)
            </button>
            <button
              type="button"
              className={`lab-tab ${sensorTab === 's1' ? 'active' : ''}`}
              onClick={() => switchSensor('s1')}
            >
              Sentinel-1 RTC ({S1_SCENES.length} scenes)
            </button>
          </div>

          {/* Clickable Acquisition Rows */}
          <div
            style={{
              display: 'flex',
              flexDirection: 'column',
              gap: '0.35rem',
              maxHeight: '260px',
              overflowY: 'auto',
              paddingRight: '0.2rem',
            }}
          >
            {activeList.map((scene, idx) => {
              const isSelected = idx === selectedIdx;
              const primaryMetric =
                sensorTab === 's2'
                  ? `NDVI ${scene.ndvi_mean?.toFixed(3) ?? '—'}`
                  : `RVI ${scene.rvi_mean?.toFixed(3) ?? '—'}`;
              return (
                <button
                  key={scene.stac_id}
                  type="button"
                  onClick={() => setSelectedIdx(idx)}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: '94px 1fr auto',
                    gap: '0.5rem',
                    alignItems: 'center',
                    textAlign: 'left',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '6px',
                    border: `1px solid ${isSelected ? 'var(--accent)' : 'var(--border)'}`,
                    background: isSelected ? 'var(--accent-soft)' : 'var(--surface)',
                    fontSize: '0.82rem',
                    fontVariantNumeric: 'tabular-nums',
                  }}
                >
                  <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 600 }}>{scene.date}</span>
                  <span style={{ color: 'var(--ink-muted)' }}>{primaryMetric}</span>
                  <span
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.75rem',
                      color: scene.valid_pct >= 80 ? 'var(--accent)' : 'var(--signal)',
                      fontWeight: 600,
                    }}
                  >
                    {scene.valid_pct.toFixed(1)}% valid
                  </span>
                </button>
              );
            })}
          </div>

          {/* Selected STAC Scene Telemetry */}
          {activeScene && (
            <div style={{ marginTop: '1rem', paddingTop: '0.9rem', borderTop: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.76rem', color: 'var(--ink-muted)', marginBottom: '0.25rem' }}>
                Selected STAC Item ID
              </div>
              <code
                style={{
                  display: 'block',
                  fontSize: '0.74rem',
                  color: 'var(--accent)',
                  wordBreak: 'break-all',
                  marginBottom: '0.75rem',
                }}
              >
                {activeScene.stac_id}
              </code>

              <div className="lab-kv-grid">
                {sensorTab === 's2' ? (
                  <>
                    <div className="lab-kv">
                      <span className="lab-kv-label">Mean NDVI</span>
                      <span className="lab-kv-val">{activeScene.ndvi_mean?.toFixed(4) ?? '—'}</span>
                    </div>
                    <div className="lab-kv">
                      <span className="lab-kv-label">Mean NDWI</span>
                      <span className="lab-kv-val">{activeScene.ndwi_mean?.toFixed(4) ?? '—'}</span>
                    </div>
                    <div className="lab-kv">
                      <span className="lab-kv-label">SCL Clear %</span>
                      <span className="lab-kv-val">{activeScene.valid_pct.toFixed(1)}%</span>
                    </div>
                  </>
                ) : (
                  <>
                    <div className="lab-kv">
                      <span className="lab-kv-label">Mean RVI</span>
                      <span className="lab-kv-val">{activeScene.rvi_mean?.toFixed(4) ?? '—'}</span>
                    </div>
                    <div className="lab-kv">
                      <span className="lab-kv-label">VV Backscatter</span>
                      <span className="lab-kv-val">{activeScene.vv_db_mean?.toFixed(2) ?? '—'} dB</span>
                    </div>
                    <div className="lab-kv">
                      <span className="lab-kv-label">Valid Swath %</span>
                      <span className="lab-kv-val">{activeScene.valid_pct.toFixed(1)}%</span>
                    </div>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

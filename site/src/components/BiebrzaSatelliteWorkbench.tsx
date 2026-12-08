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
      <div className="wb-toolbar">
        <div className="wb-toolbar-title">
          <strong>{realBiebrza.aoi_name}</strong>
          <span className="wb-meta-mono">
            BBOX [{realBiebrza.bbox.join(', ')}] · Planetary Computer STAC
          </span>
        </div>

        <div className="wb-preset-group" role="group" aria-label="Split-screen presets">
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

      <div className="wb-split-wide">
        {/* Left: Real Satellite Map Split-Screen Comparator */}
        <div style={{ minWidth: 0 }}>
          <div
            className="wb-map-stage"
            role="img"
            aria-label="Interactive split-screen comparison between real 2025 Copernicus Sentinel-2 L2A NDVI and Sentinel-1 C-band SAR RVI over Biebrza Marshes"
          >
            <img
              src={`${basePath}/maps/biebrza_s1_rvi.png`}
              alt="Real 2025 Sentinel-1 C-band SAR RVI over Biebrza Marshes"
              className="wb-map-layer"
            />
            <img
              src={`${basePath}/maps/biebrza_s2_ndvi.png`}
              alt="Real 2025 Sentinel-2 L2A NDVI over Biebrza Marshes"
              className="wb-map-layer"
              style={{ clipPath: `inset(0 ${100 - swipePct}% 0 0)` }}
            />

            <span className="wb-map-badge wb-map-badge-left">
              S2 NDVI · {realBiebrza.best_s2.date}
            </span>
            <span className="wb-map-badge wb-map-badge-right">
              S1 SAR RVI · {realBiebrza.best_s1.date}
            </span>
            <div className="wb-map-divider" style={{ left: `${swipePct}%` }} />
          </div>

          <div className="wb-slider-wrap">
            <label htmlFor="swathforge-swipe-slider" className="wb-slider-label">
              <span>Compare Optical NDVI (left) vs. C-band SAR RVI (right)</span>
              <span className="wb-meta-mono">{swipePct}%</span>
            </label>
            <input
              id="swathforge-swipe-slider"
              type="range"
              min={0}
              max={100}
              value={swipePct}
              onChange={(e) => setSwipePct(Number.parseInt(e.target.value, 10))}
              className="wb-slider-input"
            />
          </div>
        </div>

        {/* Right: Real 2025 STAC Acquisition Inspector */}
        <div className="lab-panel">
          <div className="lab-tabs" role="tablist" aria-label="Sensor collection">
            <button
              type="button"
              role="tab"
              aria-selected={sensorTab === 's2'}
              className={`lab-tab ${sensorTab === 's2' ? 'active' : ''}`}
              onClick={() => switchSensor('s2')}
            >
              Sentinel-2 L2A ({S2_SCENES.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={sensorTab === 's1'}
              className={`lab-tab ${sensorTab === 's1' ? 'active' : ''}`}
              onClick={() => switchSensor('s1')}
            >
              Sentinel-1 RTC ({S1_SCENES.length})
            </button>
          </div>

          <div className="wb-list wb-list-scroll">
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
                  className={`wb-scene-row ${isSelected ? 'active' : ''}`}
                >
                  <span className="wb-scene-date">{scene.date}</span>
                  <span className="wb-scene-metric">{primaryMetric}</span>
                  <span className={`wb-scene-valid ${scene.valid_pct < 80 ? 'warn' : ''}`}>
                    {scene.valid_pct.toFixed(1)}%
                  </span>
                </button>
              );
            })}
          </div>

          {activeScene && (
            <div className="wb-telemetry-foot">
              <span className="wb-query-label">Selected STAC Item ID</span>
              <code className="wb-stac-id">{activeScene.stac_id}</code>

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

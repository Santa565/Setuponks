import React from 'react';
import { FlaskConical, RefreshCw } from 'lucide-react';
import { AppState, CatalogData } from '../types';

interface Props {
  state: AppState;
  catalog: CatalogData;
  onUpdateMock: (patch: Record<string, unknown>) => void;
}

const WETNESS_OPTIONS = [
  { value: 1, label: '1 — Seco (Dry)' },
  { value: 3, label: '3 — Chispeando ligero' },
  { value: 4, label: '4 — Pista Húmeda (Damp / Wet)' },
  { value: 5, label: '5 — Mojado (Wet)' },
  { value: 6, label: '6 — Muy Mojado (Heavy Wet)' },
  { value: 7, label: '7 — Diluvio / Charcos' },
];

export const SimulatorDrawer: React.FC<Props> = ({ state, catalog, onUpdateMock }) => {
  const { session } = state;
  const { conditions } = session;

  return (
    <div className="sim-drawer">
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
        <div className="card-title" style={{ color: '#fbbf24' }}>
          <FlaskConical size={16} />
          Simulador de Pruebas (Activo mientras no estés dentro de la pista 3D de iRacing)
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            className="btn btn-sm"
            onClick={() => onUpdateMock({ use_imperial_units: !session.use_imperial_units })}
            title="Prueba cómo se adapta a iRacing en PSI/Galones vs kPa/Litros"
          >
            Unidades: {session.use_imperial_units ? 'Inglesas (PSI / gal)' : 'Métricas (kPa / L)'}
          </button>
          <button
            className="btn btn-sm"
            onClick={() => onUpdateMock({ reset_garage: true })}
          >
            <RefreshCw size={12} />
            Reiniciar Garaje
          </button>
          <button
            className="btn btn-sm"
            onClick={() => onUpdateMock({ track_temp_c: 44.5, air_temp_c: 31, track_wetness: 1 })}
          >
            Calor Extremo (44.5 °C)
          </button>
          <button
            className="btn btn-sm"
            onClick={() => onUpdateMock({ track_temp_c: 19.0, air_temp_c: 16, track_wetness: 5, wind_speed_kmh: 24 })}
          >
            Tormenta / Lluvia
          </button>
        </div>
      </div>

      <div className="sim-controls-grid">
        <div>
          <label className="control-label">Carro en sesión</label>
          <select
            className="select-field"
            value={session.car.raw_car_path}
            onChange={(e) => onUpdateMock({ car_path: e.target.value })}
          >
            {catalog.cars.map((c) => (
              <option key={c.car_id} value={c.car_id}>
                [{c.category}] {c.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="control-label">Circuito</label>
          <select
            className="select-field"
            value={session.track.track_id}
            onChange={(e) => onUpdateMock({ track_id: e.target.value })}
          >
            {catalog.tracks.map((t) => (
              <option key={t.track_id} value={t.track_id}>
                {t.name} ({t.length_km.toFixed(1)} km)
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="control-label">
            <span>Temp. Asfalto</span>
            <span className="mono" style={{ color: '#fb923c' }}>{conditions.track_temp_c.toFixed(1)} °C</span>
          </label>
          <input
            type="range"
            min={14}
            max={52}
            step={0.5}
            style={{ width: '100%', marginTop: 6 }}
            value={conditions.track_temp_c}
            onChange={(e) => onUpdateMock({ track_temp_c: parseFloat(e.target.value) })}
          />
        </div>

        <div>
          <label className="control-label">Estado de Lluvia (Tempest)</label>
          <select
            className="select-field"
            value={conditions.track_wetness || 1}
            onChange={(e) => onUpdateMock({ track_wetness: parseInt(e.target.value, 10) })}
          >
            {WETNESS_OPTIONS.map((w) => (
              <option key={w.value} value={w.value}>
                {w.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="control-label">
            <span>Viento</span>
            <span className="mono">{conditions.wind_speed_kmh.toFixed(0)} km/h</span>
          </label>
          <input
            type="range"
            min={0}
            max={45}
            step={1}
            style={{ width: '100%', marginTop: 6 }}
            value={conditions.wind_speed_kmh}
            onChange={(e) => onUpdateMock({ wind_speed_kmh: parseFloat(e.target.value) })}
          />
        </div>

        <div>
          <label className="control-label">Reglamento de Serie</label>
          <div className="choice-grid-3" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <button
              className={`choice-btn ${!session.is_fixed_setup ? 'selected' : ''}`}
              onClick={() => onUpdateMock({ is_fixed_setup: false })}
            >
              Open Setup
            </button>
            <button
              className={`choice-btn ${session.is_fixed_setup ? 'selected' : ''}`}
              onClick={() => onUpdateMock({ is_fixed_setup: true })}
            >
              Fixed Setup
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

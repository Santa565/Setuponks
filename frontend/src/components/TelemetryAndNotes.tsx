import React, { useEffect, useState } from 'react';
import { Fuel, Gauge, FileText, Save } from 'lucide-react';
import { AppState } from '../types';

interface Props {
  state: AppState;
  onSaveNote: (note: string) => void;
}

const CORNER_LABELS: Array<{
  key: 'LeftFront' | 'RightFront' | 'LeftRear' | 'RightRear';
  short: string;
}> = [
  { key: 'LeftFront', short: 'DI · Left Front' },
  { key: 'RightFront', short: 'DD · Right Front' },
  { key: 'LeftRear', short: 'TI · Left Rear' },
  { key: 'RightRear', short: 'TD · Right Rear' },
];

export const TelemetryAndNotes: React.FC<Props> = ({ state, onSaveNote }) => {
  const { telemetry } = state.session;
  const { fuel_plan, tire_targets, driver_tips_es } = state.plan;
  const [draftNote, setDraftNote] = useState(state.note);
  const [savedToast, setSavedToast] = useState(false);

  useEffect(() => {
    setDraftNote(state.note);
  }, [state.note, state.session.car.car_id, state.session.track.track_id]);

  const handleSave = () => {
    onSaveNote(draftNote);
    setSavedToast(true);
    setTimeout(() => setSavedToast(false), 1800);
  };

  return (
    <>
      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <Gauge size={14} color="#9ba1ad" />
            Neumáticos y Combustible
          </div>
          <span className="tag mono">
            {tire_targets.is_oval && tire_targets.oval_left_hot_kpa && tire_targets.oval_right_hot_kpa
              ? `Caliente Izq ${tire_targets.oval_left_hot_kpa[0]}-${tire_targets.oval_left_hot_kpa[1]} / Der ${tire_targets.oval_right_hot_kpa[0]}-${tire_targets.oval_right_hot_kpa[1]} kPa`
              : `Ventana caliente: ${tire_targets.target_hot_min_kpa}-${tire_targets.target_hot_max_kpa} kPa (${tire_targets.target_hot_min_psi}-${tire_targets.target_hot_max_psi} psi)`}
          </span>
        </div>

        <div className="tires-grid">
          {CORNER_LABELS.map(({ key, short }) => {
            const t = telemetry.tires[key];
            const isLeft = key === 'LeftFront' || key === 'LeftRear';
            const cMin =
              tire_targets.is_oval && tire_targets.oval_left_hot_kpa && tire_targets.oval_right_hot_kpa
                ? isLeft
                  ? tire_targets.oval_left_hot_kpa[0]
                  : tire_targets.oval_right_hot_kpa[0]
                : tire_targets.target_hot_min_kpa;
            const cMax =
              tire_targets.is_oval && tire_targets.oval_left_hot_kpa && tire_targets.oval_right_hot_kpa
                ? isLeft
                  ? tire_targets.oval_left_hot_kpa[1]
                  : tire_targets.oval_right_hot_kpa[1]
                : tire_targets.target_hot_max_kpa;
            const hotOk =
              t.last_hot_kpa >= cMin - 1.5 &&
              t.last_hot_kpa <= cMax + 1.5;

            return (
              <div className="tire-card" key={key}>
                <div className="tire-corner-title">
                  <span>{short}</span>
                  <span className="mono" style={{ color: '#9ba1ad' }}>
                    Frío: {t.cold_kpa > 0 ? `${t.cold_kpa.toFixed(0)} kPa` : '--'}
                  </span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                  <span style={{ fontSize: '0.72rem', color: '#6b7280' }}>Últ. Caliente:</span>
                  <span
                    className="mono"
                    style={{
                      fontSize: '0.88rem',
                      fontWeight: 700,
                      color: t.last_hot_kpa <= 0 ? '#6b7280' : hotOk ? '#9ec4ac' : '#d9be8c',
                    }}
                  >
                    {t.last_hot_kpa > 0 ? `${t.last_hot_kpa.toFixed(0)} kPa` : 'Sin lectura'}
                  </span>
                </div>
                {t.temps_omi_c.length === 3 && (
                  <div className="mono" style={{ fontSize: '0.69rem', color: '#9ba1ad', marginTop: 3 }}>
                    OMI: {t.temps_omi_c.map((c) => `${c.toFixed(0)}°`).join(' / ')}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div className="card-title" style={{ marginBottom: 8 }}>
          <Fuel size={14} color="#9ba1ad" />
          Estrategia de Combustible
        </div>
        <div className="fuel-summary-grid">
          <div className="metric-box">
            <div className="metric-label">Vueltas Est.</div>
            <div className="metric-value">{fuel_plan.estimated_laps}</div>
            <div className="metric-sub">~{fuel_plan.estimated_lap_time_s}s / vta</div>
          </div>
          <div className="metric-box">
            <div className="metric-label">Consumo</div>
            <div className="metric-value">{fuel_plan.fuel_per_lap_liters} L</div>
            <div className="metric-sub">por vuelta</div>
          </div>
          <div className="metric-box">
            <div className="metric-label">Carga Inicial</div>
            <div className="metric-value">
              {fuel_plan.recommended_start_liters} L
            </div>
            <div className="metric-sub">
              {fuel_plan.needs_pit_stop
                ? `Parada req. (${fuel_plan.total_fuel_needed_liters} L tot${fuel_plan.bop_limited ? ` · BoP ${fuel_plan.effective_tank_liters} L` : ''})`
                : fuel_plan.race_source_es || 'Sin parada'}
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <FileText size={14} color="#9ba1ad" />
            Referencias Técnicos ({state.session.car.name})
          </div>
        </div>
        <ul style={{ paddingLeft: 18, fontSize: '0.78rem', color: '#cbd5e1', display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 14 }}>
          {driver_tips_es.map((tip, idx) => (
            <li key={idx}>{tip}</li>
          ))}
        </ul>

        <div className="control-label">
          <span>Notas personales (Carro + Circuito)</span>
          {savedToast && <span style={{ color: '#9ec4ac' }}>Guardado</span>}
        </div>
        <textarea
          className="textarea-field"
          placeholder="Referencias de frenada, desgaste o cambios para final de carrera..."
          value={draftNote}
          onChange={(e) => setDraftNote(e.target.value)}
        />
        <div style={{ marginTop: 8, display: 'flex', justifyContent: 'flex-end' }}>
          <button className="btn btn-sm btn-primary" onClick={handleSave}>
            <Save size={13} />
            Guardar Nota
          </button>
        </div>
      </div>
    </>
  );
};

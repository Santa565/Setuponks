import React from 'react';
import { AppState, FuelPlan } from '../types';

interface Props {
  comfort: AppState['comfort'];
  fuelPlan?: FuelPlan;
  onUpdateComfort: (patch: Record<string, unknown>) => void;
}

export const ModeSelectorBar: React.FC<Props> = ({ comfort, fuelPlan, onUpdateComfort }) => {
  const current = comfort.balance_style === 'agile' ? 'esports' : comfort.balance_style;
  const isSafe = current === 'safe';
  const isEsports = current === 'esports';
  const isBalanced = current === 'balanced';

  return (
    <section className="card" style={{ padding: '14px 16px' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
        <button
          onClick={() =>
            onUpdateComfort({
              balance_style: 'safe',
              brake_stability: 'high_stability',
              kerb_absorption: 'normal',
            })
          }
          style={{
            background: isSafe ? '#17231c' : '#101215',
            border: isSafe ? '2px solid #4e8a64' : '1px solid #262b33',
            borderRadius: 6,
            padding: isSafe ? '11px 14px' : '12px 15px',
            textAlign: 'left',
            cursor: 'pointer',
            color: '#e6e8ec',
          }}
        >
          <div
            style={{
              fontWeight: 700,
              fontSize: '0.94rem',
              letterSpacing: '0.02em',
              color: isSafe ? '#9ec4ac' : '#e6e8ec',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>SETUP SAFE (SEGURO)</span>
            {isSafe && <span style={{ fontSize: '0.68rem', fontWeight: 700 }}>ACTIVO</span>}
          </div>
          <div style={{ fontSize: '0.74rem', color: '#9ba1ad', marginTop: 3 }}>
            Estable al frenar y acelerar, ideal para carrera constante.
          </div>
        </button>

        <button
          onClick={() =>
            onUpdateComfort({
              balance_style: 'esports',
              brake_stability: 'trail_rotation',
              kerb_absorption: 'stiff',
            })
          }
          style={{
            background: isEsports ? '#251717' : '#101215',
            border: isEsports ? '2px solid #b0463f' : '1px solid #262b33',
            borderRadius: 6,
            padding: isEsports ? '11px 14px' : '12px 15px',
            textAlign: 'left',
            cursor: 'pointer',
            color: '#e6e8ec',
          }}
        >
          <div
            style={{
              fontWeight: 700,
              fontSize: '0.94rem',
              letterSpacing: '0.02em',
              color: isEsports ? '#d99c98' : '#e6e8ec',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>SETUP ESPORTS</span>
            {isEsports && <span style={{ fontSize: '0.68rem', fontWeight: 700 }}>ACTIVO</span>}
          </div>
          <div style={{ fontSize: '0.74rem', color: '#9ba1ad', marginTop: 3 }}>
            Rotación agresiva, menos alerón y TC, mínimo peso.
          </div>
        </button>
      </div>

      {/* Barra compacta en 1 sola línea: Punto medio + Duración de sesión */}
      <div
        style={{
          marginTop: 11,
          paddingTop: 10,
          borderTop: '1px solid #262b33',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.75rem', color: '#9ba1ad', fontWeight: 600, marginRight: 4 }}>
            Duración:
          </span>
          <button
            className={`btn btn-sm ${comfort.session_goal === 'qualy' ? 'btn-primary' : ''}`}
            onClick={() => onUpdateComfort({ session_goal: 'qualy' })}
          >
            Qualy
          </button>
          <button
            className={`btn btn-sm ${comfort.session_goal !== 'qualy' && comfort.use_official_race_duration !== false ? 'btn-primary' : ''}`}
            title={fuelPlan?.race_source_es || 'Usar vueltas o minutos oficiales de la serie de iRacing'}
            onClick={() =>
              onUpdateComfort({
                session_goal: 'sprint',
                use_official_race_duration: true,
              })
            }
          >
            Auto Serie
          </button>
          {[15, 20, 30, 40, 45, 60].map((mins) => {
            const active =
              comfort.session_goal !== 'qualy' &&
              comfort.use_official_race_duration === false &&
              comfort.race_minutes === mins;
            return (
              <button
                key={mins}
                className={`btn btn-sm ${active ? 'btn-primary' : ''}`}
                onClick={() =>
                  onUpdateComfort({
                    session_goal: mins >= 40 ? 'endurance' : 'sprint',
                    race_minutes: mins,
                    use_official_race_duration: false,
                  })
                }
              >
                {mins}m
              </button>
            );
          })}
          {comfort.session_goal !== 'qualy' && (
            <label style={{ fontSize: '0.74rem', color: '#9ba1ad', marginLeft: 6, display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={comfort.formation_lap}
                onChange={(e) => onUpdateComfort({ formation_lap: e.target.checked })}
              />
              Vuelta formación
            </label>
          )}
        </div>

        <button
          className={`btn btn-sm ${isBalanced ? 'btn-primary' : ''}`}
          onClick={() =>
            onUpdateComfort({
              balance_style: 'balanced',
              brake_stability: 'normal',
              kerb_absorption: 'normal',
            })
          }
        >
          {isBalanced ? 'Balanceado (Activo)' : 'Punto medio: Balanceado'}
        </button>
      </div>
    </section>
  );
};

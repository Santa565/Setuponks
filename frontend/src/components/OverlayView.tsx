import React, { useState } from 'react';
import { CheckCircle2, Maximize2, Thermometer, CloudRain, Sparkles } from 'lucide-react';
import { AppState } from '../types';

interface Props {
  state: AppState;
  onExpandDashboard: () => void;
  onMockApply: (itemId: string) => void;
  onQuickBalance: (style: 'safe' | 'balanced' | 'esports') => void;
}

export const OverlayView: React.FC<Props> = ({
  state,
  onExpandDashboard,
  onMockApply,
  onQuickBalance,
}) => {
  const [showCompleted, setShowCompleted] = useState(false);
  const { session, plan, comfort, sto_status } = state;
  const isSimulator = session.source === 'simulator';

  const pendingItems = plan.checklist.filter((c) => c.status !== 'matched');
  const completedItems = plan.checklist.filter((c) => c.status === 'matched');

  const notifyInteraction = () => {
    window.setuponksDesktop?.notifyOverlayClick();
  };

  return (
    <div className="overlay-hud" onPointerDown={notifyInteraction}>
      <div className="overlay-drag-bar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontWeight: 800, fontSize: '0.84rem', letterSpacing: '0.04em' }}>
            SETUP<span style={{ color: '#38bdf8' }}>ONKS</span>
          </span>
          <span
            className="mono"
            style={{
              fontSize: '0.73rem',
              fontWeight: 700,
              padding: '2px 7px',
              borderRadius: 999,
              background: pendingItems.length === 0 ? 'rgba(16,185,129,0.2)' : 'rgba(245,158,11,0.2)',
              color: pendingItems.length === 0 ? '#34d399' : '#fbbf24',
            }}
          >
            {pendingItems.length === 0 ? '✓ LISTO' : `${pendingItems.length} por mover`}
          </span>
        </div>

        <div className="overlay-no-drag" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <button
            className="btn btn-sm btn-primary"
            title="Volver al Dashboard Completo (Alt + Tab o F8)"
            onClick={onExpandDashboard}
          >
            <Maximize2 size={12} />
            Dashboard
          </button>
        </div>
      </div>

      <div className="overlay-subbar">
        <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 240 }}>
          <strong style={{ color: '#f1f5f9' }}>{session.car.name}</strong>
          <div style={{ fontSize: '0.7rem', color: '#94a3b8' }}>{session.track.name}</div>
        </div>
        <div className="mono" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.74rem' }}>
          <span style={{ color: session.conditions.track_temp_c >= 38 ? '#fb923c' : '#34d399', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
            <Thermometer size={13} />
            {session.conditions.track_temp_c.toFixed(1)}°C
          </span>
          {session.conditions.track_wetness >= 4 && (
            <span style={{ color: '#38bdf8', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
              <CloudRain size={13} />
              MOJADO
            </span>
          )}
        </div>
      </div>

      <div
        className="overlay-no-drag"
        style={{
          padding: '6px 12px',
          borderBottom: '1px solid rgba(148,163,184,0.14)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          fontSize: '0.71rem',
          background: 'rgba(56,189,248,0.06)',
        }}
      >
        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {sto_status.last_inject?.ok
            ? `My Setups: ${sto_status.last_inject.game_relative_path}`
            : `Pulsa APPLY en iRacing tras mover:`}
        </span>
        <div style={{ display: 'flex', gap: 5, flexShrink: 0 }}>
          <button
            className="btn btn-sm"
            style={{ padding: '2px 7px', fontSize: '0.68rem' }}
            onClick={() => setShowCompleted(!showCompleted)}
          >
            {showCompleted ? 'Ocultar Listos' : `Listos (${completedItems.length})`}
          </button>
          {isSimulator && pendingItems.length > 0 && (
            <button
              className="btn btn-sm btn-emerald"
              style={{ padding: '2px 7px', fontSize: '0.68rem' }}
              onClick={() => onMockApply('all')}
            >
              <Sparkles size={11} />
              Apply
            </button>
          )}
        </div>
      </div>

      <div className="overlay-list overlay-no-drag">
        {pendingItems.length === 0 ? (
          <div
            style={{
              textAlign: 'center',
              padding: '24px 14px',
              background: 'rgba(16, 185, 129, 0.1)',
              border: '1px solid rgba(16, 185, 129, 0.35)',
              borderRadius: 10,
            }}
          >
            <CheckCircle2 size={32} color="#10b981" style={{ marginBottom: 6 }} />
            <div style={{ fontWeight: 800, fontSize: '0.94rem', color: '#34d399', marginBottom: 4 }}>
              ¡Garaje 100% Listo para Salir!
            </div>
            <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
              Gasolina: <strong className="mono">{plan.fuel_plan.recommended_start_liters} L</strong> ({plan.fuel_plan.estimated_laps} vtas)
              <br />
              Presión caliente ideal: <strong className="mono">{plan.tire_targets.target_hot_min_psi}-{plan.tire_targets.target_hot_max_psi} psi</strong>
            </div>
          </div>
        ) : (
          pendingItems.map((item) => (
            <div className="overlay-item" key={item.id}>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#f1f5f9' }}>
                  {item.parameter_es}
                </div>
                <div className="mono" style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                  {item.current_value} ➔ <strong style={{ color: '#fff' }}>{item.recommended_value}</strong>
                </div>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexShrink: 0 }}>
                <span
                  className="mono"
                  style={{
                    fontSize: '0.75rem',
                    fontWeight: 800,
                    color: '#090c10',
                    background: '#fbbf24',
                    padding: '3px 7px',
                    borderRadius: 6,
                  }}
                >
                  {item.action_es}
                </span>
                {isSimulator && (
                  <button
                    className="btn btn-sm"
                    style={{ padding: '3px 6px', fontSize: '0.67rem' }}
                    onClick={() => onMockApply(item.id)}
                  >
                    OK
                  </button>
                )}
              </div>
            </div>
          ))
        )}

        {showCompleted &&
          completedItems.map((item) => (
            <div className="overlay-item matched" key={item.id}>
              <span style={{ fontSize: '0.75rem', color: '#94a3b8', textDecoration: 'line-through' }}>
                ✓ {item.parameter_es}
              </span>
              <span className="mono" style={{ fontSize: '0.74rem', color: '#34d399', fontWeight: 700 }}>
                {item.current_value}
              </span>
            </div>
          ))}
      </div>

      <div className="overlay-footer overlay-no-drag">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.68rem', color: '#94a3b8' }}>
          <span>Estilo rápido:</span>
          <span>F8 o Alt+Tab → Dashboard</span>
        </div>
        <div className="choice-grid-3">
          <button
            className={`choice-btn ${comfort.balance_style === 'safe' ? 'selected' : ''}`}
            style={{ padding: '5px 4px', fontSize: '0.71rem' }}
            onClick={() => onQuickBalance('safe')}
          >
            SEGURO
          </button>
          <button
            className={`choice-btn ${comfort.balance_style === 'balanced' ? 'selected' : ''}`}
            style={{ padding: '5px 4px', fontSize: '0.71rem' }}
            onClick={() => onQuickBalance('balanced')}
          >
            Neutro
          </button>
          <button
            className={`choice-btn ${comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? 'selected' : ''}`}
            style={{
              padding: '5px 4px',
              fontSize: '0.71rem',
              borderColor: comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? '#ef4444' : undefined,
              color: comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? '#fca5a5' : undefined,
            }}
            onClick={() => onQuickBalance('esports')}
          >
            ESPORTS
          </button>
        </div>
      </div>
    </div>
  );
};

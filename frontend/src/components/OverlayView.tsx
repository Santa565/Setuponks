import React, { useState } from 'react';
import { CheckCircle2, Maximize2, Thermometer, CloudRain, Sparkles } from 'lucide-react';
import { AppState } from '../types';

interface Props {
  state: AppState;
  onExpandDashboard: () => void;
  onMockApply: (itemId: string) => void;
  onQuickBalance: (style: 'safe' | 'balanced' | 'agile') => void;
}

export const OverlayView: React.FC<Props> = ({
  state,
  onExpandDashboard,
  onMockApply,
  onQuickBalance,
}) => {
  const [showAll, setShowAll] = useState(false);
  const { session, plan, comfort } = state;
  const isSimulator = session.source === 'simulator';

  const pendingItems = plan.checklist.filter((c) => c.status !== 'matched');
  const visibleItems = showAll ? plan.checklist : pendingItems;

  const notifyInteraction = () => {
    window.setuponksDesktop?.notifyOverlayClick();
  };

  return (
    <div className="overlay-hud" onPointerDown={notifyInteraction}>
      {/* Barra superior arrastrable */}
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
              background: plan.comfort_score >= 90 ? 'rgba(16,185,129,0.2)' : 'rgba(245,158,11,0.2)',
              color: plan.comfort_score >= 90 ? '#34d399' : '#fbbf24',
            }}
          >
            {plan.comfort_score}% Confort
          </span>
        </div>

        <div className="overlay-no-drag" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <button
            className="btn btn-sm btn-primary"
            title="Volver al Dashboard Completo (Alt + Tab)"
            onClick={onExpandDashboard}
          >
            <Maximize2 size={12} />
            Dashboard
          </button>
        </div>
      </div>

      {/* Sub-barra Carro + Pista + Clima */}
      <div className="overlay-subbar">
        <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 235 }}>
          <strong style={{ color: '#f1f5f9' }}>{session.car.name}</strong>
          <div style={{ fontSize: '0.7rem', color: '#94a3b8' }}>{session.track.name}</div>
        </div>
        <div className="mono" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.74rem' }}>
          <span style={{ color: session.conditions.track_temp_c >= 38 ? '#fb923c' : '#34d399', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
            <Thermometer size={13} />
            {session.conditions.track_temp_c.toFixed(1)}°C
          </span>
          {session.conditions.track_wetness >= 2 && (
            <span style={{ color: '#38bdf8', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
              <CloudRain size={13} />
              W{session.conditions.track_wetness}
            </span>
          )}
        </div>
      </div>

      {/* Base sugerida + Filtro Pendientes/Todos */}
      <div
        className="overlay-no-drag"
        style={{
          padding: '7px 12px',
          borderBottom: '1px solid rgba(148,163,184,0.14)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          fontSize: '0.72rem',
          background: 'rgba(56,189,248,0.06)',
        }}
      >
        <span>
          Base: <strong className="mono" style={{ color: '#7dd3fc' }}>{plan.recommended_base_sto}</strong>
        </span>
        <div style={{ display: 'flex', gap: 5 }}>
          <button
            className="btn btn-sm"
            style={{ padding: '2px 7px', fontSize: '0.68rem' }}
            onClick={() => setShowAll(!showAll)}
          >
            {showAll ? `Solo Pendientes (${pendingItems.length})` : `Ver Todos (${plan.total_count})`}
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

      {/* Lista compacta del Garaje */}
      <div className="overlay-list overlay-no-drag">
        {pendingItems.length === 0 && !showAll ? (
          <div
            style={{
              textAlign: 'center',
              padding: '28px 14px',
              background: 'rgba(16, 185, 129, 0.08)',
              border: '1px solid rgba(16, 185, 129, 0.3)',
              borderRadius: 10,
            }}
          >
            <CheckCircle2 size={32} color="#10b981" style={{ marginBottom: 8 }} />
            <div style={{ fontWeight: 700, fontSize: '0.92rem', color: '#34d399', marginBottom: 4 }}>
              ¡Garaje 100% Listo para Salir!
            </div>
            <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
              Combustible: <strong className="mono">{plan.fuel_plan.recommended_start_liters} L</strong> ({plan.fuel_plan.estimated_laps} vtas)
              <br />
              Objetivo caliente: <strong className="mono">{plan.tire_targets.target_hot_min_kpa}-{plan.tire_targets.target_hot_max_kpa} kPa</strong>
            </div>
          </div>
        ) : (
          visibleItems.map((item) => {
            const isMatched = item.status === 'matched';
            return (
              <div className={`overlay-item ${isMatched ? 'matched' : ''}`} key={item.id}>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 600, color: '#f1f5f9' }}>
                    {isMatched ? '✓ ' : ''}{item.parameter_es}
                  </div>
                  <div className="mono" style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                    Actual: {item.current_value}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
                  <span
                    className="mono"
                    style={{
                      fontSize: '0.8rem',
                      fontWeight: 700,
                      color: isMatched ? '#34d399' : '#fbbf24',
                      background: isMatched ? 'rgba(16,185,129,0.12)' : 'rgba(245,158,11,0.14)',
                      padding: '3px 7px',
                      borderRadius: 6,
                    }}
                  >
                    {item.recommended_value}
                  </span>
                  {isSimulator && !isMatched && (
                    <button
                      className="btn btn-sm"
                      style={{ padding: '3px 6px', fontSize: '0.68rem' }}
                      onClick={() => onMockApply(item.id)}
                    >
                      OK
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Pie rápido para cambiar estilo sin salir de iRacing */}
      <div className="overlay-footer overlay-no-drag">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.69rem', color: '#94a3b8' }}>
          <span>Ajuste rápido en cabina:</span>
          <span>Alt+Tab → Dashboard Completo</span>
        </div>
        <div className="choice-grid-3">
          <button
            className={`choice-btn ${comfort.balance_style === 'safe' ? 'selected' : ''}`}
            style={{ padding: '5px 4px', fontSize: '0.71rem' }}
            onClick={() => onQuickBalance('safe')}
          >
            + Estable
          </button>
          <button
            className={`choice-btn ${comfort.balance_style === 'balanced' ? 'selected' : ''}`}
            style={{ padding: '5px 4px', fontSize: '0.71rem' }}
            onClick={() => onQuickBalance('balanced')}
          >
            Neutro
          </button>
          <button
            className={`choice-btn ${comfort.balance_style === 'agile' ? 'selected' : ''}`}
            style={{ padding: '5px 4px', fontSize: '0.71rem' }}
            onClick={() => onQuickBalance('agile')}
          >
            + Rotación
          </button>
        </div>
      </div>
    </div>
  );
};

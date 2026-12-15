import React from 'react';
import { ShieldCheck, Flame, Sliders, MessageSquareWarning, RotateCcw } from 'lucide-react';
import { AppState, CatalogData } from '../types';

interface Props {
  comfort: AppState['comfort'];
  symptomsCatalog: CatalogData['symptoms'];
  onUpdateComfort: (patch: Record<string, unknown>) => void;
}

export const ComfortAndFeedback: React.FC<Props> = ({
  comfort,
  symptomsCatalog,
  onUpdateComfort,
}) => {
  const isEsports = comfort.balance_style === 'esports' || comfort.balance_style === 'agile';
  const isSafe = comfort.balance_style === 'safe';

  const toggleSymptom = (id: string) => {
    const current = new Set(comfort.active_symptoms);
    if (current.has(id)) {
      current.delete(id);
    } else {
      current.add(id);
    }
    onUpdateComfort({ active_symptoms: Array.from(current) });
  };

  return (
    <>
      {/* Selector Principal Dual: SETUP SEGURO vs SETUP ESPORTS */}
      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <Sliders size={15} color="#38bdf8" />
            Tipo de Setup (Elige entre Seguro o Esports)
          </div>
          <span
            className="tag"
            style={{
              color: isEsports ? '#fca5a5' : '#6ee7b7',
              borderColor: isEsports ? 'rgba(239,68,68,0.4)' : 'rgba(16,185,129,0.4)',
              background: isEsports ? 'rgba(239,68,68,0.12)' : 'rgba(16,185,129,0.12)',
            }}
          >
            {isEsports ? 'MODO ESPORTS' : isSafe ? 'MODO SEGURO' : 'BALANCEADO'}
          </span>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 10 }}>
          <button
            onClick={() =>
              onUpdateComfort({
                balance_style: 'safe',
                brake_stability: 'high_stability',
                kerb_absorption: 'normal',
              })
            }
            style={{
              background: isSafe ? 'rgba(16, 185, 129, 0.14)' : '#090c10',
              border: isSafe ? '2px solid #10b981' : '1px solid rgba(148,163,184,0.2)',
              borderRadius: 10,
              padding: '12px 12px',
              textAlign: 'left',
              cursor: 'pointer',
              color: '#f1f5f9',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 800, fontSize: '0.9rem', color: isSafe ? '#34d399' : '#e2e8f0', marginBottom: 4 }}>
              <ShieldCheck size={18} color="#10b981" />
              SETUP SEGURO
            </div>
            <div style={{ fontSize: '0.73rem', color: '#94a3b8', lineHeight: 1.35 }}>
              Cola plantada, frenada recta sin trompos y margen seguro de gasolina. Ideal para consistencia.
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
              background: isEsports ? 'rgba(239, 68, 68, 0.14)' : '#090c10',
              border: isEsports ? '2px solid #ef4444' : '1px solid rgba(148,163,184,0.2)',
              borderRadius: 10,
              padding: '12px 12px',
              textAlign: 'left',
              cursor: 'pointer',
              color: '#f1f5f9',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 800, fontSize: '0.9rem', color: isEsports ? '#f87171' : '#e2e8f0', marginBottom: 4 }}>
              <Flame size={18} color="#ef4444" />
              SETUP ESPORTS
            </div>
            <div style={{ fontSize: '0.73rem', color: '#94a3b8', lineHeight: 1.35 }}>
              Agresivo: rotación rápida, rake alto, menos alerón/TC, diferencial libre, freno atrás y mínimo peso.
            </div>
          </button>
        </div>

        <div style={{ marginBottom: 14 }}>
          <button
            className={`choice-btn ${comfort.balance_style === 'balanced' ? 'selected' : ''}`}
            style={{ width: '100%', padding: '6px 8px', fontSize: '0.74rem' }}
            onClick={() =>
              onUpdateComfort({
                balance_style: 'balanced',
                brake_stability: 'normal',
                kerb_absorption: 'normal',
              })
            }
          >
            O usar punto intermedio: Balanceado / Neutro
          </button>
        </div>

        <div className="control-group">
          <div className="control-label">
            <span>Ajuste fino: Pianos y baches</span>
          </div>
          <div className="choice-grid-3">
            <button
              className={`choice-btn ${comfort.kerb_absorption === 'soft' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ kerb_absorption: 'soft' })}
            >
              Suave (Traga pianos)
            </button>
            <button
              className={`choice-btn ${comfort.kerb_absorption === 'normal' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ kerb_absorption: 'normal' })}
            >
              Estándar
            </button>
            <button
              className={`choice-btn ${comfort.kerb_absorption === 'stiff' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ kerb_absorption: 'stiff' })}
            >
              Rígido / Directo
            </button>
          </div>
        </div>

        <div className="control-group">
          <div className="control-label">
            <span>Ajuste fino: Frenada</span>
          </div>
          <div className="choice-grid-3">
            <button
              className={`choice-btn ${comfort.brake_stability === 'high_stability' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ brake_stability: 'high_stability' })}
            >
              Recto / Anti-Trompo
            </button>
            <button
              className={`choice-btn ${comfort.brake_stability === 'normal' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ brake_stability: 'normal' })}
            >
              Equilibrado
            </button>
            <button
              className={`choice-btn ${comfort.brake_stability === 'trail_rotation' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ brake_stability: 'trail_rotation' })}
            >
              Rotación (Trail)
            </button>
          </div>
        </div>

        <div className="control-group" style={{ marginBottom: 0 }}>
          <div className="control-label">
            <span>Formato de sesión y duración</span>
            <span className="mono" style={{ color: '#38bdf8' }}>
              {comfort.session_goal === 'qualy' ? 'Qualy' : `${comfort.race_minutes} min`}
            </span>
          </div>
          <div className="choice-grid-3" style={{ marginBottom: 8 }}>
            <button
              className={`choice-btn ${comfort.session_goal === 'qualy' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ session_goal: 'qualy' })}
            >
              Clasificación
            </button>
            <button
              className={`choice-btn ${comfort.session_goal === 'sprint' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ session_goal: 'sprint', race_minutes: 25 })}
            >
              Carrera Sprint
            </button>
            <button
              className={`choice-btn ${comfort.session_goal === 'endurance' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ session_goal: 'endurance', race_minutes: 45 })}
            >
              Stint Largo
            </button>
          </div>

          {comfort.session_goal !== 'qualy' && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              {[15, 20, 25, 30, 40, 45, 60].map((mins) => (
                <button
                  key={mins}
                  className={`btn btn-sm ${comfort.race_minutes === mins ? 'btn-primary' : ''}`}
                  onClick={() => onUpdateComfort({ race_minutes: mins })}
                >
                  {mins}m
                </button>
              ))}
              <label style={{ fontSize: '0.75rem', color: '#94a3b8', marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={comfort.formation_lap}
                  onChange={(e) => onUpdateComfort({ formation_lap: e.target.checked })}
                />
                Vuelta formación
              </label>
            </div>
          )}
        </div>
      </div>

      {/* Traductor Interactivo de Sensaciones */}
      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <MessageSquareWarning size={15} color="#f59e0b" />
            ¿Qué sientes en pista? (Ajuste por Sensaciones)
          </div>
          {comfort.active_symptoms.length > 0 && (
            <button
              className="btn btn-sm"
              onClick={() => onUpdateComfort({ active_symptoms: [] })}
            >
              <RotateCcw size={12} />
              Limpiar ({comfort.active_symptoms.length})
            </button>
          )}
        </div>
        <p style={{ fontSize: '0.76rem', color: '#94a3b8', marginBottom: 10 }}>
          Marca lo que sientes tras dar 2-3 vueltas; el ingeniero corregirá barras, frenos, alerón o presiones al instante:
        </p>
        <div className="symptoms-grid">
          {symptomsCatalog.map((sym) => {
            const isActive = comfort.active_symptoms.includes(sym.id);
            return (
              <button
                key={sym.id}
                className={`symptom-chip ${isActive ? 'active' : ''}`}
                title={sym.description}
                onClick={() => toggleSymptom(sym.id)}
              >
                <span className="symptom-phase">{sym.phase}</span>
                <span className="symptom-title">{sym.label}</span>
              </button>
            );
          })}
        </div>
      </div>
    </>
  );
};

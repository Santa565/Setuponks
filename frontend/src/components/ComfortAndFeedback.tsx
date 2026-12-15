import React from 'react';
import { ShieldCheck, Sliders, MessageSquareWarning, RotateCcw } from 'lucide-react';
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
      {/* Perfil de Comodidad del Piloto */}
      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <Sliders size={15} color="#38bdf8" />
            Tu Perfil de Comodidad al Volante
          </div>
          <span className="tag highlight">
            <ShieldCheck size={12} style={{ marginRight: 4, verticalAlign: 'middle' }} />
            Personalizado
          </span>
        </div>

        <div className="control-group">
          <div className="control-label">
            <span>Balance general del chasis</span>
          </div>
          <div className="choice-grid-3">
            <button
              className={`choice-btn ${comfort.balance_style === 'safe' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ balance_style: 'safe' })}
            >
              Seguro y Estable
            </button>
            <button
              className={`choice-btn ${comfort.balance_style === 'balanced' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ balance_style: 'balanced' })}
            >
              Balanceado
            </button>
            <button
              className={`choice-btn ${comfort.balance_style === 'agile' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ balance_style: 'agile' })}
            >
              Ágil / Rotación
            </button>
          </div>
        </div>

        <div className="control-group">
          <div className="control-label">
            <span>Comportamiento sobre pianos y baches</span>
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
            <span>Confianza en la frenada</span>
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
              Giro con Freno
            </button>
          </div>
        </div>

        <div className="control-group" style={{ marginBottom: 0 }}>
          <div className="control-label">
            <span>Formato de sesión y duración</span>
            <span className="mono" style={{ color: '#38bdf8' }}>
              {comfort.session_goal === 'qualy' ? 'Qualy (4 vtas)' : `${comfort.race_minutes} min`}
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
          Marca lo que te incomoda tras dar 2-3 vueltas; el ingeniero recalculará las barras, frenos, alerón o presiones al instante:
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

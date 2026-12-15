import React from 'react';
import { Sliders, MessageSquareWarning, RotateCcw } from 'lucide-react';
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
      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <Sliders size={14} color="#9ba1ad" />
            Ajustes Finos y Sesión
          </div>
          <span className="tag highlight">
            {isEsports ? 'ESPORTS' : isSafe ? 'SEGURO' : 'BALANCEADO'}
          </span>
        </div>


        <div className="control-group">
          <div className="control-label">
            <span>Pianos y baches</span>
          </div>
          <div className="choice-grid-3">
            <button
              className={`choice-btn ${comfort.kerb_absorption === 'soft' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ kerb_absorption: 'soft' })}
            >
              Suave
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
              Rígido
            </button>
          </div>
        </div>

        <div className="control-group">
          <div className="control-label">
            <span>Comportamiento en frenada</span>
          </div>
          <div className="choice-grid-3">
            <button
              className={`choice-btn ${comfort.brake_stability === 'high_stability' ? 'selected' : ''}`}
              onClick={() => onUpdateComfort({ brake_stability: 'high_stability' })}
            >
              Estable / Recto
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
            <span>Formato de sesión</span>
            <span className="mono" style={{ color: '#e6e8ec' }}>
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
              Sprint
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
              <label style={{ fontSize: '0.75rem', color: '#9ba1ad', marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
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

      <div className="card">
        <div className="card-header">
          <div className="card-title">
            <MessageSquareWarning size={14} color="#9ba1ad" />
            Corrección por Sensaciones en Pista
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
        <p style={{ fontSize: '0.75rem', color: '#9ba1ad', marginBottom: 10 }}>
          Selecciona cualquier síntoma que notes al manejar para recalcular barras, frenos, alerón o presiones:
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

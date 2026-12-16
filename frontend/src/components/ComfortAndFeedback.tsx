import React from 'react';
import { ArrowRight, RotateCcw } from 'lucide-react';
import { AppState, CatalogData } from '../types';

interface Props {
  comfort: AppState['comfort'];
  symptomsCatalog: CatalogData['symptoms'];
  pendingCount: number;
  onUpdateComfort: (patch: Record<string, unknown>) => void;
  onGoToGarage: () => void;
}

const SYMPTOM_GROUPS: Array<{
  groupTitle: string;
  items: Array<{ id: string; shortLabel: string }>;
}> = [
  {
    groupTitle: 'Al frenar y entrar a la curva',
    items: [
      { id: 'entry_understeer', shortLabel: 'No entra la trompa (sigue derecho)' },
      { id: 'entry_oversteer', shortLabel: 'Se va la cola frenando' },
      { id: 'brake_lockup', shortLabel: 'Bloquea ruedas o salta mucho el ABS' },
    ],
  },
  {
    groupTitle: 'En el centro y salida de la curva',
    items: [
      { id: 'mid_understeer', shortLabel: 'Empuja hacia afuera a mitad de curva' },
      { id: 'exit_oversteer', shortLabel: 'Patina o trompea al acelerar' },
    ],
  },
  {
    groupTitle: 'Pianos, rectas y desgaste',
    items: [
      { id: 'kerb_bounce', shortLabel: 'Salta o se descoloca en pianos y baches' },
      { id: 'slow_straights', shortLabel: 'Falta velocidad punta en las rectas' },
      { id: 'tires_overheating', shortLabel: 'Las llantas se calientan y resbalan rápido' },
    ],
  },
];

export const ComfortAndFeedback: React.FC<Props> = ({
  comfort,
  pendingCount,
  onUpdateComfort,
  onGoToGarage,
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
    <div className="card">
      <div className="card-header" style={{ marginBottom: 14 }}>
        <div>
          <div style={{ fontSize: '0.96rem', fontWeight: 700, color: '#e6e8ec' }}>
            ¿Cómo sentiste el carro?
          </div>
          <div style={{ fontSize: '0.76rem', color: '#9ba1ad', marginTop: 2 }}>
            Marca lo que sentiste en pista para corregir el garaje al instante.
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          {comfort.active_symptoms.length > 0 && (
            <button
              className="btn btn-sm"
              onClick={() => onUpdateComfort({ active_symptoms: [] })}
            >
              <RotateCcw size={12} />
              Desmarcar ({comfort.active_symptoms.length})
            </button>
          )}
          <button className="btn btn-primary btn-sm" onClick={onGoToGarage}>
            Ver ajustes en Garaje ({pendingCount})
            <ArrowRight size={13} />
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {SYMPTOM_GROUPS.map((group) => (
          <div key={group.groupTitle}>
            <div style={{ fontSize: '0.73rem', fontWeight: 700, color: '#9ba1ad', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: 7 }}>
              {group.groupTitle}
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 8 }}>
              {group.items.map((item) => {
                const isActive = comfort.active_symptoms.includes(item.id);
                return (
                  <button
                    key={item.id}
                    className={`symptom-chip ${isActive ? 'active' : ''}`}
                    style={{ padding: '11px 13px', fontSize: '0.82rem', fontWeight: 600 }}
                    onClick={() => toggleSymptom(item.id)}
                  >
                    {item.shortLabel}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      {/* Preferencias mecánicas rápidas en 2 columnas simples */}
      <div
        className="two-col-grid"
        style={{ marginTop: 18, paddingTop: 14, borderTop: '1px solid #262b33' }}
      >
        <div>
          <div className="control-label">Absorción en pianos y baches</div>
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

        <div>
          <div className="control-label">Preferencia al frenar</div>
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
              Rotación con freno
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

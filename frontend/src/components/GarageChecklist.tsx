import React from 'react';
import { CheckCircle2, ArrowRight, Wrench, FileCode2, Sparkles } from 'lucide-react';
import { ChecklistItem } from '../types';

interface Props {
  recommendedBaseSto: string;
  loadedSetupName: string;
  isSimulator: boolean;
  isFixedSetup: boolean;
  localStoFiles: string[];
  checklist: ChecklistItem[];
  onMockApply: (itemId: string) => void;
}

export const GarageChecklist: React.FC<Props> = ({
  recommendedBaseSto,
  loadedSetupName,
  isSimulator,
  isFixedSetup,
  localStoFiles,
  checklist,
  onMockApply,
}) => {
  // Agrupar por categoría preservando el orden del motor físico
  const grouped: Record<string, ChecklistItem[]> = {};
  for (const item of checklist) {
    if (!grouped[item.category]) {
      grouped[item.category] = [];
    }
    grouped[item.category].push(item);
  }

  const pendingCount = checklist.filter((c) => c.status !== 'matched').length;

  return (
    <div className="card">
      <div className="card-header">
        <div className="card-title">
          <Wrench size={15} color="#38bdf8" />
          Receta en Vivo del Garaje (Sincronización Automática con Apply)
        </div>
        {isSimulator && pendingCount > 0 && (
          <button className="btn btn-emerald btn-sm" onClick={() => onMockApply('all')}>
            <Sparkles size={13} />
            Simular &quot;Apply&quot; de Todo ({pendingCount})
          </button>
        )}
      </div>

      {!isFixedSetup && (
        <div className="base-sto-box">
          <div>
            <div style={{ fontSize: '0.73rem', color: '#94a3b8', marginBottom: 2 }}>
              Paso 1 en el Garaje de iRacing (Pestaña iRacing Setups):
            </div>
            <div style={{ fontSize: '0.92rem', fontWeight: 700, color: '#f1f5f9', display: 'flex', alignItems: 'center', gap: 7 }}>
              <FileCode2 size={16} color="#38bdf8" />
              Cargar base sugerida: <span className="mono" style={{ color: '#38bdf8' }}>{recommendedBaseSto}</span>
            </div>
            {localStoFiles.length > 0 && (
              <div style={{ fontSize: '0.72rem', color: '#64748b', marginTop: 3 }}>
                Setups guardados en tu PC para este carro: {localStoFiles.slice(0, 4).join(', ')}
              </div>
            )}
          </div>
          <div className="tag">
            Activo: <span className="mono">{loadedSetupName}</span>
          </div>
        </div>
      )}

      {Object.entries(grouped).map(([category, items]) => (
        <div className="category-block" key={category}>
          <div className="category-heading">{category}</div>
          <div className="checklist-rows">
            {items.map((item) => {
              const isMatched = item.status === 'matched';
              const rowClass = isMatched
                ? 'check-row matched'
                : item.priority === 'critical'
                ? 'check-row adjust critical'
                : 'check-row adjust';

              return (
                <div className={rowClass} key={item.id}>
                  <div>
                    <div className="param-title">
                      {isMatched ? (
                        <CheckCircle2 size={16} color="#10b981" />
                      ) : (
                        <span
                          style={{
                            width: 8,
                            height: 8,
                            borderRadius: '50%',
                            background: item.priority === 'critical' ? '#ef4444' : '#f59e0b',
                            display: 'inline-block',
                          }}
                        />
                      )}
                      {item.parameter_es}
                    </div>
                    <div className="param-reason">{item.reason_es}</div>
                  </div>

                  <div className="values-compare">
                    <div className="val-box">
                      <div className="val-caption">En garaje</div>
                      <div className="val-current">{item.current_value}</div>
                    </div>
                    <ArrowRight size={14} color="#64748b" />
                    <div className="val-box">
                      <div className="val-caption">{isMatched ? 'Listo' : 'Ajustar a'}</div>
                      <div className={`val-target ${isMatched ? 'ok' : ''}`}>
                        {item.recommended_value}
                      </div>
                    </div>
                    {isSimulator && !isMatched && (
                      <button
                        className="btn btn-sm"
                        title="Simular que aplicaste este clic en el garaje de iRacing"
                        onClick={() => onMockApply(item.id)}
                      >
                        Aplicar
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
};

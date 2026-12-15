import React, { useState } from 'react';
import {
  Check,
  ArrowRight,
  Wrench,
  FileCode2,
  RefreshCw,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { ChecklistItem } from '../types';

interface Props {
  recommendedBaseSto: string;
  loadedSetupName: string;
  isSimulator: boolean;
  isFixedSetup: boolean;
  localStoFiles: string[];
  checklist: ChecklistItem[];
  onMockApply: (itemId: string) => void;
  onReanchorBaseline: () => void;
}

export const GarageChecklist: React.FC<Props> = ({
  recommendedBaseSto,
  loadedSetupName,
  isSimulator,
  isFixedSetup,
  localStoFiles,
  checklist,
  onMockApply,
  onReanchorBaseline,
}) => {
  const [showCompleted, setShowCompleted] = useState<boolean>(true);

  const pendingItems = checklist.filter((c) => c.status !== 'matched');
  const completedItems = checklist.filter((c) => c.status === 'matched');

  return (
    <div className="card">
      <div className="card-header">
        <div className="card-title">
          <Wrench size={14} color="#9ba1ad" />
          Ajustes del Garaje ({pendingItems.length} pendientes · {completedItems.length} aplicados)
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          {!isSimulator && (
            <button
              className="btn btn-sm"
              title="Recalcular ajustes tomando como punto de partida el setup que tienes cargado ahora"
              onClick={onReanchorBaseline}
            >
              <RefreshCw size={12} />
              Usar Garaje Actual como Base
            </button>
          )}
          {isSimulator && pendingItems.length > 0 && (
            <button className="btn btn-emerald btn-sm" onClick={() => onMockApply('all')}>
              Aplicar Todo en Simulador ({pendingItems.length})
            </button>
          )}
        </div>
      </div>

      <div
        style={{
          background: '#13161b',
          border: '1px solid #262b33',
          borderRadius: 6,
          padding: '9px 12px',
          fontSize: '0.77rem',
          color: '#9ba1ad',
          marginBottom: 12,
          lineHeight: 1.4,
        }}
      >
        <strong style={{ color: '#e6e8ec' }}>Instrucción:</strong> Ajusta en iRacing los valores pendientes y pulsa el botón{' '}
        <strong style={{ color: '#e6e8ec' }}>APPLY</strong> abajo en el garaje. Al pulsar Apply, cada fila pasará automáticamente a la sección de aplicados.
      </div>

      {!isFixedSetup && (
        <div className="base-sto-box">
          <div>
            <div style={{ fontSize: '0.72rem', color: '#9ba1ad', marginBottom: 2 }}>
              Archivo base sugerido en &quot;iRacing Setups&quot; (o carpeta !_Setuponks en &quot;My Setups&quot;):
            </div>
            <div style={{ fontSize: '0.88rem', fontWeight: 700, color: '#e6e8ec', display: 'flex', alignItems: 'center', gap: 7 }}>
              <FileCode2 size={15} color="#9ba1ad" />
              <span className="mono">{recommendedBaseSto}</span>
            </div>
            {localStoFiles.length > 0 && (
              <div style={{ fontSize: '0.71rem', color: '#6b7280', marginTop: 2 }}>
                En tu carpeta local: {localStoFiles.slice(0, 4).join(', ')}
              </div>
            )}
          </div>
          <div className="tag">
            Activo: <span className="mono">{loadedSetupName}</span>
          </div>
        </div>
      )}

      <div className="category-block">
        <div className="category-heading" style={{ color: pendingItems.length === 0 ? '#9ec4ac' : '#d9be8c' }}>
          {pendingItems.length === 0
            ? 'SIN AJUSTES PENDIENTES'
            : `PENDIENTES POR AJUSTAR (${pendingItems.length})`}
        </div>

        {pendingItems.length === 0 ? (
          <div
            style={{
              background: '#17231c',
              border: '1px solid #2c4a37',
              borderRadius: 6,
              padding: '20px 16px',
              textAlign: 'center',
            }}
          >
            <div style={{ fontSize: '0.96rem', fontWeight: 700, color: '#9ec4ac', marginBottom: 4 }}>
              Garaje configurado al 100%
            </div>
            <div style={{ fontSize: '0.78rem', color: '#9ba1ad' }}>
              Todos los parámetros coinciden con las condiciones actuales de pista y el modo seleccionado.
            </div>
          </div>
        ) : (
          <div className="checklist-rows">
            {pendingItems.map((item) => (
              <div
                className={`check-row adjust ${item.priority === 'critical' ? 'critical' : ''}`}
                key={item.id}
              >
                <div>
                  <div style={{ fontSize: '0.68rem', color: '#9ba1ad', fontWeight: 600, marginBottom: 2 }}>
                    {item.category} · <span className="mono">{item.garage_location_es}</span>
                  </div>
                  <div className="param-title">{item.parameter_es}</div>
                  <div className="param-reason">{item.reason_es}</div>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 5 }}>
                  <div
                    className="mono"
                    style={{
                      fontSize: '0.82rem',
                      fontWeight: 700,
                      color: item.priority === 'critical' ? '#f2dad8' : '#111315',
                      background: item.priority === 'critical' ? '#8c3732' : '#c29648',
                      padding: '3px 9px',
                      borderRadius: 4,
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {item.action_es}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.77rem' }}>
                    <span className="mono" style={{ color: '#9ba1ad' }}>
                      Actual: {item.current_value}
                    </span>
                    <ArrowRight size={13} color="#6b7280" />
                    <strong className="mono" style={{ color: '#e6e8ec' }}>
                      Objetivo: {item.recommended_value}
                    </strong>
                    {isSimulator && (
                      <button
                        className="btn btn-sm"
                        style={{ marginLeft: 4 }}
                        onClick={() => onMockApply(item.id)}
                      >
                        Aplicar
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {completedItems.length > 0 && (
        <div className="category-block" style={{ marginTop: 14 }}>
          <button
            onClick={() => setShowCompleted(!showCompleted)}
            style={{
              width: '100%',
              background: 'transparent',
              border: 'none',
              borderBottom: '1px solid #262b33',
              paddingBottom: 6,
              marginBottom: 8,
              color: '#9ec4ac',
              fontSize: '0.73rem',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              cursor: 'pointer',
            }}
          >
            <span>Aplicados en Garaje ({completedItems.length})</span>
            {showCompleted ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>

          {showCompleted && (
            <div className="checklist-rows">
              {completedItems.map((item) => (
                <div
                  className="check-row matched"
                  key={item.id}
                  style={{ padding: '7px 12px' }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Check size={14} color="#76ad8b" />
                    <span style={{ fontSize: '0.82rem', color: '#9ba1ad', textDecoration: 'line-through' }}>
                      {item.parameter_es}
                    </span>
                  </div>
                  <span
                    className="mono"
                    style={{
                      fontSize: '0.79rem',
                      fontWeight: 600,
                      color: '#9ec4ac',
                    }}
                  >
                    {item.current_value}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

import React, { useState } from 'react';
import {
  CheckCircle2,
  ArrowRight,
  Wrench,
  FileCode2,
  Sparkles,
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
          <Wrench size={15} color="#38bdf8" />
          Pasos en el Garaje de iRacing ({pendingItems.length} por mover · {completedItems.length} listos)
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          {!isSimulator && (
            <button
              className="btn btn-sm"
              title="Si acabas de cargar otro archivo .sto en iRacing, pulsa aquí para recalcular los clics desde ese setup"
              onClick={onReanchorBaseline}
            >
              <RefreshCw size={12} />
              Tomar Garaje Actual como Base
            </button>
          )}
          {isSimulator && pendingItems.length > 0 && (
            <button className="btn btn-emerald btn-sm" onClick={() => onMockApply('all')}>
              <Sparkles size={13} />
              Simular &quot;Apply&quot; de Todo ({pendingItems.length})
            </button>
          )}
        </div>
      </div>

      {/* Instrucción clara sobre el botón Apply de iRacing */}
      <div
        style={{
          background: 'rgba(56, 189, 248, 0.08)',
          border: '1px solid rgba(56, 189, 248, 0.25)',
          borderRadius: 9,
          padding: '9px 13px',
          fontSize: '0.78rem',
          color: '#cbd5e1',
          marginBottom: 12,
          lineHeight: 1.4,
        }}
      >
        <strong style={{ color: '#7dd3fc' }}>¿Cómo funciona?</strong> Cambia en iRacing los pasos de la lista{' '}
        <strong>Por Mover</strong> y pulsa el botón <strong>APPLY</strong> abajo en el garaje del juego. Apenas pulses{' '}
        <strong>Apply</strong>, cada paso se tachará solo y bajará a <strong>Ya Listos ✓</strong>.
      </div>

      {!isFixedSetup && (
        <div className="base-sto-box">
          <div>
            <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginBottom: 2 }}>
              Base recomendada en pestaña &quot;iRacing Setups&quot; (o !_Setuponks en &quot;My Setups&quot;):
            </div>
            <div style={{ fontSize: '0.9rem', fontWeight: 700, color: '#f1f5f9', display: 'flex', alignItems: 'center', gap: 7 }}>
              <FileCode2 size={16} color="#38bdf8" />
              <span className="mono" style={{ color: '#38bdf8' }}>{recommendedBaseSto}</span>
            </div>
            {localStoFiles.length > 0 && (
              <div style={{ fontSize: '0.71rem', color: '#64748b', marginTop: 2 }}>
                En tu carpeta del carro: {localStoFiles.slice(0, 4).join(', ')}
              </div>
            )}
          </div>
          <div className="tag">
            Cargado: <span className="mono">{loadedSetupName}</span>
          </div>
        </div>
      )}

      {/* BLOQUE 1: PASOS PENDIENTES POR MOVER */}
      <div className="category-block">
        <div className="category-heading" style={{ color: pendingItems.length === 0 ? '#10b981' : '#fbbf24' }}>
          {pendingItems.length === 0
            ? '✓ 0 PASOS PENDIENTES'
            : `1. PASOS POR MOVER EN EL GARAJE (${pendingItems.length})`}
        </div>

        {pendingItems.length === 0 ? (
          <div
            style={{
              background: 'rgba(16, 185, 129, 0.1)',
              border: '1px solid rgba(16, 185, 129, 0.4)',
              borderRadius: 11,
              padding: '22px 16px',
              textAlign: 'center',
            }}
          >
            <CheckCircle2 size={36} color="#10b981" style={{ marginBottom: 6 }} />
            <div style={{ fontSize: '1.05rem', fontWeight: 800, color: '#34d399', marginBottom: 3 }}>
              ¡Carro 100% Listo para Salir a Pista!
            </div>
            <div style={{ fontSize: '0.8rem', color: '#94a3b8' }}>
              Todos los parámetros de tu garaje coinciden con las condiciones actuales de la pista y tu perfil de confort.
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
                  <div style={{ fontSize: '0.68rem', color: '#38bdf8', fontWeight: 700, marginBottom: 2 }}>
                    {item.category} · <span className="mono">{item.garage_location_es}</span>
                  </div>
                  <div className="param-title">{item.parameter_es}</div>
                  <div className="param-reason">{item.reason_es}</div>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 5 }}>
                  <div
                    className="mono"
                    style={{
                      fontSize: '0.86rem',
                      fontWeight: 800,
                      color: '#090c10',
                      background: item.priority === 'critical' ? '#f87171' : '#fbbf24',
                      padding: '4px 10px',
                      borderRadius: 6,
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {item.action_es}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.78rem' }}>
                    <span className="mono" style={{ color: '#94a3b8' }}>
                      Tienes: {item.current_value}
                    </span>
                    <ArrowRight size={13} color="#64748b" />
                    <strong className="mono" style={{ color: '#f1f5f9' }}>
                      Pon: {item.recommended_value}
                    </strong>
                    {isSimulator && (
                      <button
                        className="btn btn-sm"
                        style={{ marginLeft: 4 }}
                        onClick={() => onMockApply(item.id)}
                      >
                        Simular Apply
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* BLOQUE 2: PASOS YA APLICADOS (VERDES / TACHADOS) */}
      {completedItems.length > 0 && (
        <div className="category-block" style={{ marginTop: 14 }}>
          <button
            onClick={() => setShowCompleted(!showCompleted)}
            style={{
              width: '100%',
              background: 'transparent',
              border: 'none',
              borderBottom: '1px solid rgba(16, 185, 129, 0.28)',
              paddingBottom: 6,
              marginBottom: 8,
              color: '#34d399',
              fontSize: '0.75rem',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              cursor: 'pointer',
            }}
          >
            <span>✓ Ya Listos en tu Garaje ({completedItems.length})</span>
            {showCompleted ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>

          {showCompleted && (
            <div className="checklist-rows">
              {completedItems.map((item) => (
                <div
                  className="check-row matched"
                  key={item.id}
                  style={{ padding: '8px 12px' }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <CheckCircle2 size={16} color="#10b981" />
                    <span style={{ fontSize: '0.83rem', color: '#cbd5e1', textDecoration: 'line-through', opacity: 0.85 }}>
                      {item.parameter_es}
                    </span>
                  </div>
                  <span
                    className="mono"
                    style={{
                      fontSize: '0.8rem',
                      fontWeight: 700,
                      color: '#34d399',
                    }}
                  >
                    ✓ {item.current_value}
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

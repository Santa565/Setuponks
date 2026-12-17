import React, { useState } from 'react';
import {
  Check,
  ArrowRight,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  Save,
} from 'lucide-react';
import { ChecklistItem, StoStatus } from '../types';

interface Props {
  recommendedBaseSto: string;
  loadedSetupName: string;
  isSimulator: boolean;
  isFixedSetup: boolean;
  techPassed?: boolean;
  techFailures?: string[];
  checklist: ChecklistItem[];
  stoStatus: StoStatus;
  onMockApply: (itemId: string) => void;
  onReanchorBaseline: () => void;
  onSaveCombo: () => Promise<string>;
}

export const GarageChecklist: React.FC<Props> = ({
  recommendedBaseSto,
  loadedSetupName,
  isSimulator,
  isFixedSetup,
  techPassed = true,
  techFailures = [],
  checklist,
  stoStatus,
  onMockApply,
  onReanchorBaseline,
  onSaveCombo,
}) => {
  const [showCompleted, setShowCompleted] = useState<boolean>(false);
  const [saving, setSaving] = useState<boolean>(false);
  const [saveMsg, setSaveMsg] = useState<string>('');

  const pendingItems = checklist.filter((c) => c.status !== 'matched');
  const completedItems = checklist.filter((c) => c.status === 'matched');

  const handleSaveClick = async () => {
    setSaving(true);
    try {
      const msg = await onSaveCombo();
      setSaveMsg(msg);
      setTimeout(() => setSaveMsg(''), 4000);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="card">
      {/* Cabecera corta y directa */}
      <div className="card-header" style={{ marginBottom: 10 }}>
        <div>
          <div style={{ fontSize: '0.94rem', fontWeight: 700, color: !techPassed ? '#f2dad8' : '#e6e8ec' }}>
            {!techPassed
              ? 'Inspeccion tecnica fallida — corrige las alturas marcadas en rojo'
              : pendingItems.length === 0
              ? 'Garaje listo para salir a pista'
              : `${pendingItems.length} ${pendingItems.length === 1 ? 'ajuste por mover' : 'ajustes por mover'} en el garaje`}
          </div>
          <div style={{ fontSize: '0.75rem', color: '#9ba1ad', marginTop: 2 }}>
            {!isFixedSetup && (
              <>
                Base: <strong className="mono" style={{ color: '#e6e8ec' }}>{recommendedBaseSto}</strong> (activo:{' '}
                <span className="mono">{loadedSetupName}</span>) ·{' '}
              </>
            )}
            Mueve los valores y pulsa <strong>Aplicar</strong> en iRacing.
          </div>
        </div>

        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {!isSimulator && (
            <button
              className="btn btn-sm"
              title="Tomar el setup que acabas de cargar en iRacing como punto de partida"
              onClick={onReanchorBaseline}
            >
              <RefreshCw size={12} />
              Re-leer base
            </button>
          )}
          {isSimulator && pendingItems.length > 0 && (
            <button className="btn btn-emerald btn-sm" onClick={() => onMockApply('all')}>
              Simular Aplicar Todo ({pendingItems.length})
            </button>
          )}
        </div>
      </div>

      {/* Lista ultra limpia: 1 sola fila por ajuste, sin párrafos debajo */}
      {pendingItems.length === 0 && techPassed ? (
        <div
          style={{
            background: '#17231c',
            border: '1px solid #2c4a37',
            borderRadius: 6,
            padding: '18px 16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div>
            <div style={{ fontSize: '0.92rem', fontWeight: 700, color: '#9ec4ac' }}>
              Todo configurado al 100%
            </div>
            <div style={{ fontSize: '0.77rem', color: '#9ba1ad', marginTop: 2 }}>
              Guarda este setup para que la próxima vez en esta pista se cargue en un clic.
            </div>
          </div>
          <button className="btn btn-emerald" disabled={saving} onClick={handleSaveClick}>
            <Save size={14} />
            {saving ? 'Guardando...' : 'Guardar setup para este carro y pista'}
          </button>
        </div>
      ) : pendingItems.length === 0 && !techPassed ? (
        <div
          style={{
            background: '#281616',
            border: '1px solid #8c3732',
            borderRadius: 6,
            padding: '16px',
            color: '#f2dad8',
          }}
        >
          <div style={{ fontSize: '0.9rem', fontWeight: 700 }}>
            Inspeccion tecnica no superada en iRacing
          </div>
          <div style={{ fontSize: '0.77rem', color: '#e8c5c2', marginTop: 4 }}>
            {techFailures.join(' ') || 'Revisa la altura de marcha estatica o el asiento del muelle en el garaje.'}
          </div>
        </div>
      ) : (
        <div className="checklist-rows">
          {pendingItems.map((item) => {
            const tabOnly = item.garage_location_es.split('›')[0]?.trim() || item.category;
            return (
              <div
                className={`check-row adjust ${item.priority === 'critical' ? 'critical' : ''}`}
                key={item.id}
                style={{ padding: '9px 13px' }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 9, minWidth: 0, flexWrap: 'wrap' }}>
                  <span
                    className="mono"
                    style={{
                      fontSize: '0.67rem',
                      fontWeight: 700,
                      padding: '2px 7px',
                      borderRadius: 4,
                      background: '#20242b',
                      border: '1px solid #383e4a',
                      color: '#9ba1ad',
                      whiteSpace: 'nowrap',
                    }}
                    title={item.garage_location_es}
                  >
                    {tabOnly}
                  </span>
                  <span style={{ fontSize: '0.86rem', fontWeight: 600, color: '#e6e8ec' }}>
                    {item.parameter_es}
                  </span>
                  <span className="help-dot" title={`${item.garage_location_es} — ${item.reason_es}`}>
                    ?
                  </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                  <div className="mono" style={{ fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <span style={{ color: '#9ba1ad' }}>{item.current_value}</span>
                    <ArrowRight size={13} color="#6b7280" />
                    <strong style={{ color: '#e6e8ec', fontSize: '0.86rem' }}>{item.recommended_value}</strong>
                  </div>

                  <span
                    className="mono"
                    style={{
                      fontSize: '0.78rem',
                      fontWeight: 700,
                      color: item.priority === 'critical' ? '#f2dad8' : '#111315',
                      background: item.priority === 'critical' ? '#8c3732' : '#c29648',
                      padding: '3px 9px',
                      borderRadius: 4,
                      minWidth: 120,
                      textAlign: 'center',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {item.action_es}
                  </span>

                  {isSimulator && (
                    <button className="btn btn-sm" onClick={() => onMockApply(item.id)}>
                      OK
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Pie limpio: Guardar para próximas carreras + Desplegable de ya aplicados */}
      <div
        style={{
          marginTop: 14,
          paddingTop: 12,
          borderTop: '1px solid #262b33',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <button className="btn btn-sm btn-primary" disabled={saving} onClick={handleSaveClick}>
            <Save size={13} />
            {saving ? 'Guardando...' : 'Guardar mis opciones y setup para esta pista'}
          </button>
          {saveMsg ? (
            <span style={{ fontSize: '0.76rem', color: '#9ec4ac' }}>{saveMsg}</span>
          ) : stoStatus.last_inject?.ok ? (
            <span className="mono" style={{ fontSize: '0.73rem', color: '#9ba1ad' }}>
              En My Setups: {stoStatus.last_inject.game_relative_path}
            </span>
          ) : null}
        </div>

        {completedItems.length > 0 && (
          <button
            className="btn btn-sm"
            onClick={() => setShowCompleted(!showCompleted)}
          >
            <Check size={13} color="#76ad8b" />
            {showCompleted ? `Ocultar listos (${completedItems.length})` : `Ver ya listos (${completedItems.length})`}
            {showCompleted ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
          </button>
        )}
      </div>

      {showCompleted && completedItems.length > 0 && (
        <div className="checklist-rows" style={{ marginTop: 10 }}>
          {completedItems.map((item) => (
            <div
              className="check-row matched"
              key={item.id}
              style={{ padding: '6px 12px' }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <Check size={13} color="#76ad8b" />
                <span style={{ fontSize: '0.8rem', color: '#9ba1ad' }}>
                  {item.parameter_es}
                </span>
              </div>
              <span className="mono" style={{ fontSize: '0.78rem', fontWeight: 600, color: '#9ec4ac' }}>
                {item.current_value}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

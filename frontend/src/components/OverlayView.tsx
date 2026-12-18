import React, { useRef, useState } from 'react';
import { Check, Maximize2, Thermometer, CloudRain, Upload, Save } from 'lucide-react';
import { saveCurrentComboSetup, updateComfort, uploadExternalStoFile } from '../api';
import { AppState } from '../types';

interface Props {
  state: AppState;
  onExpandDashboard: () => void;
  onMockApply: (itemId: string) => void;
  onQuickBalance: (style: 'safe' | 'balanced' | 'esports') => void;
  onStateChange: (next: AppState) => void;
}

export const OverlayView: React.FC<Props> = ({
  state,
  onExpandDashboard,
  onMockApply,
  onQuickBalance,
  onStateChange,
}) => {
  const [showCompleted, setShowCompleted] = useState(false);
  const [quickStoMsg, setQuickStoMsg] = useState<string>('');
  const overlayStoRef = useRef<HTMLInputElement>(null);
  const { session, plan, comfort, sto_status } = state;
  const isSimulator = session.source === 'simulator';

  const handleOverlayStoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const res = await uploadExternalStoFile(file);
    if (res.result.ok) {
      const next = await updateComfort({ respect_sto_chassis: true });
      onStateChange(next);
    } else {
      onStateChange(res.state);
    }
    setQuickStoMsg(res.result.message);
    setTimeout(() => setQuickStoMsg(''), 6000);
    e.target.value = '';
  };

  const handleOverlaySaveSto = async () => {
    const res = await saveCurrentComboSetup();
    onStateChange(res.state);
    setQuickStoMsg(res.result.message);
    setTimeout(() => setQuickStoMsg(''), 5000);
  };

  const pendingItems = plan.checklist.filter((c) => c.status !== 'matched');
  const completedItems = plan.checklist.filter((c) => c.status === 'matched');

  const notifyInteraction = () => {
    window.setuponksDesktop?.notifyOverlayClick();
  };

  return (
    <div className="overlay-hud" onPointerDown={notifyInteraction}>
      <div className="overlay-drag-bar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontWeight: 700, fontSize: '0.82rem', letterSpacing: '0.04em', color: '#e6e8ec' }}>
            SETUPONKS
          </span>
          <span
            className="mono"
            style={{
              fontSize: '0.72rem',
              fontWeight: 600,
              padding: '2px 7px',
              borderRadius: 4,
              background:
                plan.tech_inspection_passed === false
                  ? '#281616'
                  : pendingItems.length === 0
                  ? '#17231c'
                  : '#241f16',
              border:
                plan.tech_inspection_passed === false
                  ? '1px solid #8c3732'
                  : pendingItems.length === 0
                  ? '1px solid #2c4a37'
                  : '1px solid #4d3d22',
              color:
                plan.tech_inspection_passed === false
                  ? '#f2dad8'
                  : pendingItems.length === 0
                  ? '#9ec4ac'
                  : '#d9be8c',
            }}
          >
            {plan.tech_inspection_passed === false
              ? 'INSPECCION FALLIDA'
              : pendingItems.length === 0
              ? 'LISTO'
              : `${pendingItems.length} pendientes`}
          </span>
        </div>

        <div className="overlay-no-drag" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <button
            className="btn btn-sm btn-primary"
            title="Volver a Ventana Completa (Alt + Tab o F8)"
            onClick={onExpandDashboard}
          >
            <Maximize2 size={12} />
            Expandir
          </button>
        </div>
      </div>

      <div className="overlay-subbar">
        <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 240 }}>
          <strong style={{ color: '#e6e8ec' }}>{session.car.name}</strong>
          <div style={{ fontSize: '0.7rem', color: '#9ba1ad' }}>{session.track.name}</div>
        </div>
        <div className="mono" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.74rem' }}>
          <span style={{ color: session.conditions.track_temp_c >= 38 ? '#d99c98' : '#e6e8ec', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
            <Thermometer size={13} />
            {session.conditions.track_temp_c.toFixed(1)}°C
          </span>
          {session.conditions.track_wetness >= 4 && (
            <span style={{ color: '#a3bcd4', display: 'inline-flex', alignItems: 'center', gap: 3 }}>
              <CloudRain size={13} />
              MOJADO
            </span>
          )}
        </div>
      </div>

      <div className="overlay-no-drag" style={{ padding: '8px 12px', borderBottom: '1px solid #262b33', background: '#13161b' }}>
        <div style={{ fontSize: '0.66rem', color: '#9ba1ad', fontWeight: 700, letterSpacing: '0.05em', marginBottom: 5 }}>TIPO DE SETUP</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 0.7fr 1fr', gap: 6 }}>
          <button
            className={`choice-btn ${comfort.balance_style === 'safe' ? 'selected' : ''}`}
            style={{
              padding: '7px 6px',
              fontSize: '0.74rem',
              fontWeight: 700,
              background: comfort.balance_style === 'safe' ? '#17231c' : undefined,
              borderColor: comfort.balance_style === 'safe' ? '#4e8a64' : undefined,
              color: comfort.balance_style === 'safe' ? '#9ec4ac' : undefined,
            }}
            onClick={() => onQuickBalance('safe')}
          >
            SAFE (SEGURO)
          </button>
          <button
            className={`choice-btn ${comfort.balance_style === 'balanced' ? 'selected' : ''}`}
            style={{ padding: '7px 4px', fontSize: '0.71rem', fontWeight: 600 }}
            onClick={() => onQuickBalance('balanced')}
          >
            NEUTRO
          </button>
          <button
            className={`choice-btn ${comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? 'selected' : ''}`}
            style={{
              padding: '7px 6px',
              fontSize: '0.74rem',
              fontWeight: 700,
              background: comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? '#251717' : undefined,
              borderColor: comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? '#b0463f' : undefined,
              color: comfort.balance_style === 'esports' || comfort.balance_style === 'agile' ? '#d99c98' : undefined,
            }}
            onClick={() => onQuickBalance('esports')}
          >
            ESPORTS
          </button>
        </div>
      </div>

      <div
        className="overlay-no-drag"
        style={{
          padding: '6px 12px',
          borderBottom: '1px solid #262b33',
          display: 'flex',
          flexDirection: 'column',
          gap: 5,
          fontSize: '0.71rem',
          background: '#14171c',
          color: '#9ba1ad',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
          <div style={{ display: 'flex', gap: 5, alignItems: 'center' }}>
            <button
              className="btn btn-sm btn-emerald"
              style={{ padding: '2px 7px', fontSize: '0.68rem' }}
              title="Subir archivo .sto directo a Mis reglajes > !_Setuponks"
              onClick={() => overlayStoRef.current?.click()}
            >
              <Upload size={11} />
              Subir .sto
            </button>
            <input
              ref={overlayStoRef}
              type="file"
              accept=".sto"
              style={{ display: 'none' }}
              onChange={handleOverlayStoUpload}
            />
            <button
              className="btn btn-sm"
              style={{ padding: '2px 7px', fontSize: '0.68rem' }}
              title="Guardar setup actual de iRacing como archivo .sto listo"
              onClick={handleOverlaySaveSto}
            >
              <Save size={11} />
              Guardar .sto
            </button>
          </div>
          <div style={{ display: 'flex', gap: 5, flexShrink: 0 }}>
            <button
              className="btn btn-sm"
              style={{ padding: '2px 7px', fontSize: '0.68rem' }}
              onClick={() => setShowCompleted(!showCompleted)}
            >
              {showCompleted ? 'Ocultar' : `Listos (${completedItems.length})`}
            </button>
            {isSimulator && pendingItems.length > 0 && (
              <button
                className="btn btn-sm btn-emerald"
                style={{ padding: '2px 7px', fontSize: '0.68rem' }}
                onClick={() => onMockApply('all')}
              >
                Apply
              </button>
            )}
          </div>
        </div>
        {(quickStoMsg || sto_status.last_inject?.ok) && (
          <div
            className="mono"
            style={{
              fontSize: '0.67rem',
              color: quickStoMsg ? '#9ec4ac' : '#9ba1ad',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
          >
            {quickStoMsg || `My Setups: ${sto_status.last_inject?.game_relative_path}`}
          </div>
        )}
      </div>

      <div className="overlay-list overlay-no-drag">
        {pendingItems.length === 0 && plan.tech_inspection_passed !== false ? (
          <div
            style={{
              textAlign: 'center',
              padding: '22px 14px',
              background: '#17231c',
              border: '1px solid #2c4a37',
              borderRadius: 6,
            }}
          >
            <Check size={26} color="#76ad8b" style={{ marginBottom: 6 }} />
            <div style={{ fontWeight: 700, fontSize: '0.9rem', color: '#9ec4ac', marginBottom: 4 }}>
              Garaje 100% configurado
            </div>
            <div style={{ fontSize: '0.74rem', color: '#9ba1ad' }}>
              Combustible: <strong className="mono">{plan.fuel_plan.recommended_start_liters} L</strong> ({plan.fuel_plan.estimated_laps} vtas)
              <br />
              Presión caliente: <strong className="mono">{plan.tire_targets.target_hot_min_kpa}-{plan.tire_targets.target_hot_max_kpa} kPa</strong>
            </div>
          </div>
        ) : pendingItems.length === 0 && plan.tech_inspection_passed === false ? (
          <div
            style={{
              textAlign: 'center',
              padding: '18px 12px',
              background: '#281616',
              border: '1px solid #8c3732',
              borderRadius: 6,
              color: '#f2dad8',
            }}
          >
            <div style={{ fontWeight: 700, fontSize: '0.86rem', marginBottom: 4 }}>
              Inspeccion tecnica fallida
            </div>
            <div style={{ fontSize: '0.73rem', color: '#e8c5c2' }}>
              {(plan.tech_failures_es || []).join(' ') || 'Sube la altura de marcha en iRacing.'}
            </div>
          </div>
        ) : (
          pendingItems.map((item) => (
            <div className="overlay-item" key={item.id}>
              <div style={{ minWidth: 0 }}>
                <div
                  className="mono"
                  style={{
                    fontSize: '0.64rem',
                    fontWeight: 700,
                    color: item.priority === 'critical' ? '#d99c98' : '#8e96a4',
                    marginBottom: 2,
                  }}
                >
                  {item.garage_location_es}
                </div>
                <div style={{ fontSize: '0.77rem', fontWeight: 600, color: '#e6e8ec' }}>
                  {item.parameter_es}
                </div>
                <div className="mono" style={{ fontSize: '0.7rem', color: '#9ba1ad' }}>
                  {item.current_value} -&gt; <strong style={{ color: '#e6e8ec' }}>{item.recommended_value}</strong>
                </div>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexShrink: 0 }}>
                <span
                  className="mono"
                  style={{
                    fontSize: '0.73rem',
                    fontWeight: 700,
                    color: item.priority === 'critical' ? '#f2dad8' : '#111315',
                    background: item.priority === 'critical' ? '#8c3732' : '#c29648',
                    padding: '3px 7px',
                    borderRadius: 4,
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
              <span style={{ fontSize: '0.74rem', color: '#9ba1ad', textDecoration: 'line-through' }}>
                {item.parameter_es}
              </span>
              <span className="mono" style={{ fontSize: '0.73rem', color: '#9ec4ac', fontWeight: 600 }}>
                {item.current_value}
              </span>
            </div>
          ))}
      </div>

      <div className="overlay-footer overlay-no-drag">
        <div style={{ fontSize: '0.68rem', color: '#9ba1ad', textAlign: 'center' }}>
          F8 o Alt+Tab -&gt; Ventana Completa
        </div>
      </div>
    </div>
  );
};

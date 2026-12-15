import React from 'react';
import { AppState } from '../types';

interface Props {
  comfort: AppState['comfort'];
  onUpdateComfort: (patch: Record<string, unknown>) => void;
}

const MODES = [
  {
    id: 'safe',
    title: 'SETUP SEGURO',
    desc: 'Eje trasero plantado, frenada estable sin bloqueos y margen extra de combustible.',
    patch: { balance_style: 'safe', brake_stability: 'high_stability', kerb_absorption: 'normal' },
    activeBg: '#17231c',
    activeBorder: '#4e8a64',
    activeText: '#9ec4ac',
  },
  {
    id: 'balanced',
    title: 'BALANCEADO',
    desc: 'Punto intermedio neutro entre estabilidad y rotación.',
    patch: { balance_style: 'balanced', brake_stability: 'normal', kerb_absorption: 'normal' },
    activeBg: '#20242b',
    activeBorder: '#6b7280',
    activeText: '#e6e8ec',
  },
  {
    id: 'esports',
    title: 'SETUP ESPORTS',
    desc: 'Agresivo: rotación rápida, rake alto, menos alerón y TC, diferencial libre y mínimo peso.',
    patch: { balance_style: 'esports', brake_stability: 'trail_rotation', kerb_absorption: 'stiff' },
    activeBg: '#251717',
    activeBorder: '#b0463f',
    activeText: '#d99c98',
  },
] as const;

export const ModeSelectorBar: React.FC<Props> = ({ comfort, onUpdateComfort }) => {
  const current = comfort.balance_style === 'agile' ? 'esports' : comfort.balance_style;

  return (
    <section className="card" style={{ padding: '12px 14px' }}>
      <div className="card-title" style={{ marginBottom: 10 }}>
        Tipo de Setup
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 0.75fr 1fr', gap: 10 }}>
        {MODES.map((m) => {
          const active = current === m.id;
          return (
            <button
              key={m.id}
              onClick={() => onUpdateComfort({ ...m.patch })}
              style={{
                background: active ? m.activeBg : '#101215',
                border: active ? `2px solid ${m.activeBorder}` : '1px solid #262b33',
                borderRadius: 6,
                padding: active ? '11px 13px' : '12px 14px',
                textAlign: 'left',
                cursor: 'pointer',
                color: '#e6e8ec',
              }}
            >
              <div
                style={{
                  fontWeight: 700,
                  fontSize: '0.92rem',
                  letterSpacing: '0.03em',
                  color: active ? m.activeText : '#e6e8ec',
                  marginBottom: 4,
                  display: 'flex',
                  justifyContent: 'space-between',
                }}
              >
                <span>{m.title}</span>
                {active && <span style={{ fontSize: '0.68rem', fontWeight: 600 }}>ACTIVO</span>}
              </div>
              <div style={{ fontSize: '0.74rem', color: '#9ba1ad', lineHeight: 1.35 }}>{m.desc}</div>
            </button>
          );
        })}
      </div>
    </section>
  );
};

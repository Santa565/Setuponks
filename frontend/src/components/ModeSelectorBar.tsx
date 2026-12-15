import React from 'react';
import { AppState } from '../types';

interface Props {
  comfort: AppState['comfort'];
  onUpdateComfort: (patch: Record<string, unknown>) => void;
}

export const ModeSelectorBar: React.FC<Props> = ({ comfort, onUpdateComfort }) => {
  const current = comfort.balance_style === 'agile' ? 'esports' : comfort.balance_style;
  const isSafe = current === 'safe';
  const isEsports = current === 'esports';
  const isBalanced = current === 'balanced';

  return (
    <section className="card" style={{ padding: '12px 14px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
        <div className="card-title">Tipo de Setup</div>
        <button
          onClick={() =>
            onUpdateComfort({
              balance_style: 'balanced',
              brake_stability: 'normal',
              kerb_absorption: 'normal',
            })
          }
          style={{
            background: isBalanced ? '#272d37' : 'transparent',
            border: isBalanced ? '1px solid #6b7280' : '1px solid #262b33',
            color: isBalanced ? '#e6e8ec' : '#9ba1ad',
            borderRadius: 4,
            padding: '3px 10px',
            fontSize: '0.72rem',
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          {isBalanced ? 'Punto medio: Balanceado (Activo)' : 'Usar punto medio (Balanceado)'}
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
        <button
          onClick={() =>
            onUpdateComfort({
              balance_style: 'safe',
              brake_stability: 'high_stability',
              kerb_absorption: 'normal',
            })
          }
          style={{
            background: isSafe ? '#17231c' : '#101215',
            border: isSafe ? '2px solid #4e8a64' : '1px solid #262b33',
            borderRadius: 6,
            padding: isSafe ? '12px 14px' : '13px 15px',
            textAlign: 'left',
            cursor: 'pointer',
            color: '#e6e8ec',
          }}
        >
          <div
            style={{
              fontWeight: 700,
              fontSize: '0.95rem',
              letterSpacing: '0.03em',
              color: isSafe ? '#9ec4ac' : '#e6e8ec',
              marginBottom: 4,
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>SETUP SAFE (SEGURO)</span>
            {isSafe && <span style={{ fontSize: '0.7rem', fontWeight: 700 }}>ACTIVO</span>}
          </div>
          <div style={{ fontSize: '0.75rem', color: '#9ba1ad', lineHeight: 1.38 }}>
            Eje trasero plantado, frenada estable sin bloqueos y margen extra de combustible para carrera.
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
            background: isEsports ? '#251717' : '#101215',
            border: isEsports ? '2px solid #b0463f' : '1px solid #262b33',
            borderRadius: 6,
            padding: isEsports ? '12px 14px' : '13px 15px',
            textAlign: 'left',
            cursor: 'pointer',
            color: '#e6e8ec',
          }}
        >
          <div
            style={{
              fontWeight: 700,
              fontSize: '0.95rem',
              letterSpacing: '0.03em',
              color: isEsports ? '#d99c98' : '#e6e8ec',
              marginBottom: 4,
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>SETUP ESPORTS</span>
            {isEsports && <span style={{ fontSize: '0.7rem', fontWeight: 700 }}>ACTIVO</span>}
          </div>
          <div style={{ fontSize: '0.75rem', color: '#9ba1ad', lineHeight: 1.38 }}>
            Agresivo: rotación rápida, rake alto, menos alerón y TC, diferencial libre y mínimo peso.
          </div>
        </button>
      </div>
    </section>
  );
};

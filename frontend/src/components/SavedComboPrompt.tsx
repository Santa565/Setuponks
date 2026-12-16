import React, { useState } from 'react';
import { FolderCheck, RefreshCw } from 'lucide-react';
import { AppState } from '../types';
import { adaptNewComboSetup, applySavedComboSetup } from '../api';

interface Props {
  savedCombo: AppState['saved_combo'];
  carName: string;
  trackName: string;
  onStateChange: (next: AppState, toast?: string) => void;
}

export const SavedComboPrompt: React.FC<Props> = ({
  savedCombo,
  carName,
  trackName,
  onStateChange,
}) => {
  const [busy, setBusy] = useState(false);

  if (!savedCombo?.exists || !savedCombo.profile) {
    return null;
  }

  const prof = savedCombo.profile;
  const modeText =
    prof.balance_style === 'esports' || prof.balance_style === 'agile'
      ? 'Modo Esports'
      : prof.balance_style === 'safe'
      ? 'Modo Safe'
      : 'Balanceado';

  const handleUseSaved = async () => {
    setBusy(true);
    try {
      const res = await applySavedComboSetup();
      onStateChange(res.state, res.result.message);
    } finally {
      setBusy(false);
    }
  };

  const handleAdaptNew = async () => {
    setBusy(true);
    try {
      const res = await adaptNewComboSetup();
      onStateChange(res.state, res.result.message);
    } finally {
      setBusy(false);
    }
  };

  if (savedCombo.decision === 'loaded_saved') {
    return (
      <div
        style={{
          background: '#17231c',
          border: '1px solid #2c4a37',
          borderRadius: 6,
          padding: '8px 14px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          flexWrap: 'wrap',
          fontSize: '0.78rem',
        }}
      >
        <div style={{ color: '#9ec4ac', display: 'flex', alignItems: 'center', gap: 8 }}>
          <FolderCheck size={15} />
          <span>
            Usando tu configuración guardada para <strong>{carName}</strong> en <strong>{trackName}</strong> ({modeText}).
          </span>
        </div>
        <button className="btn btn-sm" disabled={busy} onClick={handleAdaptNew}>
          <RefreshCw size={12} />
          Empezar uno nuevo desde cero
        </button>
      </div>
    );
  }

  if (savedCombo.decision !== 'pending_choice') {
    return null;
  }

  const extras: string[] = [modeText, `guardado a ${prof.saved_track_temp_c} °C`];
  if (prof.active_symptoms?.length) {
    extras.push(`${prof.active_symptoms.length} ajustes personales`);
  }
  if (prof.sto_filename) {
    extras.push(`archivo .sto disponible`);
  }

  return (
    <div
      style={{
        background: '#1c2129',
        border: '1px solid #4b5565',
        borderRadius: 7,
        padding: '12px 16px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 14,
        flexWrap: 'wrap',
      }}
    >
      <div>
        <div style={{ fontSize: '0.9rem', fontWeight: 700, color: '#e6e8ec' }}>
          Ya tienes un setup guardado para {carName} en {trackName}
        </div>
        <div style={{ fontSize: '0.77rem', color: '#9ba1ad', marginTop: 2 }}>
          {extras.join(' · ')}. ¿Deseas instalar el que ya tenías o adaptar uno nuevo para hoy?
        </div>
      </div>

      <div style={{ display: 'flex', gap: 8, flexShrink: 0 }}>
        <button className="btn btn-emerald" disabled={busy} onClick={handleUseSaved}>
          <FolderCheck size={14} />
          Instalar el que ya tenía
        </button>
        <button className="btn" disabled={busy} onClick={handleAdaptNew}>
          Adaptar uno nuevo
        </button>
      </div>
    </div>
  );
};

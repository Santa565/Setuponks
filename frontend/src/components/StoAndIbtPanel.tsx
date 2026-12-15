import React, { useRef, useState } from 'react';
import { FolderSync, Upload, Save, FileChartColumn, Check } from 'lucide-react';
import { AppState } from '../types';
import {
  analyzeLocalIbt,
  saveCurrentIracingSto,
  toggleStoAutoInject,
  uploadAndAnalyzeIbtFile,
  uploadExternalStoFile,
} from '../api';

interface Props {
  state: AppState;
  onStateChange: (next: AppState) => void;
}

export const StoAndIbtPanel: React.FC<Props> = ({ state, onStateChange }) => {
  const { sto_status, telemetry_ibt } = state;
  const stoInputRef = useRef<HTMLInputElement>(null);
  const ibtInputRef = useRef<HTMLInputElement>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<string>('');
  const [loadingIbt, setLoadingIbt] = useState<boolean>(false);

  const handleSaveCurrentSto = async () => {
    const res = await saveCurrentIracingSto();
    setFeedbackMsg(res.result.message);
    onStateChange(res.state);
  };

  const handleStoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const res = await uploadExternalStoFile(file);
    setFeedbackMsg(res.result.message);
    onStateChange(res.state);
    e.target.value = '';
  };

  const handleIbtUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoadingIbt(true);
    try {
      const res = await uploadAndAnalyzeIbtFile(file);
      onStateChange(res.state);
      if (res.report.ok) {
        setFeedbackMsg(`Telemetría ${file.name} cargada y aplicada.`);
      } else {
        setFeedbackMsg(res.report.message || 'No se pudo leer el archivo .ibt');
      }
    } finally {
      setLoadingIbt(false);
      e.target.value = '';
    }
  };

  const handleLocalIbtClick = async (fullPath: string) => {
    setLoadingIbt(true);
    try {
      const res = await analyzeLocalIbt(fullPath);
      onStateChange(res.state);
    } finally {
      setLoadingIbt(false);
    }
  };

  const rep = telemetry_ibt.last_report;

  return (
    <div className="card">
      <div className="card-header">
        <div className="card-title">
          <FolderSync size={14} color="#9ba1ad" />
          Carpeta de Setups de iRacing (My Setups)
        </div>
        <label style={{ fontSize: '0.74rem', color: '#9ba1ad', display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={sto_status.auto_inject_enabled}
            onChange={async (e) => onStateChange(await toggleStoAutoInject(e.target.checked))}
          />
          Auto-copiar al entrar
        </label>
      </div>

      <p style={{ fontSize: '0.76rem', color: '#9ba1ad', lineHeight: 1.4, marginBottom: 10 }}>
        Copia automáticamente el mejor <code>.sto</code> guardado en{' '}
        <strong className="mono" style={{ color: '#e6e8ec' }}>My Setups &gt; !_Setuponks</strong>.
        Puedes guardar el setup actual del juego o importar un archivo <code>.sto</code> externo:
      </p>

      {sto_status.last_inject && sto_status.last_inject.ok && (
        <div
          style={{
            background: '#17231c',
            border: '1px solid #2c4a37',
            borderRadius: 6,
            padding: '8px 11px',
            fontSize: '0.76rem',
            color: '#9ec4ac',
            marginBottom: 10,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          <Check size={15} style={{ flexShrink: 0 }} />
          <div>
            <strong>Archivo en carpeta del juego:</strong>{' '}
            <span className="mono">{sto_status.last_inject.game_relative_path}</span>
            <div style={{ fontSize: '0.71rem', color: '#9ba1ad' }}>{sto_status.last_inject.reason}</div>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: feedbackMsg ? 8 : 14 }}>
        <button
          className="btn btn-emerald btn-sm"
          onClick={handleSaveCurrentSto}
          title="Guarda el setup activo de iRacing (-Current-) en My Setups y en la Bóveda"
        >
          <Save size={13} />
          Guardar Setup Actual de iRacing (.sto)
        </button>

        <button
          className="btn btn-sm"
          onClick={() => stoInputRef.current?.click()}
        >
          <Upload size={13} />
          Importar archivo .sto
        </button>
        <input
          ref={stoInputRef}
          type="file"
          accept=".sto"
          style={{ display: 'none' }}
          onChange={handleStoUpload}
        />
      </div>

      {feedbackMsg && (
        <div style={{ fontSize: '0.74rem', color: '#d1d5db', marginBottom: 12 }}>
          {feedbackMsg}
        </div>
      )}

      <div style={{ borderTop: '1px solid #262b33', paddingTop: 12 }}>
        <div className="card-header" style={{ marginBottom: 6 }}>
          <div className="card-title">
            <FileChartColumn size={14} color="#9ba1ad" />
            Lectura de Telemetría (.ibt — Alt+L en pista)
          </div>
          <button
            className="btn btn-primary btn-sm"
            disabled={loadingIbt}
            onClick={() => ibtInputRef.current?.click()}
          >
            <Upload size={12} />
            {loadingIbt ? 'Analizando...' : 'Cargar .ibt'}
          </button>
          <input
            ref={ibtInputRef}
            type="file"
            accept=".ibt"
            style={{ display: 'none' }}
            onChange={handleIbtUpload}
          />
        </div>

        <p style={{ fontSize: '0.74rem', color: '#9ba1ad', marginBottom: 8 }}>
          Carga un archivo <code>.ibt</code> para diagnosticar bloqueos de freno, temperatura real de carcasa, balance en curva y consumo por vuelta:
        </p>

        {telemetry_ibt.local_files.length > 0 && (
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
            {telemetry_ibt.local_files.slice(0, 3).map((f) => (
              <button
                key={f.full_path}
                className="btn btn-sm"
                onClick={() => handleLocalIbtClick(f.full_path)}
              >
                {f.filename} ({f.size_mb} MB)
              </button>
            ))}
          </div>
        )}

        {rep && rep.ok && (
          <div
            style={{
              background: '#101215',
              border: '1px solid #383e4a',
              borderRadius: 6,
              padding: '10px 12px',
              fontSize: '0.75rem',
            }}
          >
            <div style={{ fontWeight: 700, color: '#e6e8ec', marginBottom: 4 }}>
              Telemetría: {rep.car_name} — {rep.track_display} ({rep.laps_recorded} vtas · {rep.track_temp_c}°C)
            </div>
            {rep.measured_fuel_per_lap_liters ? (
              <div className="mono" style={{ color: '#9ba1ad', marginBottom: 4 }}>
                Consumo medido: {rep.measured_fuel_per_lap_liters} L / vuelta
              </div>
            ) : null}
            <ul style={{ paddingLeft: 16, color: '#cbd5e1', display: 'flex', flexDirection: 'column', gap: 3 }}>
              {(rep.findings_es || []).map((f, idx) => (
                <li key={idx}>{f}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
};

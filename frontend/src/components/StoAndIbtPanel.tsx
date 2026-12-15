import React, { useRef, useState } from 'react';
import { FolderSync, Upload, Save, FileChartColumn, CheckCircle2 } from 'lucide-react';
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
        setFeedbackMsg(`Telemetría ${file.name} analizada y aplicada a la receta.`);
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
      {/* 1. Carpeta Automática de Setups (.sto) en iRacing */}
      <div className="card-header">
        <div className="card-title">
          <FolderSync size={15} color="#38bdf8" />
          Subida Automática a Carpeta de iRacing (My Setups)
        </div>
        <label style={{ fontSize: '0.75rem', color: '#94a3b8', display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={sto_status.auto_inject_enabled}
            onChange={async (e) => onStateChange(await toggleStoAutoInject(e.target.checked))}
          />
          Auto-inyectar al entrar
        </label>
      </div>

      <p style={{ fontSize: '0.77rem', color: '#94a3b8', lineHeight: 1.4, marginBottom: 10 }}>
        Setuponks copia automáticamente el mejor <code>.sto</code> disponible en{' '}
        <strong className="mono" style={{ color: '#7dd3fc' }}>My Setups &gt; !_Setuponks</strong> para esta carrera.
        Cuando dejes un setup a tu gusto en iRacing, guárdalo aquí con 1 clic para que se cargue solo en tus próximas carreras:
      </p>

      {sto_status.last_inject && sto_status.last_inject.ok && (
        <div
          style={{
            background: 'rgba(16, 185, 129, 0.1)',
            border: '1px solid rgba(16, 185, 129, 0.35)',
            borderRadius: 8,
            padding: '8px 11px',
            fontSize: '0.77rem',
            color: '#6ee7b7',
            marginBottom: 10,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          <CheckCircle2 size={16} style={{ flexShrink: 0 }} />
          <div>
            <strong>Disponible en tu garaje de iRacing:</strong>{' '}
            <span className="mono">{sto_status.last_inject.game_relative_path}</span>
            <div style={{ fontSize: '0.71rem', color: '#94a3b8' }}>{sto_status.last_inject.reason}</div>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: feedbackMsg ? 8 : 14 }}>
        <button
          className="btn btn-emerald btn-sm"
          onClick={handleSaveCurrentSto}
          title="Toma el setup actual de iRacing (-Current-) y lo guarda como archivo .sto para esta pista y temperatura"
        >
          <Save size={13} />
          Guardar Setup Actual de iRacing en Bóveda (.sto)
        </button>

        <button
          className="btn btn-sm"
          onClick={() => stoInputRef.current?.click()}
          title="Importa un archivo .sto que te haya pasado un amigo y súbelo directo a la carpeta del carro en iRacing"
        >
          <Upload size={13} />
          Importar .sto a iRacing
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
        <div style={{ fontSize: '0.75rem', color: '#38bdf8', marginBottom: 12 }}>
          {feedbackMsg}
        </div>
      )}

      {/* 2. Analizador de Telemetría .ibt (Alt + L en iRacing) */}
      <div style={{ borderTop: '1px solid rgba(148,163,184,0.14)', paddingTop: 12 }}>
        <div className="card-header" style={{ marginBottom: 6 }}>
          <div className="card-title">
            <FileChartColumn size={15} color="#f59e0b" />
            Analizador de Telemetría (.ibt — Tecla Alt+L en pista)
          </div>
          <button
            className="btn btn-primary btn-sm"
            disabled={loadingIbt}
            onClick={() => ibtInputRef.current?.click()}
          >
            <Upload size={12} />
            {loadingIbt ? 'Analizando...' : 'Cargar Archivo .ibt'}
          </button>
          <input
            ref={ibtInputRef}
            type="file"
            accept=".ibt"
            style={{ display: 'none' }}
            onChange={handleIbtUpload}
          />
        </div>

        <p style={{ fontSize: '0.75rem', color: '#94a3b8', marginBottom: 8 }}>
          Si das 2-3 vueltas con telemetría activada (<code>Alt + L</code> en iRacing) o cargas el <code>.ibt</code> de un amigo,
          Setuponks mide subviraje, sobreviraje, exceso de ABS, roce con el suelo y consumo real por vuelta:
        </p>

        {telemetry_ibt.local_files.length > 0 && (
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
            {telemetry_ibt.local_files.slice(0, 3).map((f) => (
              <button
                key={f.full_path}
                className="btn btn-sm"
                onClick={() => handleLocalIbtClick(f.full_path)}
              >
                Analizar: {f.filename} ({f.size_mb} MB)
              </button>
            ))}
          </div>
        )}

        {rep && rep.ok && (
          <div
            style={{
              background: '#090c10',
              border: '1px solid rgba(245, 158, 11, 0.35)',
              borderRadius: 8,
              padding: '10px 12px',
              fontSize: '0.76rem',
            }}
          >
            <div style={{ fontWeight: 700, color: '#fde68a', marginBottom: 4 }}>
              Diagnóstico IBT: {rep.car_name} en {rep.track_display} ({rep.laps_recorded} vtas · {rep.track_temp_c}°C)
            </div>
            {rep.measured_fuel_per_lap_liters ? (
              <div className="mono" style={{ color: '#38bdf8', marginBottom: 4 }}>
                Consumo real medido: {rep.measured_fuel_per_lap_liters} L / vuelta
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

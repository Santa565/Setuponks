import React, { useState } from 'react';
import { Download, ExternalLink } from 'lucide-react';
import { UpdateInfo } from '../types';
import { downloadAndLaunchUpdate } from '../api';

interface Props {
  updateInfo: UpdateInfo;
}

export const UpdateBanner: React.FC<Props> = ({ updateInfo }) => {
  const [downloading, setDownloading] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  if (!updateInfo?.update_available) {
    return null;
  }

  const handleOneClickUpdate = async () => {
    setDownloading(true);
    setStatusMsg('Descargando instalador desde GitHub...');
    try {
      const res = await downloadAndLaunchUpdate();
      setStatusMsg(res.message);
      if (!res.ok && res.release_url) {
        window.open(res.release_url, '_blank');
      }
    } catch {
      setStatusMsg('Error descargando. Usa el botón Ver en GitHub.');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div
      style={{
        background: '#161f28',
        border: '1px solid #2b3e50',
        borderRadius: 6,
        padding: '10px 14px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 12,
        flexWrap: 'wrap',
      }}
    >
      <div>
        <div style={{ fontSize: '0.84rem', fontWeight: 700, color: '#a3bcd4' }}>
          Nueva actualización disponible: Setuponks v{updateInfo.latest_version} (tienes v{updateInfo.current_version})
        </div>
        <div style={{ fontSize: '0.75rem', color: '#9ba1ad', marginTop: 2 }}>
          {statusMsg || 'Descarga e instala la nueva versión con un clic para tener las últimas mejoras y carros.'}
        </div>
      </div>

      <div style={{ display: 'flex', gap: 8, flexShrink: 0 }}>
        <button
          className="btn btn-primary btn-sm"
          disabled={downloading}
          onClick={handleOneClickUpdate}
        >
          <Download size={13} />
          {downloading ? 'Descargando...' : 'Actualizar en 1 Clic (.exe)'}
        </button>

        <a
          className="btn btn-sm"
          href={updateInfo.release_url}
          target="_blank"
          rel="noreferrer"
          style={{ textDecoration: 'none' }}
        >
          <ExternalLink size={13} />
          Ir a GitHub
        </a>
      </div>
    </div>
  );
};

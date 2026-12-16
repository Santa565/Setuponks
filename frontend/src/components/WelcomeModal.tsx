import React, { useState } from 'react';
import { DriverProfile } from '../types';
import { saveDriverProfile } from '../api';
import { AppState } from '../types';

interface Props {
  profile: DriverProfile;
  isFirstTime: boolean;
  onClose: (updated?: AppState) => void;
}

const TERMS_SUMMARY = `ACUERDO DE LICENCIA, COPYRIGHT Y TRATAMIENTO DE DATOS DE SETUPONKS (v1.0)

1. PROPIEDAD INTELECTUAL Y COPYRIGHT
Setuponks (codigo, motor fisico, interfaz y ejecutables) es propiedad intelectual de Santa565 (Copyright 2026). Se concede licencia personal y gratuita para uso en simulacion; queda prohibida su venta o redistribucion comercial sin permiso. iRacing es marca registrada de iRacing.com Motorsport Simulations, Inc. (sin afiliacion oficial).

2. LECTURAS LOCALES EN TIEMPO REAL
Para funcionar, Setuponks unicamente lee en modo de solo lectura dentro de tu equipo:
- Memoria compartida del iRacing SDK (vehiculo, circuito, clima, telemetria y CarSetup del garaje).
- Nombre del proceso de la ventana en primer plano (iRacingSim64DX11.exe) para alternar entre ventana completa y modo compacto. No registra pulsaciones de teclado ni capturas.
- Carpeta Documentos\\iRacing (setups y telemetria) para leer archivos .sto / .ibt y guardar copias en !_Setuponks cuando lo solicites.

3. TRATAMIENTO DE DATOS (NOMBRE Y CORREO)
Tu nombre/apodo de piloto y correo electronico se solicitan de forma voluntaria para personalizar tu saludo en la aplicacion y facilitar avisos sobre nuevas versiones. Se guardan localmente en tu equipo (%APPDATA%\\Setuponks\\user_data.json) y puedes modificarlos o borrarlos en cualquier momento.

4. VERIFICACION DE ACTUALIZACIONES
Al iniciar, la aplicacion consulta la API publica de GitHub Releases (Santa565/Setuponks) unicamente para verificar si hay una version nueva disponible.`;

export const WelcomeModal: React.FC<Props> = ({ profile, isFirstTime, onClose }) => {
  const [name, setName] = useState(profile.name || '');
  const [email, setEmail] = useState(profile.email || '');
  const [accepted, setAccepted] = useState(profile.accepted_terms || false);
  const [newsletter, setNewsletter] = useState(profile.newsletter_opt_in ?? true);
  const [showFullTerms, setShowFullTerms] = useState(false);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Por favor escribe tu nombre o apodo de piloto.');
      return;
    }
    if (!accepted) {
      setError('Debes aceptar los Términos, Copyright y Tratamiento de Datos para continuar.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const next = await saveDriverProfile({
        name: name.trim(),
        email: email.trim(),
        accepted_terms: true,
        newsletter_opt_in: newsletter,
      });
      onClose(next);
    } catch {
      setError('No se pudo guardar el perfil. Intenta de nuevo.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(8, 10, 13, 0.84)',
        display: 'grid',
        placeItems: 'center',
        zIndex: 9999,
        padding: 16,
      }}
    >
      <form
        onSubmit={handleSubmit}
        style={{
          width: '100%',
          maxWidth: 540,
          background: '#171a1f',
          border: '1px solid #383e4a',
          borderRadius: 8,
          padding: '20px 22px',
          color: '#e6e8ec',
          display: 'flex',
          flexDirection: 'column',
          gap: 13,
          maxHeight: '90vh',
          overflowY: 'auto',
        }}
      >
        <div>
          <div style={{ fontSize: '0.72rem', fontWeight: 700, color: '#9ba1ad', letterSpacing: '0.06em' }}>
            BIENVENIDO A SETUPONKS
          </div>
          <h2 style={{ fontSize: '1.15rem', fontWeight: 700, marginTop: 3 }}>
            {isFirstTime ? 'Configura tu perfil de piloto' : 'Perfil de Piloto y Términos'}
          </h2>
          <p style={{ fontSize: '0.79rem', color: '#9ba1ad', marginTop: 4, lineHeight: 1.4 }}>
            Queremos que te sientas en casa en el box. Cuéntanos cómo quieres que te llamemos y déjanos tu correo si deseas enterarte cuando salgan mejoras nuevas.
          </p>
        </div>

        <div>
          <label className="control-label">Nombre o apodo de piloto *</label>
          <input
            type="text"
            className="input-field"
            placeholder="Ej: Santy, Carlos, ElTigre..."
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoFocus
          />
        </div>

        <div>
          <label className="control-label">
            <span>Correo electrónico (opcional para avisos de actualizaciones)</span>
          </label>
          <input
            type="email"
            className="input-field"
            placeholder="tu.correo@ejemplo.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        <label style={{ fontSize: '0.77rem', color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={newsletter}
            onChange={(e) => setNewsletter(e.target.checked)}
          />
          Quiero recibir avisos cuando haya nuevas versiones y mejoras de Setuponks.
        </label>

        <div
          style={{
            background: '#101215',
            border: '1px solid #262b33',
            borderRadius: 6,
            padding: '10px 12px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: showFullTerms ? 8 : 0 }}>
            <label style={{ fontSize: '0.77rem', color: '#e6e8ec', display: 'flex', alignItems: 'flex-start', gap: 8, cursor: 'pointer', lineHeight: 1.35 }}>
              <input
                type="checkbox"
                checked={accepted}
                onChange={(e) => setAccepted(e.target.checked)}
                style={{ marginTop: 2 }}
              />
              <span>
                Acepto los <strong>Términos y Condiciones, Copyright y Tratamiento de Datos</strong> (lectura local de solo lectura del SDK de iRacing y ventana activa).
              </span>
            </label>
          </div>

          <button
            type="button"
            className="btn btn-sm"
            style={{ marginTop: 8 }}
            onClick={() => setShowFullTerms(!showFullTerms)}
          >
            {showFullTerms ? 'Ocultar texto legal' : 'Leer Términos, Copyright y Privacidad completos'}
          </button>

          {showFullTerms && (
            <pre
              style={{
                marginTop: 8,
                padding: 10,
                background: '#171a1f',
                border: '1px solid #262b33',
                borderRadius: 5,
                fontSize: '0.71rem',
                color: '#9ba1ad',
                whiteSpace: 'pre-wrap',
                fontFamily: 'inherit',
                maxHeight: 190,
                overflowY: 'auto',
                lineHeight: 1.4,
              }}
            >
              {TERMS_SUMMARY}
            </pre>
          )}
        </div>

        {error && (
          <div style={{ fontSize: '0.77rem', color: '#d99c98', background: '#251717', border: '1px solid #4f2826', padding: '7px 10px', borderRadius: 5 }}>
            {error}
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 2 }}>
          {!isFirstTime && (
            <button type="button" className="btn" onClick={() => onClose()}>
              Cancelar
            </button>
          )}
          <button type="submit" className="btn btn-emerald" disabled={saving}>
            {saving ? 'Guardando...' : isFirstTime ? 'Entrar a Setuponks' : 'Guardar Cambios'}
          </button>
        </div>
      </form>
    </div>
  );
};

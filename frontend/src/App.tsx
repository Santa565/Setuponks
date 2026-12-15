import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CloudRain,
  Compass,
  FlaskConical,
  Layers,
  Monitor,
  Thermometer,
  Wind,
} from 'lucide-react';
import {
  WS_URL,
  applyInMockGarage,
  fetchCatalog,
  fetchInitialState,
  saveCarTrackNote,
  updateComfort,
  updateMockScenario,
  updateWindowMode,
} from './api';
import { ComfortAndFeedback } from './components/ComfortAndFeedback';
import { GarageChecklist } from './components/GarageChecklist';
import { OverlayView } from './components/OverlayView';
import { SimulatorDrawer } from './components/SimulatorDrawer';
import { TelemetryAndNotes } from './components/TelemetryAndNotes';
import { AppState, CatalogData } from './types';

export const App: React.FC = () => {
  const [state, setState] = useState<AppState | null>(null);
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [showSimLab, setShowSimLab] = useState<boolean>(true);
  const [wsConnected, setWsConnected] = useState<boolean>(false);

  useEffect(() => {
    fetchCatalog().then(setCatalog).catch(console.error);
    fetchInitialState().then(setState).catch(console.error);

    let ws: WebSocket | null = null;
    let retryTimer: number | undefined;

    const connectWs = () => {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => setWsConnected(true);
      ws.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data) as AppState;
          setState(parsed);
        } catch {
          // ignore malformed frame
        }
      };
      ws.onclose = () => {
        setWsConnected(false);
        retryTimer = window.setTimeout(connectWs, 1200);
      };
    };

    connectWs();
    return () => {
      if (retryTimer) window.clearTimeout(retryTimer);
      if (ws) ws.close();
    };
  }, []);

  // Sincronizar modo Overlay vs Dashboard con Electron (ventana nativa Always-on-Top) y estilos body
  const isOverlayView = state?.window.target_view === 'overlay';

  useEffect(() => {
    if (isOverlayView) {
      document.body.classList.add('overlay-body');
    } else {
      document.body.classList.remove('overlay-body');
    }
    if (window.setuponksDesktop?.isElectron && state) {
      window.setuponksDesktop.setOverlayMode(isOverlayView);
    }
  }, [isOverlayView, state]);

  if (!state || !catalog) {
    return (
      <div style={{ display: 'grid', placeItems: 'center', height: '100vh', color: '#94a3b8' }}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '1.2rem', fontWeight: 700, color: '#fff', marginBottom: 6 }}>
            Iniciando Ingeniero de Pista Setuponks...
          </div>
          <div style={{ fontSize: '0.85rem' }}>Conectando con telemetría y motor físico local (puerto 8765)</div>
        </div>
      </div>
    );
  }

  const handleUpdateComfort = async (patch: Record<string, unknown>) => {
    const next = await updateComfort(patch);
    setState(next);
  };

  const handleUpdateMock = async (patch: Record<string, unknown>) => {
    const next = await updateMockScenario(patch);
    setState(next);
  };

  const handleMockApply = async (itemId: string) => {
    const next = await applyInMockGarage(itemId);
    setState(next);
  };

  const handleWindowPreference = async (pref: 'auto' | 'dashboard' | 'overlay') => {
    const patch: { preference: 'auto' | 'dashboard' | 'overlay'; simulated_iracing_focus?: boolean } = {
      preference: pref,
    };
    if (pref === 'dashboard') {
      patch.simulated_iracing_focus = false;
    }
    const next = await updateWindowMode(patch);
    setState(next);
  };

  const handleToggleSimulatedGameFocus = async (focused: boolean) => {
    const next = await updateWindowMode({
      preference: 'auto',
      simulated_iracing_focus: focused,
    });
    setState(next);
  };

  const handleSaveNote = async (note: string) => {
    await saveCarTrackNote(state.session.car.car_id, state.session.track.track_id, note);
  };

  // Si estamos dentro de iRacing (o probando el modo Overlay), renderizar el HUD compacto Always-on-Top
  if (isOverlayView) {
    return (
      <OverlayView
        state={state}
        onExpandDashboard={() => {
          if (state.window.simulated_iracing_focus) {
            handleToggleSimulatedGameFocus(false);
          } else {
            handleWindowPreference('dashboard');
          }
        }}
        onMockApply={handleMockApply}
        onQuickBalance={(style) => handleUpdateComfort({ balance_style: style })}
      />
    );
  }

  const { session, plan } = state;
  const isLive = session.source === 'iracing_live';
  const tempClass =
    session.conditions.track_temp_c >= 38
      ? 'temp-hot'
      : session.conditions.track_temp_c <= 19
      ? 'temp-cold'
      : 'temp-ok';
  const scoreClass =
    plan.comfort_score >= 88
      ? 'score-high'
      : plan.comfort_score >= 65
      ? 'score-mid'
      : 'score-low';

  return (
    <div className="dashboard-shell">
      {/* Cabecera Superior */}
      <header className="topbar">
        <div className="brand-group">
          <div className="brand-logo">
            <Activity size={20} color="#38bdf8" />
            <span>
              SETUP<span className="brand-accent">ONKS</span>
            </span>
          </div>

          <div className={`status-pill ${isLive ? 'live' : 'sim'}`}>
            <span className="pulse-dot" />
            {isLive
              ? 'iRACING SDK EN VIVO'
              : `MODO SIMULADOR${wsConnected ? '' : ' (Reconectando...)'}`}
          </div>
        </div>

        <div className="topbar-controls">
          {!isLive && (
            <button
              className={`btn ${showSimLab ? 'btn-primary' : ''}`}
              onClick={() => setShowSimLab(!showSimLab)}
            >
              <FlaskConical size={14} />
              {showSimLab ? 'Ocultar Escenarios' : 'Simular Pista/Clima'}
            </button>
          )}

          <button
            className="btn"
            title="Prueba cómo la ventana se convierte automáticamente en Always-on-Top al volver a iRacing"
            onClick={() => handleToggleSimulatedGameFocus(true)}
          >
            <Layers size={14} color="#38bdf8" />
            Simular Entrar a iRacing (Overlay)
          </button>

          <div className="segmented" title="Modo de ventana con Alt+Tab">
            <button
              className={state.window.preference === 'auto' ? 'active' : ''}
              onClick={() => handleWindowPreference('auto')}
            >
              <Monitor size={13} />
              Auto (Alt+Tab)
            </button>
            <button
              className={state.window.preference === 'dashboard' ? 'active' : ''}
              onClick={() => handleWindowPreference('dashboard')}
            >
              Dashboard
            </button>
            <button
              className={state.window.preference === 'overlay' ? 'active' : ''}
              onClick={() => handleWindowPreference('overlay')}
            >
              Overlay Fijo
            </button>
          </div>

          {window.setuponksDesktop?.isElectron && (
            <div className="win-controls">
              <button
                className="win-btn"
                title="Minimizar"
                onClick={() => window.setuponksDesktop?.minimize?.()}
              >
                ─
              </button>
              <button
                className="win-btn"
                title="Maximizar / Restaurar"
                onClick={() => window.setuponksDesktop?.toggleMaximize?.()}
              >
                □
              </button>
              <button
                className="win-btn close"
                title="Cerrar Setuponks"
                onClick={() => window.setuponksDesktop?.closeApp?.()}
              >
                ✕
              </button>
            </div>
          )}
        </div>
      </header>

      {/* Laboratorio Interactivo cuando iRacing no está abierto */}
      {!isLive && showSimLab && (
        <SimulatorDrawer
          state={state}
          catalog={catalog}
          onUpdateMock={handleUpdateMock}
        />
      )}

      {/* Resumen de Sesión: Carro + Condiciones de Pista + Puntaje de Comodidad */}
      <section className="hero-grid">
        <div className="card">
          <div className="card-title" style={{ marginBottom: 6 }}>
            <Compass size={14} color="#38bdf8" />
            Vehículo y Pista Detectados
          </div>
          <div className="session-car-name">{session.car.name}</div>
          <div className="session-track-name">{session.track.name}</div>
          <div className="badge-row">
            <span className="tag highlight">{session.car.category}</span>
            <span className="tag">{session.is_fixed_setup ? 'Serie Fixed Setup' : 'Serie Open Setup'}</span>
            <span className="tag mono">{session.track.length_km.toFixed(2)} km</span>
            <span className="tag mono">Alt: {session.track.altitude_m} m</span>
            <span className="tag">Carga: {session.track.downforce_level}</span>
            <span className="tag">Pianos: {session.track.kerb_severity}</span>
          </div>
        </div>

        <div className="card">
          <div className="card-title" style={{ marginBottom: 8 }}>
            <Thermometer size={14} color="#fb923c" />
            Condiciones de Pista en Este Momento
          </div>
          <div className="conditions-metrics">
            <div className="metric-box">
              <div className="metric-label">
                <Thermometer size={12} /> Asfalto
              </div>
              <div className={`metric-value ${tempClass}`}>
                {session.conditions.track_temp_c.toFixed(1)} °C
              </div>
              <div className="metric-sub">Aire {session.conditions.air_temp_c.toFixed(1)} °C</div>
            </div>

            <div className="metric-box">
              <div className="metric-label">
                <CloudRain size={12} /> Superficie
              </div>
              <div className="metric-value" style={{ fontSize: '0.95rem', color: session.conditions.track_wetness >= 3 ? '#38bdf8' : '#f1f5f9' }}>
                {session.conditions.track_wetness >= 3 ? 'Mojado' : 'Seco'}
              </div>
              <div className="metric-sub">{session.conditions.track_wetness_label}</div>
            </div>

            <div className="metric-box">
              <div className="metric-label">
                <Wind size={12} /> Viento
              </div>
              <div className="metric-value">
                {session.conditions.wind_speed_kmh.toFixed(0)} <span style={{ fontSize: '0.75rem' }}>km/h</span>
              </div>
              <div className="metric-sub">Dir {session.conditions.wind_dir_deg}°</div>
            </div>

            <div className="metric-box">
              <div className="metric-label">Humedad</div>
              <div className="metric-value">{session.conditions.humidity_pct}%</div>
              <div className="metric-sub">Update #{session.setup_update_count}</div>
            </div>
          </div>
        </div>

        <div className="card score-card">
          <div>
            <div className="card-title" style={{ marginBottom: 6 }}>
              Comodidad del Garaje Actual
            </div>
            <div style={{ fontSize: '0.81rem', color: '#94a3b8', lineHeight: 1.35 }}>
              {plan.matched_count === plan.total_count
                ? '¡Todo tu garaje está calibrado para esta pista y clima!'
                : `${plan.matched_count} de ${plan.total_count} parámetros coinciden con tu perfil.`}
            </div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className={`score-number ${scoreClass}`}>{plan.comfort_score}%</div>
            <div className="mono" style={{ fontSize: '0.72rem', color: '#64748b', marginTop: 4 }}>
              {plan.matched_count}/{plan.total_count} LISTOS
            </div>
          </div>
        </div>
      </section>

      {/* Alertas Físicas y Climáticas */}
      {plan.alerts.length > 0 && (
        <section className="alerts-stack">
          {plan.alerts.map((al, idx) => (
            <div className={`alert-banner ${al.severity}`} key={idx}>
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
              <div>
                <div style={{ fontWeight: 700, marginBottom: 2 }}>{al.title}</div>
                <div style={{ opacity: 0.92 }}>{al.detail}</div>
              </div>
            </div>
          ))}
        </section>
      )}

      {/* Área de Trabajo Principal: Izquierda Checklist Garaje / Derecha Confort + Sensaciones + Telemetría */}
      <main className="main-workspace">
        <GarageChecklist
          recommendedBaseSto={plan.recommended_base_sto}
          loadedSetupName={session.loaded_setup_name}
          isSimulator={!isLive}
          isFixedSetup={session.is_fixed_setup}
          localStoFiles={session.car.local_sto_files}
          checklist={plan.checklist}
          onMockApply={handleMockApply}
        />

        <div className="right-column">
          <ComfortAndFeedback
            comfort={state.comfort}
            symptomsCatalog={catalog.symptoms}
            onUpdateComfort={handleUpdateComfort}
          />
          <TelemetryAndNotes state={state} onSaveNote={handleSaveNote} />
        </div>
      </main>
    </div>
  );
};

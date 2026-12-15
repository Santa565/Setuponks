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
  reanchorGarageBaseline,
  saveCarTrackNote,
  updateComfort,
  updateMockScenario,
  updateWindowMode,
} from './api';
import { ComfortAndFeedback } from './components/ComfortAndFeedback';
import { GarageChecklist } from './components/GarageChecklist';
import { OverlayView } from './components/OverlayView';
import { SimulatorDrawer } from './components/SimulatorDrawer';
import { StoAndIbtPanel } from './components/StoAndIbtPanel';
import { TelemetryAndNotes } from './components/TelemetryAndNotes';
import { AppState, CatalogData } from './types';

export const App: React.FC = () => {
  const [state, setState] = useState<AppState | null>(null);
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [showSimLab, setShowSimLab] = useState<boolean>(false);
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
            Iniciando Ingeniero de Pista Setuponks v1.1.0...
          </div>
          <div style={{ fontSize: '0.85rem' }}>Conectando con motor físico y lector iRacing SDK</div>
        </div>
      </div>
    );
  }

  const handleUpdateComfort = async (patch: Record<string, unknown>) => {
    setState(await updateComfort(patch));
  };

  const handleUpdateMock = async (patch: Record<string, unknown>) => {
    setState(await updateMockScenario(patch));
  };

  const handleMockApply = async (itemId: string) => {
    setState(await applyInMockGarage(itemId));
  };

  const handleReanchor = async () => {
    setState(await reanchorGarageBaseline());
  };

  const handleWindowPreference = async (pref: 'auto' | 'dashboard' | 'overlay') => {
    const patch: { preference: 'auto' | 'dashboard' | 'overlay'; simulated_iracing_focus?: boolean } = {
      preference: pref,
    };
    if (pref === 'dashboard') {
      patch.simulated_iracing_focus = false;
    }
    setState(await updateWindowMode(patch));
  };

  const handleToggleSimulatedGameFocus = async (focused: boolean) => {
    setState(
      await updateWindowMode({
        preference: 'auto',
        simulated_iracing_focus: focused,
      }),
    );
  };

  const handleSaveNote = async (note: string) => {
    await saveCarTrackNote(state.session.car.car_id, state.session.track.track_id, note);
  };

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
        onQuickBalance={(style) =>
          handleUpdateComfort(
            style === 'esports'
              ? { balance_style: 'esports', brake_stability: 'trail_rotation', kerb_absorption: 'stiff' }
              : style === 'safe'
              ? { balance_style: 'safe', brake_stability: 'high_stability', kerb_absorption: 'normal' }
              : { balance_style: 'balanced', brake_stability: 'normal', kerb_absorption: 'normal' },
          )
        }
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
              : `ESPERANDO PISTA 3D / SIMULADOR${wsConnected ? '' : ' (Reconectando...)'}`}
          </div>
        </div>

        <div className="topbar-controls">
          {!isLive && (
            <button
              className={`btn ${showSimLab ? 'btn-primary' : ''}`}
              onClick={() => setShowSimLab(!showSimLab)}
            >
              <FlaskConical size={14} />
              {showSimLab ? 'Ocultar Simulador' : 'Probar Otro Carro / Clima'}
            </button>
          )}

          <button
            className="btn"
            title="Ver cómo se verá el recuadro compacto encima de iRacing (también puedes pulsar F8)"
            onClick={() => handleToggleSimulatedGameFocus(true)}
          >
            <Layers size={14} color="#38bdf8" />
            Vista Overlay (F8)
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

      {!isLive && showSimLab && (
        <SimulatorDrawer
          state={state}
          catalog={catalog}
          onUpdateMock={handleUpdateMock}
        />
      )}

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
              <div className="metric-value" style={{ fontSize: '0.95rem', color: session.conditions.track_wetness >= 4 ? '#38bdf8' : '#f1f5f9' }}>
                {session.conditions.track_wetness >= 4 ? 'Mojado' : 'Seco'}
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
              <div className="metric-sub">Apply #{session.setup_update_count}</div>
            </div>
          </div>
        </div>

        <div className="card score-card">
          <div>
            <div className="card-title" style={{ marginBottom: 6 }}>
              Estado de tu Garaje
            </div>
            <div style={{ fontSize: '0.81rem', color: '#94a3b8', lineHeight: 1.35 }}>
              {plan.matched_count === plan.total_count
                ? '¡Listo para correr con comodidad!'
                : `Te faltan mover ${plan.total_count - plan.matched_count} pasos y pulsar Apply.`}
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

      <main className="main-workspace">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <StoAndIbtPanel state={state} onStateChange={setState} />

          <GarageChecklist
            recommendedBaseSto={plan.recommended_base_sto}
            loadedSetupName={session.loaded_setup_name}
            isSimulator={!isLive}
            isFixedSetup={session.is_fixed_setup}
            localStoFiles={session.car.local_sto_files}
            checklist={plan.checklist}
            onMockApply={handleMockApply}
            onReanchorBaseline={handleReanchor}
          />
        </div>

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

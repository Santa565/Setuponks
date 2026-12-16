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
  checkUpdates,
  fetchCatalog,
  fetchInitialState,
  reanchorGarageBaseline,
  saveCarTrackNote,
  updateComfort,
  updateMockScenario,
  updateWindowMode,
} from './api';
import { ComfortAndFeedback } from './components/ComfortAndFeedback';
import { ModeSelectorBar } from './components/ModeSelectorBar';
import { GarageChecklist } from './components/GarageChecklist';
import { OverlayView } from './components/OverlayView';
import { SimulatorDrawer } from './components/SimulatorDrawer';
import { StoAndIbtPanel } from './components/StoAndIbtPanel';
import { TelemetryAndNotes } from './components/TelemetryAndNotes';
import { UpdateBanner } from './components/UpdateBanner';
import { WelcomeModal } from './components/WelcomeModal';
import { AppState, CatalogData } from './types';

export const App: React.FC = () => {
  const [state, setState] = useState<AppState | null>(null);
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [showSimLab, setShowSimLab] = useState<boolean>(false);
  const [showProfileModal, setShowProfileModal] = useState<boolean>(false);
  const [wsConnected, setWsConnected] = useState<boolean>(false);

  useEffect(() => {
    fetchCatalog().then(setCatalog).catch(console.error);
    fetchInitialState().then(setState).catch(console.error);
    checkUpdates(false).catch(() => {});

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
          // ignore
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
      <div style={{ display: 'grid', placeItems: 'center', height: '100vh', color: '#9ba1ad' }}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#e6e8ec', marginBottom: 6 }}>
            Iniciando Setuponks...
          </div>
          <div style={{ fontSize: '0.82rem' }}>Conectando con telemetría local</div>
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

  const needsOnboarding = !state.driver_profile?.accepted_terms || !state.driver_profile?.name;

  return (
    <div className="dashboard-shell">
      {(needsOnboarding || showProfileModal) && (
        <WelcomeModal
          profile={state.driver_profile}
          isFirstTime={needsOnboarding}
          onClose={(updated) => {
            if (updated) setState(updated);
            setShowProfileModal(false);
          }}
        />
      )}

      <header className="topbar">
        <div className="brand-group">
          <div className="brand-logo">
            <Activity size={18} color="#9ba1ad" />
            <span>SETUPONKS</span>
            <span className="mono" style={{ fontSize: '0.7rem', color: '#6b7280', fontWeight: 500 }}>v1.3.0</span>
          </div>

          <div className={`status-pill ${isLive ? 'live' : 'sim'}`}>
            <span className="pulse-dot" />
            {isLive
              ? 'CONECTADO A iRACING'
              : `SIN SESION 3D ACTIVA (SIMULADOR)${wsConnected ? '' : ' - RECONECTANDO'}`}
          </div>

          {state.driver_profile?.name && (
            <button
              className="btn btn-sm"
              title="Editar perfil de piloto, correo o leer Términos y Copyright"
              onClick={() => setShowProfileModal(true)}
            >
              Piloto: {state.driver_profile.name}
            </button>
          )}
        </div>

        <div className="topbar-controls">
          {!isLive && (
            <button
              className={`btn ${showSimLab ? 'btn-primary' : ''}`}
              onClick={() => setShowSimLab(!showSimLab)}
            >
              <FlaskConical size={14} />
              {showSimLab ? 'Ocultar Simulador' : 'Simulador de Pista'}
            </button>
          )}

          <button
            className="btn"
            title="Cambiar a vista compacta flotante (atajo F8)"
            onClick={() => handleToggleSimulatedGameFocus(true)}
          >
            <Layers size={14} color="#9ba1ad" />
            Modo Compacto (F8)
          </button>

          <div className="segmented" title="Comportamiento con Alt+Tab">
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
              Ventana Completa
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
                -
              </button>
              <button
                className="win-btn"
                title="Maximizar"
                onClick={() => window.setuponksDesktop?.toggleMaximize?.()}
              >
                []
              </button>
              <button
                className="win-btn close"
                title="Cerrar"
                onClick={() => window.setuponksDesktop?.closeApp?.()}
              >
                X
              </button>
            </div>
          )}
        </div>
      </header>

      <UpdateBanner updateInfo={state.update_info} />

      <ModeSelectorBar comfort={state.comfort} onUpdateComfort={handleUpdateComfort} />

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
            <Compass size={14} color="#9ba1ad" />
            Vehículo y Circuito
          </div>
          <div className="session-car-name">{session.car.name}</div>
          <div className="session-track-name">{session.track.name}</div>
          <div className="badge-row">
            <span className="tag highlight">{session.car.category}</span>
            <span className="tag">{session.is_fixed_setup ? 'Setup Fijo (Fixed)' : 'Setup Abierto (Open)'}</span>
            <span className="tag mono">{session.track.length_km.toFixed(2)} km</span>
            <span className="tag mono">Altitud: {session.track.altitude_m} m</span>
            <span className="tag">Carga: {session.track.downforce_level}</span>
          </div>
        </div>

        <div className="card">
          <div className="card-title" style={{ marginBottom: 8 }}>
            <Thermometer size={14} color="#9ba1ad" />
            Condiciones de Pista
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
              <div className="metric-value" style={{ fontSize: '0.95rem', color: session.conditions.track_wetness >= 4 ? '#a3bcd4' : '#e6e8ec' }}>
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
              <div className="metric-sub">Rev #{session.setup_update_count}</div>
            </div>
          </div>
        </div>

        <div className="card score-card">
          <div>
            <div className="card-title" style={{ marginBottom: 6 }}>
              Estado del Garaje
            </div>
            <div style={{ fontSize: '0.8rem', color: '#9ba1ad', lineHeight: 1.35 }}>
              {plan.matched_count === plan.total_count
                ? 'Garaje completo para estas condiciones.'
                : `Faltan ${plan.total_count - plan.matched_count} ajustes y pulsar Apply.`}
            </div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className={`score-number ${scoreClass}`}>{plan.comfort_score}%</div>
            <div className="mono" style={{ fontSize: '0.72rem', color: '#6b7280', marginTop: 4 }}>
              {plan.matched_count}/{plan.total_count} LISTOS
            </div>
          </div>
        </div>
      </section>

      {plan.alerts.length > 0 && (
        <section className="alerts-stack">
          {plan.alerts.map((al, idx) => (
            <div className={`alert-banner ${al.severity}`} key={idx}>
              <AlertTriangle size={17} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <div style={{ fontWeight: 700, marginBottom: 2 }}>{al.title}</div>
                <div style={{ opacity: 0.9 }}>{al.detail}</div>
              </div>
            </div>
          ))}
        </section>
      )}

      <main className="main-workspace">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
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

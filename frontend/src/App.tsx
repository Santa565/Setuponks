import React, { useEffect, useState } from 'react';
import {
  Activity,
  FlaskConical,
  Layers,
  Monitor,
  Thermometer,
  Wind,
  Fuel,
} from 'lucide-react';
import {
  WS_URL,
  applyInMockGarage,
  checkUpdates,
  fetchCatalog,
  fetchInitialState,
  reanchorGarageBaseline,
  saveCarTrackNote,
  saveCurrentComboSetup,
  updateComfort,
  updateMockScenario,
  updateWindowMode,
  uploadAndAnalyzeIbtFile,
  uploadExternalStoFile,
} from './api';
import { ComfortAndFeedback } from './components/ComfortAndFeedback';
import { GarageChecklist } from './components/GarageChecklist';
import { ModeSelectorBar } from './components/ModeSelectorBar';
import { OverlayView } from './components/OverlayView';
import { SavedComboPrompt } from './components/SavedComboPrompt';
import { SimulatorDrawer } from './components/SimulatorDrawer';
import { StoAndIbtPanel } from './components/StoAndIbtPanel';
import { TelemetryAndNotes } from './components/TelemetryAndNotes';
import { UpdateBanner } from './components/UpdateBanner';
import { WelcomeModal } from './components/WelcomeModal';
import { AppState, CatalogData } from './types';

type ActiveTab = 'garage' | 'feel' | 'telemetry';

export const App: React.FC = () => {
  const [state, setState] = useState<AppState | null>(null);
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>('garage');
  const [showSimLab, setShowSimLab] = useState<boolean>(false);
  const [showProfileModal, setShowProfileModal] = useState<boolean>(false);
  const [wsConnected, setWsConnected] = useState<boolean>(false);
  const [dropBannerMsg, setDropBannerMsg] = useState<string>('');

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

  const handleSaveCombo = async (): Promise<string> => {
    const res = await saveCurrentComboSetup();
    setState(res.state);
    return res.result.message;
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

  const handleGlobalFileDrop = async (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (!file) return;
    const low = file.name.toLowerCase();
    if (low.endsWith('.sto')) {
      const res = await uploadExternalStoFile(file);
      if (res.result.ok) {
        setState(await updateComfort({ respect_sto_chassis: true }));
      } else {
        setState(res.state);
      }
      setDropBannerMsg(res.result.message);
      setTimeout(() => setDropBannerMsg(''), 7000);
    } else if (low.endsWith('.ibt')) {
      const res = await uploadAndAnalyzeIbtFile(file);
      setState(res.state);
      setDropBannerMsg(
        res.report.ok
          ? `Telemetria ${file.name} analizada y aplicada.`
          : res.report.message || 'No se pudo analizar el archivo .ibt',
      );
      setTimeout(() => setDropBannerMsg(''), 6000);
    }
  };

  if (isOverlayView) {
    return (
      <OverlayView
        state={state}
        onStateChange={setState}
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
  const pendingCount = plan.total_count - plan.matched_count;
  const feelCount = state.comfort.active_symptoms.length;

  const tempClass =
    session.conditions.track_temp_c >= 38
      ? 'temp-hot'
      : session.conditions.track_temp_c <= 19
      ? 'temp-cold'
      : 'temp-ok';

  const needsOnboarding = !state.driver_profile?.accepted_terms || !state.driver_profile?.name;

  return (
    <div
      className="dashboard-shell"
      onDragOver={(e) => e.preventDefault()}
      onDrop={handleGlobalFileDrop}
    >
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

      {/* 1. Barra Superior */}
      <header className="topbar">
        <div className="brand-group">
          <div className="brand-logo">
            <Activity size={18} color="#9ba1ad" />
            <span>SETUPONKS</span>
            <span className="mono" style={{ fontSize: '0.7rem', color: '#6b7280', fontWeight: 500 }}>
              v1.5.2
            </span>
          </div>

          <div className={`status-pill ${isLive ? 'live' : 'sim'}`}>
            <span className="pulse-dot" />
            {isLive
              ? 'EN VIVO CON iRACING'
              : `MODO SIMULADOR${wsConnected ? '' : ' - RECONECTANDO'}`}
          </div>

          {state.driver_profile?.name && (
            <button
              className="btn btn-sm"
              title="Editar perfil de piloto o ver Términos"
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
              {showSimLab ? 'Cerrar Simulador' : 'Cambiar Carro / Pista'}
            </button>
          )}

          <button
            className="btn"
            title="Vista compacta sobre el juego (F8)"
            onClick={() => handleToggleSimulatedGameFocus(true)}
          >
            <Layers size={14} color="#9ba1ad" />
            Compacto (F8)
          </button>

          <div className="segmented" title="Comportamiento automático con Alt+Tab">
            <button
              className={state.window.preference === 'auto' ? 'active' : ''}
              onClick={() => handleWindowPreference('auto')}
            >
              <Monitor size={13} />
              Auto
            </button>
            <button
              className={state.window.preference === 'dashboard' ? 'active' : ''}
              onClick={() => handleWindowPreference('dashboard')}
            >
              Completa
            </button>
            <button
              className={state.window.preference === 'overlay' ? 'active' : ''}
              onClick={() => handleWindowPreference('overlay')}
            >
              Overlay
            </button>
          </div>

          {window.setuponksDesktop?.isElectron && (
            <div className="win-controls">
              <button className="win-btn" title="Minimizar" onClick={() => window.setuponksDesktop?.minimize?.()}>
                -
              </button>
              <button className="win-btn" title="Maximizar" onClick={() => window.setuponksDesktop?.toggleMaximize?.()}>
                []
              </button>
              <button className="win-btn close" title="Cerrar" onClick={() => window.setuponksDesktop?.closeApp?.()}>
                X
              </button>
            </div>
          )}
        </div>
      </header>

      <UpdateBanner updateInfo={state.update_info} />

      {dropBannerMsg && (
        <div
          style={{
            background: '#17231c',
            border: '1px solid #2c4a37',
            borderRadius: 6,
            padding: '10px 14px',
            marginBottom: 10,
            fontSize: '0.8rem',
            fontWeight: 600,
            color: '#9ec4ac',
          }}
        >
          {dropBannerMsg}
        </div>
      )}

      {!isLive && showSimLab && (
        <SimulatorDrawer state={state} catalog={catalog} onUpdateMock={handleUpdateMock} />
      )}

      {/* 2. Franja Resumen Compacta (Carro, Pista, Clima, Combustible y Progreso de un vistazo) */}
      <section className="session-strip">
        <div>
          <div style={{ fontSize: '1.06rem', fontWeight: 700, color: '#e6e8ec' }}>
            {session.car.name}
          </div>
          <div style={{ fontSize: '0.82rem', color: '#9ba1ad', marginTop: 2, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span>{session.track.name} ({session.track.length_km.toFixed(2)} km)</span>
            <span>·</span>
            <span style={{ color: '#cbd5e1' }}>
              {session.is_fixed_setup ? 'Setup Fijo' : 'Setup Abierto'}
            </span>
            {session.track.is_oval && (
              <span
                className="mono"
                style={{
                  fontSize: '0.68rem',
                  fontWeight: 700,
                  padding: '1px 6px',
                  borderRadius: 4,
                  background: '#241f16',
                  border: '1px solid #4d3d22',
                  color: '#d9be8c',
                }}
              >
                OVALO ASIMETRICO
              </span>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <div>
            <div className="metric-label">
              <Thermometer size={12} /> Asfalto
            </div>
            <div className={`mono ${tempClass}`} style={{ fontSize: '1rem', fontWeight: 700 }}>
              {session.conditions.track_temp_c.toFixed(1)} °C
            </div>
          </div>
          <div>
            <div className="metric-label">
              <Wind size={12} /> Pista
            </div>
            <div className="mono" style={{ fontSize: '0.86rem', fontWeight: 600, color: session.conditions.track_wetness >= 4 ? '#a3bcd4' : '#e6e8ec' }}>
              {session.conditions.track_wetness >= 4 ? 'Mojado' : 'Seco'} · {session.conditions.wind_speed_kmh.toFixed(0)} km/h
            </div>
          </div>
        </div>

        <div>
          <div className="metric-label">
            <Fuel size={12} /> Combustible
          </div>
          <div className="mono" style={{ fontSize: '0.96rem', fontWeight: 700, color: '#e6e8ec' }}>
            {plan.fuel_plan.recommended_start_liters} L{' '}
            <span style={{ fontSize: '0.75rem', fontWeight: 500, color: '#9ba1ad' }}>
              ({plan.fuel_plan.estimated_laps} vtas{plan.fuel_plan.bop_limited ? ' · BoP' : ''})
            </span>
          </div>
        </div>

        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '0.7rem', color: '#9ba1ad', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            Garaje
          </div>
          <div
            className="mono"
            style={{
              fontSize: '1.15rem',
              fontWeight: 700,
              color:
                plan.tech_inspection_passed === false
                  ? '#d99c98'
                  : pendingCount === 0
                  ? '#9ec4ac'
                  : '#d9be8c',
            }}
          >
            {plan.tech_inspection_passed === false
              ? 'Inspeccion fallida'
              : `${plan.matched_count}/${plan.total_count} listos`}
          </div>
        </div>
      </section>

      {/* 3. Aviso inteligente si ya existe un setup prehecho para este Carro + Circuito */}
      <SavedComboPrompt
        savedCombo={state.saved_combo}
        carName={session.car.name}
        trackName={session.track.name}
        onStateChange={(next) => setState(next)}
      />

      {/* 4. Navegación Limpia en 3 Pestañas */}
      <nav className="workspace-tabs">
        <button
          className={`tab-btn ${activeTab === 'garage' ? 'active' : ''}`}
          onClick={() => setActiveTab('garage')}
        >
          <span>Garaje</span>
          <span className={`tab-badge ${plan.tech_inspection_passed === false ? 'warn' : pendingCount === 0 ? 'ok' : 'warn'}`}>
            {plan.tech_inspection_passed === false
              ? 'Inspeccion'
              : pendingCount === 0
              ? 'Listo'
              : `${pendingCount} por mover`}
          </span>
        </button>

        <button
          className={`tab-btn ${activeTab === 'feel' ? 'active' : ''}`}
          onClick={() => setActiveTab('feel')}
        >
          <span>¿Cómo sentiste el carro?</span>
          {feelCount > 0 && <span className="tab-badge warn">{feelCount}</span>}
        </button>

        <button
          className={`tab-btn ${activeTab === 'telemetry' ? 'active' : ''}`}
          onClick={() => setActiveTab('telemetry')}
        >
          <span>Telemetría y Archivos</span>
        </button>
      </nav>

      {/* 5. Contenido de la Pestaña Seleccionada */}
      {activeTab === 'garage' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <ModeSelectorBar
            comfort={state.comfort}
            fuelPlan={plan.fuel_plan}
            onUpdateComfort={handleUpdateComfort}
          />

          {plan.alerts.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {plan.alerts.map((al, idx) => {
                const isErr = al.severity === 'tech_error';
                const isWarn = al.severity === 'bop' || al.severity === 'oval' || al.severity === 'hot';
                return (
                  <div
                    key={idx}
                    style={{
                      padding: '10px 14px',
                      borderRadius: 6,
                      background: isErr ? '#281616' : isWarn ? '#241f16' : '#171c23',
                      border: isErr ? '1px solid #8c3732' : isWarn ? '1px solid #4d3d22' : '1px solid #2b3442',
                      color: isErr ? '#f2dad8' : '#e6e8ec',
                    }}
                  >
                    <div style={{ fontSize: '0.82rem', fontWeight: 700, color: isErr ? '#f2dad8' : isWarn ? '#d9be8c' : '#cbd5e1' }}>
                      {al.title}
                    </div>
                    <div style={{ fontSize: '0.75rem', color: isErr ? '#e8c5c2' : '#9ba1ad', marginTop: 2 }}>
                      {al.detail}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <GarageChecklist
            recommendedBaseSto={plan.recommended_base_sto}
            loadedSetupName={session.loaded_setup_name}
            isSimulator={!isLive}
            isFixedSetup={session.is_fixed_setup}
            techPassed={plan.tech_inspection_passed !== false}
            techFailures={plan.tech_failures_es || []}
            checklist={plan.checklist}
            stoStatus={state.sto_status}
            localStoFiles={session.car.local_sto_files}
            respectStoChassis={Boolean(state.comfort.respect_sto_chassis)}
            onMockApply={handleMockApply}
            onReanchorBaseline={handleReanchor}
            onSaveCombo={handleSaveCombo}
            onUpdateComfort={handleUpdateComfort}
            onStateChange={setState}
          />
        </div>
      )}

      {activeTab === 'feel' && (
        <ComfortAndFeedback
          comfort={state.comfort}
          symptomsCatalog={catalog.symptoms}
          pendingCount={pendingCount}
          onUpdateComfort={handleUpdateComfort}
          onGoToGarage={() => setActiveTab('garage')}
        />
      )}

      {activeTab === 'telemetry' && (
        <div className="two-col-grid">
          <StoAndIbtPanel state={state} onStateChange={setState} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <TelemetryAndNotes state={state} onSaveNote={handleSaveNote} />
          </div>
        </div>
      )}
    </div>
  );
};

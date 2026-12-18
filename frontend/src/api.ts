import { AppState, CatalogData, IbtReport, UpdateInfo } from './types';

const isLocalhost =
  typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' ||
    window.location.hostname === '127.0.0.1' ||
    window.location.protocol === 'file:');

export const API_BASE = isLocalhost ? 'http://127.0.0.1:8765' : '';
export const WS_URL = isLocalhost
  ? 'ws://127.0.0.1:8765/ws'
  : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`;

async function postJson<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(`Error HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchCatalog(): Promise<CatalogData> {
  const res = await fetch(`${API_BASE}/api/catalog`);
  return res.json() as Promise<CatalogData>;
}

export async function fetchInitialState(): Promise<AppState> {
  const res = await fetch(`${API_BASE}/api/state`);
  return res.json() as Promise<AppState>;
}

export function updateComfort(patch: Record<string, unknown>): Promise<AppState> {
  return postJson<AppState>('/api/comfort', patch);
}

export function reanchorGarageBaseline(): Promise<AppState> {
  return postJson<AppState>('/api/garage/reanchor', {});
}

export function updateMockScenario(patch: Record<string, unknown>): Promise<AppState> {
  return postJson<AppState>('/api/mock', patch);
}

export function applyInMockGarage(itemId: string = 'all'): Promise<AppState> {
  return postJson<AppState>('/api/mock/apply', { item_id: itemId });
}

export function updateWindowMode(patch: {
  preference?: 'auto' | 'dashboard' | 'overlay';
  simulated_iracing_focus?: boolean;
}): Promise<AppState> {
  return postJson<AppState>('/api/window-mode', patch);
}

export function saveCarTrackNote(car_id: string, track_id: string, note: string): Promise<{ ok: boolean; note: string }> {
  return postJson<{ ok: boolean; note: string }>('/api/notes', { car_id, track_id, note });
}

export function saveDriverProfile(payload: {
  name: string;
  email: string;
  accepted_terms: boolean;
  newsletter_opt_in: boolean;
}): Promise<AppState> {
  return postJson<AppState>('/api/profile', payload);
}

export async function checkUpdates(force: boolean = false): Promise<UpdateInfo> {
  const res = await fetch(`${API_BASE}/api/updates/check?force=${force ? 'true' : 'false'}`);
  return res.json() as Promise<UpdateInfo>;
}

export function downloadAndLaunchUpdate(): Promise<{
  ok: boolean;
  message: string;
  downloaded_path?: string;
  release_url?: string;
}> {
  return postJson('/api/updates/download?launch=true', {});
}

export function toggleStoAutoInject(enabled: boolean): Promise<AppState> {
  return postJson<AppState>('/api/sto/toggle-auto', { enabled });
}

export function saveCurrentIracingSto(custom_label: string = ''): Promise<{
  result: { ok: boolean; message: string; filename?: string };
  state: AppState;
}> {
  return postJson('/api/sto/save-current', { custom_label });
}

export function saveCurrentComboSetup(custom_label: string = ''): Promise<{
  result: { ok: boolean; message: string; sto_saved?: boolean };
  state: AppState;
}> {
  return postJson('/api/combo/save', { custom_label });
}

export function applySavedComboSetup(): Promise<{
  result: { ok: boolean; message: string };
  state: AppState;
}> {
  return postJson('/api/combo/apply-saved', {});
}

export function adaptNewComboSetup(): Promise<{
  result: { ok: boolean; message: string };
  state: AppState;
}> {
  return postJson('/api/combo/adapt-new', {});
}

export async function uploadExternalStoFile(file: File): Promise<{
  result: { ok: boolean; message: string; filename?: string };
  state: AppState;
}> {
  const buf = await file.arrayBuffer();
  const res = await fetch(`${API_BASE}/api/sto/upload?filename=${encodeURIComponent(file.name)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: buf,
  });
  return res.json();
}

export function activateExistingSto(filename: string): Promise<{
  result: { ok: boolean; message: string; filename?: string };
  state: AppState;
}> {
  return postJson('/api/sto/activate', { filename });
}

export function openStoFolderInExplorer(): Promise<{
  result: { ok: boolean; path: string; message: string };
}> {
  return postJson('/api/sto/open-folder', {});
}

export function analyzeLocalIbt(full_path: string): Promise<{ report: IbtReport; state: AppState }> {
  return postJson('/api/ibt/analyze-local', { full_path, apply_to_setup: true });
}

export async function uploadAndAnalyzeIbtFile(file: File): Promise<{ report: IbtReport; state: AppState }> {
  const buf = await file.arrayBuffer();
  const res = await fetch(
    `${API_BASE}/api/ibt/upload?filename=${encodeURIComponent(file.name)}&apply_to_setup=true`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream' },
      body: buf,
    },
  );
  return res.json();
}

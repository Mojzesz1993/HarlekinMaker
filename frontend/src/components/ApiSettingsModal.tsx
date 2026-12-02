import React, { useEffect, useState } from 'react';
import { Check, KeyRound, RefreshCw, Sparkles, X } from 'lucide-react';
import { api } from '../api';
import type { ModelOption, SettingsResponse } from '../types';

interface Props {
  open: boolean;
  onClose: () => void;
  settings: SettingsResponse | null;
  onSaved: (s: SettingsResponse) => void;
}

export const ApiSettingsModal: React.FC<Props> = ({ open, onClose, settings, onSaved }) => {
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [planningModel, setPlanningModel] = useState('gemini-3.5-flash-lite');
  const [proseModel, setProseModel] = useState('gemini-3.5-flash-lite');
  const [memoryModel, setMemoryModel] = useState('gemini-3.5-flash-lite');
  const [models, setModels] = useState<ModelOption[]>([]);
  const [loadingModels, setLoadingModels] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (open && settings) {
      setPlanningModel(settings.planning_model);
      setProseModel(settings.prose_model);
      setMemoryModel(settings.memory_model);
      setApiKeyInput('');
      setError('');
      fetchModels();
    }
  }, [open, settings]);

  const fetchModels = async (overrideKey?: string) => {
    setLoadingModels(true);
    try {
      const res = await api.getModels(overrideKey);
      setModels(res.models);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Nie udało się pobrać listy modeli.');
    } finally {
      setLoadingModels(false);
    }
  };

  if (!open) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload: Record<string, string> = {
        planning_model: planningModel,
        prose_model: proseModel,
        memory_model: memoryModel,
      };
      if (apiKeyInput.trim()) {
        payload.api_key = apiKeyInput.trim();
      }
      const updated = await api.updateSettings(payload);
      onSaved(updated);
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Błąd zapisu ustawień.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-2xl border border-stone-800 bg-stone-900 shadow-2xl">
        <div className="flex items-center justify-between border-b border-stone-800 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <KeyRound className="h-5 w-5 text-amber-400" />
            <h2 className="text-lg font-semibold text-stone-100">Konfiguracja Gemini API i Modeli</h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-stone-400 hover:bg-stone-800 hover:text-stone-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-5 p-6">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-stone-300">
              Klucz Google Gemini API
            </label>
            <div className="flex gap-2">
              <input
                type="password"
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                placeholder={
                  settings?.has_api_key
                    ? `Aktywny klucz: ${settings.masked_api_key} (${settings.api_key_source === 'env' ? 'z .env' : 'zapisany lokalnie'}) — wpisz nowy, aby nadpisać`
                    : 'Wklej swój klucz AIzaSy...'
                }
                className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => fetchModels(apiKeyInput.trim() || undefined)}
                disabled={loadingModels}
                title="Pobierz aktualną listę modeli z konta Gemini API"
                className="inline-flex items-center gap-1.5 rounded-xl border border-stone-700 bg-stone-800 px-3.5 py-2 text-xs font-medium text-stone-200 hover:bg-stone-700 disabled:opacity-50"
              >
                <RefreshCw className={`h-4 w-4 ${loadingModels ? 'animate-spin' : ''}`} />
                Odśwież modele
              </button>
            </div>
            <p className="mt-1.5 text-xs text-stone-400">
              Klucz jest przechowywany wyłącznie lokalnie w bazie SQLite na Twoim komputerze (lub odczytywany z pliku <code className="text-amber-300">.env</code>).
            </p>
          </div>

          <div className="space-y-4 rounded-xl border border-stone-800 bg-stone-950/60 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-400">
              <Sparkles className="h-4 w-4" />
              Podział ról modeli AI
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-stone-300">
                1. Model Architektury i Planowania (Spis treści, Biblia Powieści, Konspekt scen)
              </label>
              <select
                value={planningModel}
                onChange={(e) => setPlanningModel(e.target.value)}
                className="w-full rounded-lg border border-stone-700 bg-stone-900 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
              >
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-stone-300">
                2. Model Pisania Prozy i Szlifu Redaktorskiego (Etap 3 — właściwa treść książki)
              </label>
              <select
                value={proseModel}
                onChange={(e) => setProseModel(e.target.value)}
                className="w-full rounded-lg border border-stone-700 bg-stone-900 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
              >
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
              <p className="mt-1 text-[11px] text-stone-400">
                Wskazówka: <strong className="text-stone-300">gemini-3.8-flash</strong> to główny model najnowszej generacji, a <strong className="text-stone-300">gemini-3.5-flash-lite</strong> działa błyskawicznie nawet przy dużym obciążeniu serwerów Google (aplikacja ma też wbudowany automatyczny fallback przy błędach 503).
              </p>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-stone-300">
                3. Model Pamięci Kroczącej w tle (Streszczenia ciągłości fabularnej po każdej scenie)
              </label>
              <select
                value={memoryModel}
                onChange={(e) => setMemoryModel(e.target.value)}
                className="w-full rounded-lg border border-stone-700 bg-stone-900 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
              >
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.display_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-red-800/60 bg-red-950/50 px-4 py-2.5 text-xs text-red-300">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-stone-700 px-4 py-2 text-sm font-medium text-stone-300 hover:bg-stone-800"
            >
              Anuluj
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-xl bg-amber-500 px-5 py-2 text-sm font-semibold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
            >
              <Check className="h-4 w-4" />
              {saving ? 'Zapisywanie...' : 'Zapisz ustawienia'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

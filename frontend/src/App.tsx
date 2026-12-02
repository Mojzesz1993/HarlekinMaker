import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Feather,
  Image as ImageIcon,
  KeyRound,
  ListChecks,
  Loader2,
  Sliders,
} from 'lucide-react';
import { api } from './api';
import { ApiSettingsModal } from './components/ApiSettingsModal';
import { CoverCreatorStudio } from './components/CoverCreatorStudio';
import { ProjectLibrary } from './components/ProjectLibrary';
import { Stage0Config } from './components/Stage0Config';
import { Stage1TocAndBible } from './components/Stage1TocAndBible';
import { Stage2Outline } from './components/Stage2Outline';
import { Stage3WriterStudio } from './components/Stage3WriterStudio';
import type { MetaResponse, ProjectFull, ProjectSummary, SettingsResponse } from './types';

type ActiveTab = 'library' | 'stage0' | 'stage1' | 'stage2' | 'stage3' | 'cover';

export const App: React.FC = () => {
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [currentProject, setCurrentProject] = useState<ProjectFull | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>('library');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [uiError, setUiError] = useState('');

  const loadInitial = useCallback(async () => {
    try {
      const [m, s, p] = await Promise.all([
        api.getMeta(),
        api.getSettings(),
        api.listProjects(),
      ]);
      setMeta(m);
      setSettings(s);
      setProjects(p.projects);
    } catch (err: unknown) {
      setUiError(err instanceof Error ? err.message : 'Błąd połączenia z serwerem backendu.');
    }
  }, []);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  const refreshProjectsList = async () => {
    const p = await api.listProjects();
    setProjects(p.projects);
  };

  const selectProjectAndRoute = async (id: string, forceTab?: ActiveTab) => {
    try {
      setUiError('');
      const full = await api.getProject(id);
      setCurrentProject(full);
      if (forceTab) {
        setActiveTab(forceTab);
        return;
      }
      if (full.stage === 'config') setActiveTab('stage0');
      else if (full.stage === 'toc_draft') setActiveTab('stage1');
      else if (full.stage === 'toc_approved' || full.stage === 'outline_draft') setActiveTab('stage2');
      else setActiveTab('stage3');
    } catch (err: unknown) {
      setUiError(err instanceof Error ? err.message : 'Nie udało się otworzyć projektu.');
    }
  };

  // Odświeżanie (polling) stanu zadania AI w tle co 2.2 sekundy
  useEffect(() => {
    if (!currentProject) return;
    const isWorking =
      currentProject.is_busy ||
      ['generating_toc', 'revising_toc', 'generating_outline', 'revising_outline', 'writing_autopilot', 'polishing_chapter'].includes(
        currentProject.job_status
      );
    if (!isWorking) return;

    const timer = setInterval(async () => {
      try {
        const fresh = await api.getProject(currentProject.id);
        setCurrentProject(fresh);
        // Automatycznie przełącz widok, gdy zakończy się generowanie etapu
        if (currentProject.job_status === 'generating_toc' && fresh.job_status === 'idle' && fresh.chapters.length > 0) {
          setActiveTab('stage1');
        }
        if (currentProject.job_status === 'generating_outline' && fresh.job_status === 'idle' && fresh.stats.scene_count > 0) {
          setActiveTab('stage2');
        }
      } catch {
        // ignore transient network error
      }
    }, 2200);

    return () => clearInterval(timer);
  }, [currentProject?.id, currentProject?.job_status, currentProject?.is_busy]);

  const isBusy = Boolean(
    currentProject &&
      (currentProject.is_busy ||
        ['generating_toc', 'revising_toc', 'generating_outline', 'revising_outline', 'writing_autopilot', 'polishing_chapter'].includes(
          currentProject.job_status
        ))
  );

  const ensureApiKey = (): boolean => {
    if (!settings?.has_api_key) {
      setSettingsOpen(true);
      setUiError('Najpierw skonfiguruj klucz Google Gemini API w oknie Ustawień.');
      return false;
    }
    return true;
  };

  return (
    <div className="min-h-screen bg-stone-950 text-stone-100">
      {/* Górny pasek nawigacji */}
      <header className="sticky top-0 z-30 border-b border-stone-800/90 bg-stone-950/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={async () => {
                await refreshProjectsList();
                setCurrentProject(null);
                setActiveTab('library');
              }}
              className="flex items-center gap-2.5 text-left"
            >
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-amber-500 to-rose-600 text-stone-950 shadow-md shadow-amber-500/20">
                <Feather className="h-5 w-5" />
              </div>
              <div>
                <span className="text-base font-bold tracking-tight text-stone-100">
                  Harlekin<span className="text-amber-400">Maker</span>
                </span>
                <span className="block text-[11px] text-stone-400">
                  Studio Powieści Gemini AI (250–600 str.)
                </span>
              </div>
            </button>

            {currentProject && activeTab !== 'library' && (
              <button
                type="button"
                onClick={async () => {
                  await refreshProjectsList();
                  setCurrentProject(null);
                  setActiveTab('library');
                }}
                className="ml-2 inline-flex items-center gap-1.5 rounded-lg border border-stone-800 bg-stone-900 px-3 py-1.5 text-xs text-stone-300 hover:bg-stone-800"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Biblioteka
              </button>
            )}
          </div>

          {/* Nawigacja kroków aktywnego projektu */}
          {currentProject && activeTab !== 'library' && (
            <nav className="flex flex-wrap items-center gap-1 rounded-xl border border-stone-800 bg-stone-900/90 p-1">
              {(
                [
                  ['stage0', '0. Parametry', Sliders, true],
                  ['stage1', '1. Spis treści i Biblia', BookOpen, currentProject.chapters.length > 0 || currentProject.stage !== 'config'],
                  ['stage2', '2. Konspekt scen', ListChecks, currentProject.chapters.length > 0],
                  ['stage3', '3. Pisanie powieści', Feather, currentProject.stats.scene_count > 0],
                  ['cover', 'Okładka i Tytułowa', ImageIcon, true],
                ] as const
              ).map(([tabId, label, Icon, enabled]) => (
                <button
                  key={tabId}
                  type="button"
                  disabled={!enabled}
                  onClick={() => setActiveTab(tabId)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    activeTab === tabId
                      ? 'bg-amber-500 text-stone-950'
                      : enabled
                      ? 'text-stone-300 hover:bg-stone-800 hover:text-stone-100'
                      : 'cursor-not-allowed text-stone-600'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </nav>
          )}

          {/* Przycisk ustawień Gemini API */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setSettingsOpen(true)}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                settings?.has_api_key
                  ? 'border-stone-700 bg-stone-900 text-stone-200 hover:border-amber-500/50'
                  : 'border-amber-500 bg-amber-500/15 text-amber-300 animate-pulse'
              }`}
            >
              <KeyRound className="h-3.5 w-3.5 text-amber-400" />
              {settings?.has_api_key ? `API: ${settings.prose_model}` : 'Ustaw klucz Gemini API'}
            </button>
          </div>
        </div>
      </header>

      {/* Pasek statusu zadań w tle oraz błędów */}
      <div className="mx-auto max-w-7xl px-4 pt-4">
        {uiError && (
          <div className="mb-4 flex items-center justify-between rounded-xl border border-red-800/70 bg-red-950/60 px-4 py-3 text-xs text-red-200">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />
              <span>{uiError}</span>
            </div>
            <button onClick={() => setUiError('')} className="text-red-300 hover:text-white">
              ✕
            </button>
          </div>
        )}

        {currentProject && activeTab !== 'library' && currentProject.job_status === 'error' && currentProject.job_error && (
          <div className="mb-4 rounded-xl border border-red-800/70 bg-red-950/50 p-4 text-xs text-red-200">
            <div className="font-semibold text-red-300">{currentProject.job_message || 'Wystąpił błąd zadania AI:'}</div>
            <div className="mt-1 font-mono text-[11px] text-red-300/90">{currentProject.job_error}</div>
          </div>
        )}

        {currentProject && activeTab !== 'library' && isBusy && (
          <div className="mb-5 rounded-2xl border border-amber-500/40 bg-amber-950/25 p-4 shadow-lg">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <Loader2 className="h-5 w-5 shrink-0 animate-spin text-amber-400" />
                <div>
                  <p className="text-sm font-semibold text-amber-200">
                    {currentProject.job_message || 'Przetwarzanie zadania w Gemini API...'}
                  </p>
                  <p className="text-xs text-stone-400">
                    Postęp jest na bieżąco zapisywany w lokalnej bazie SQLite.
                  </p>
                </div>
              </div>
              {currentProject.job_progress > 0 && (
                <span className="text-xs font-bold text-amber-300">
                  {Math.round(currentProject.job_progress)}%
                </span>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Główny widok aktywnej zakładki */}
      <div className="mx-auto max-w-7xl px-4 pt-2">
        {!meta ? (
          <div className="flex items-center justify-center py-24 text-stone-400">
            <Loader2 className="mr-2 h-5 w-5 animate-spin text-amber-400" />
            Ładowanie studia HarlekinMaker...
          </div>
        ) : activeTab === 'library' ? (
          <ProjectLibrary
            projects={projects}
            onSelectProject={(id) => selectProjectAndRoute(id)}
            onCreateNew={() => {
              setCurrentProject(null);
              setActiveTab('stage0');
            }}
            onDeleteProject={async (id) => {
              await api.deleteProject(id);
              await refreshProjectsList();
            }}
            onImportJson={async (payload) => {
              const imported = await api.importProject(payload);
              await refreshProjectsList();
              setCurrentProject(imported);
              await selectProjectAndRoute(imported.id);
            }}
          />
        ) : activeTab === 'stage0' ? (
          <Stage0Config
            meta={meta}
            project={currentProject}
            busy={isBusy}
            onCreateAndGenerateToc={async (payload) => {
              if (!ensureApiKey()) return;
              try {
                setUiError('');
                const created = await api.createProject(payload);
                await api.generateToc(created.id);
                const fresh = await api.getProject(created.id);
                setCurrentProject(fresh);
                await refreshProjectsList();
              } catch (err: unknown) {
                setUiError(err instanceof Error ? err.message : 'Błąd tworzenia projektu.');
              }
            }}
            onUpdateConfig={async (payload) => {
              if (!currentProject) return;
              try {
                setUiError('');
                const updated = await api.patchProject(currentProject.id, payload);
                setCurrentProject(updated);
                await refreshProjectsList();
              } catch (err: unknown) {
                setUiError(err instanceof Error ? err.message : 'Błąd zapisu parametrów.');
              }
            }}
            onRegenerateToc={
              currentProject
                ? async () => {
                    if (!ensureApiKey()) return;
                    await api.generateToc(currentProject.id);
                    const fresh = await api.getProject(currentProject.id);
                    setCurrentProject(fresh);
                  }
                : undefined
            }
          />
        ) : activeTab === 'stage1' && currentProject ? (
          <Stage1TocAndBible
            project={currentProject}
            busy={isBusy}
            onSaveMetaAndBible={async (data) => {
              const updated = await api.patchProject(currentProject.id, data);
              setCurrentProject(updated);
            }}
            onSaveChapters={async (chapters) => {
              const updated = await api.saveChapters(currentProject.id, chapters);
              setCurrentProject(updated);
            }}
            onReviseAi={async (instructions, chapterId) => {
              if (!ensureApiKey()) return;
              await api.reviseToc(currentProject.id, instructions, chapterId);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
            onApproveAndGenerateOutline={async () => {
              if (!ensureApiKey()) return;
              await api.approveToc(currentProject.id);
              if (currentProject.stats.scene_count === 0) {
                await api.generateOutline(currentProject.id);
              }
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
              setActiveTab('stage2');
            }}
          />
        ) : activeTab === 'stage2' && currentProject ? (
          <Stage2Outline
            project={currentProject}
            busy={isBusy}
            onSaveChapterScenes={async (chapterId, scenes) => {
              const updated = await api.saveChapterScenes(currentProject.id, chapterId, scenes);
              setCurrentProject(updated);
            }}
            onReviseOutlineAi={async (instructions, chapterId) => {
              if (!ensureApiKey()) return;
              await api.reviseOutline(currentProject.id, instructions, chapterId);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
            onRegenerateFullOutline={async () => {
              if (!ensureApiKey()) return;
              await api.generateOutline(currentProject.id);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
            onApproveOutline={async () => {
              const updated = await api.approveOutline(currentProject.id);
              setCurrentProject(updated);
              setActiveTab('stage3');
            }}
          />
        ) : activeTab === 'stage3' && currentProject ? (
          <Stage3WriterStudio
            project={currentProject}
            busy={isBusy}
            onStartAutopilot={async (chapterId) => {
              if (!ensureApiKey()) return;
              await api.startAutopilot(currentProject.id, chapterId);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
            onPauseAutopilot={async () => {
              await api.pauseAutopilot(currentProject.id);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
            onSaveSceneContent={async (sceneId, content) => {
              const updated = await api.saveSceneContent(currentProject.id, sceneId, content);
              setCurrentProject(updated);
            }}
            onWriteSingleScene={async (sceneId, instructions) => {
              if (!ensureApiKey()) return;
              await api.writeSingleScene(currentProject.id, sceneId, instructions);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
            onPolishChapter={async (chapterId) => {
              if (!ensureApiKey()) return;
              await api.polishChapter(currentProject.id, chapterId);
              const fresh = await api.getProject(currentProject.id);
              setCurrentProject(fresh);
            }}
          />
        ) : activeTab === 'cover' && currentProject ? (
          <CoverCreatorStudio
            project={currentProject}
            onSavedProject={(updated) => {
              setCurrentProject(updated);
              refreshProjectsList();
            }}
            ensureApiKey={ensureApiKey}
          />
        ) : null}
      </div>

      <ApiSettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        onSaved={(s) => {
          setSettings(s);
          setUiError('');
        }}
      />
    </div>
  );
};

export default App;

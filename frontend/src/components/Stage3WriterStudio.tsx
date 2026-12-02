import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  Edit3,
  Feather,
  Loader2,
  Pause,
  Play,
  Save,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { api } from '../api';
import type { Chapter, ProjectFull, Scene } from '../types';

interface Props {
  project: ProjectFull;
  busy: boolean;
  onStartAutopilot: (chapterId?: string) => Promise<void>;
  onPauseAutopilot: () => Promise<void>;
  onSaveSceneContent: (sceneId: string, content: string) => Promise<void>;
  onWriteSingleScene: (sceneId: string, instructions: string) => Promise<void>;
  onPolishChapter: (chapterId: string) => Promise<void>;
}

export const Stage3WriterStudio: React.FC<Props> = ({
  project,
  busy,
  onStartAutopilot,
  onPauseAutopilot,
  onSaveSceneContent,
  onWriteSingleScene,
  onPolishChapter,
}) => {
  const [selectedChapterId, setSelectedChapterId] = useState<string>(
    project.chapters[0]?.id || ''
  );
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null); // null = czytnik całego rozdziału
  const [editorText, setEditorText] = useState('');
  const [dirtyText, setDirtyText] = useState(false);
  const [rewriteInstructions, setRewriteInstructions] = useState('');

  const currentChapter: Chapter | undefined =
    project.chapters.find((c) => c.id === selectedChapterId) || project.chapters[0];

  const currentScene: Scene | undefined = selectedSceneId
    ? currentChapter?.scenes.find((s) => s.id === selectedSceneId)
    : undefined;

  useEffect(() => {
    if (!selectedChapterId && project.chapters[0]?.id) {
      setSelectedChapterId(project.chapters[0].id);
    }
  }, [project.chapters]);

  useEffect(() => {
    if (currentScene && !dirtyText) {
      setEditorText(currentScene.content || '');
    }
  }, [currentScene?.id, currentScene?.content]);

  const handleSelectScene = async (chId: string, scId: string | null) => {
    if (dirtyText && currentScene?.id) {
      await onSaveSceneContent(currentScene.id, editorText);
      setDirtyText(false);
    }
    setSelectedChapterId(chId);
    setSelectedSceneId(scId);
    if (scId) {
      const ch = project.chapters.find((c) => c.id === chId);
      const sc = ch?.scenes.find((s) => s.id === scId);
      setEditorText(sc?.content || '');
    }
  };

  const handleSaveManual = async () => {
    if (!currentScene?.id) return;
    await onSaveSceneContent(currentScene.id, editorText);
    setDirtyText(false);
  };

  const isAutopilotRunning = project.job_status === 'writing_autopilot';
  const stats = project.stats;
  const pagePct = Math.min(100, Math.round((stats.written_pages / Math.max(1, project.target_pages)) * 100));
  const allScenesDone = stats.scene_count > 0 && stats.completed_scene_count === stats.scene_count;

  const liveScenePages = (editorText.length / 1800).toFixed(2);
  const liveSceneWords = editorText.trim() ? editorText.trim().split(/\s+/).length : 0;

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-16">
      {/* Pasek sterowania Autopilotem + statystyki stron maszynopisu + Eksport */}
      <div className="rounded-2xl border border-stone-800 bg-stone-900/90 p-5 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-bold text-stone-100">{project.title}</h2>
              <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs font-semibold text-amber-300">
                {project.target_language}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-4 text-xs text-stone-400">
              <span>
                Maszynopis (1800 zn.):{' '}
                <strong className="text-sm text-amber-300">{stats.written_pages}</strong> / {project.target_pages} str. ({pagePct}%)
              </span>
              <span>•</span>
              <span>
                Słów: <strong className="text-stone-200">{stats.total_words.toLocaleString('pl-PL')}</strong>
              </span>
              <span>•</span>
              <span>
                Sceny: <strong className="text-stone-200">{stats.completed_scene_count}</strong> / {stats.scene_count}
              </span>
              <span>•</span>
              <span>
                Tokeny API:{' '}
                <strong className="text-stone-300">
                  {((project.prompt_tokens + project.completion_tokens) / 1000).toFixed(1)}k
                </strong>
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {isAutopilotRunning ? (
              <button
                type="button"
                onClick={onPauseAutopilot}
                className="inline-flex items-center gap-2 rounded-xl bg-amber-500 px-5 py-2.5 text-sm font-bold text-stone-950 hover:bg-amber-400"
              >
                <Pause className="h-4 w-4" />
                Wstrzymaj Autopilot (Pauza)
              </button>
            ) : (
              !allScenesDone && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onStartAutopilot()}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-rose-500 px-5 py-2.5 text-sm font-bold text-stone-950 shadow-lg shadow-amber-500/20 hover:from-amber-400 hover:to-rose-400 disabled:opacity-50"
                >
                  <Play className="h-4 w-4 fill-current" />
                  {stats.completed_scene_count > 0 ? 'Wznów Autopilot (pisz dalej)' : 'Napisz całą powieść (Autopilot)'}
                </button>
              )
            )}
          </div>
        </div>

        {/* Pasek postępu objętości */}
        <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-stone-950">
          <div
            className="h-full rounded-full bg-gradient-to-r from-amber-500 via-rose-500 to-emerald-500 transition-all duration-500"
            style={{ width: `${Math.min(100, Math.max(2, pagePct))}%` }}
          />
        </div>

        {/* Pasek eksportu plików */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-800/80 pt-3.5">
          <span className="flex items-center gap-1.5 text-xs font-medium text-stone-400">
            <Download className="h-3.5 w-3.5 text-amber-400" />
            Eksportuj powieść w dowolnym momencie:
          </span>
          <div className="flex flex-wrap gap-2">
            {(
              [
                ['docx', 'DOCX (Maszynopis wydawniczy)'],
                ['epub', 'EPUB (Czytnik e-book)'],
                ['pdf', 'PDF (Książkowy A5)'],
                ['md', 'Markdown (.md)'],
                ['md_outline', 'MD + Konspekt'],
                ['txt', 'TXT'],
                ['json', 'Kopia zapasowa JSON'],
              ] as const
            ).map(([fmt, label]) => (
              <a
                key={fmt}
                href={api.getExportUrl(project.id, fmt)}
                className="rounded-lg border border-stone-700 bg-stone-800/90 px-3 py-1.5 text-xs font-medium text-stone-200 transition hover:border-amber-500/60 hover:bg-stone-800 hover:text-amber-300"
              >
                {label}
              </a>
            ))}
            {project.has_cover_image && (
              <a
                href={api.getCoverPngUrl(project.id, true)}
                className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs font-semibold text-amber-300 transition hover:bg-amber-500/20"
              >
                Okładka PNG
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Główny obszar roboczy: Drzewo rozdziałów i scen + Czytnik / Edytor */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Lewy panel nawigacji */}
        <aside className="lg:col-span-4 xl:col-span-3">
          <div className="max-h-[78vh] space-y-2 overflow-y-auto rounded-2xl border border-stone-800 bg-stone-900/80 p-3">
            {project.chapters.map((ch) => {
              const isChSelected = ch.id === currentChapter?.id;
              const chDone =
                ch.scenes.length > 0 && ch.scenes.every((s) => s.status === 'completed');

              return (
                <div
                  key={ch.id || ch.chapter_number}
                  className={`rounded-xl border transition ${
                    isChSelected
                      ? 'border-amber-500/50 bg-stone-950/90'
                      : 'border-stone-800/70 bg-stone-950/40'
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => ch.id && handleSelectScene(ch.id, null)}
                    className="flex w-full items-start justify-between gap-2 p-3 text-left"
                  >
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-bold text-amber-400">
                          Rozdz. {ch.chapter_number}
                        </span>
                        {ch.is_polished && (
                          <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                            Zredagowano
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs font-semibold text-stone-100">{ch.title}</p>
                    </div>
                    <div className="text-right">
                      <span className="text-[11px] font-medium text-stone-300">
                        {ch.written_pages || 0}/{ch.target_pages} str.
                      </span>
                      <div className="mt-0.5 flex justify-end">
                        {chDone ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                        ) : (
                          <Clock className="h-3.5 w-3.5 text-stone-500" />
                        )}
                      </div>
                    </div>
                  </button>

                  {isChSelected && (
                    <div className="border-t border-stone-800/80 px-2.5 pb-2.5 pt-2 space-y-1">
                      <button
                        type="button"
                        onClick={() => ch.id && handleSelectScene(ch.id, null)}
                        className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs transition ${
                          selectedSceneId === null
                            ? 'bg-amber-500/20 font-semibold text-amber-200'
                            : 'text-stone-400 hover:bg-stone-900 hover:text-stone-200'
                        }`}
                      >
                        <BookOpen className="h-3.5 w-3.5" />
                        Czytaj cały rozdział
                      </button>

                      {ch.scenes.map((sc) => {
                        const isScSelected = sc.id === selectedSceneId;
                        return (
                          <button
                            key={sc.id || sc.scene_number}
                            type="button"
                            onClick={() => ch.id && sc.id && handleSelectScene(ch.id, sc.id)}
                            className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                              isScSelected
                                ? 'bg-amber-500/20 font-semibold text-amber-200'
                                : 'text-stone-300 hover:bg-stone-900'
                            }`}
                          >
                            <span className="truncate">
                              {sc.scene_number}. {sc.title}
                            </span>
                            <span className="shrink-0">
                              {sc.status === 'completed' && (
                                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                              )}
                              {sc.status === 'generating' && (
                                <Loader2 className="h-3.5 w-3.5 animate-spin text-amber-400" />
                              )}
                              {sc.status === 'error' && (
                                <AlertCircle className="h-3.5 w-3.5 text-red-400" />
                              )}
                              {sc.status === 'pending' && (
                                <Clock className="h-3.5 w-3.5 text-stone-600" />
                              )}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </aside>

        {/* Prawy panel: Czytnik rozdziału LUB Edytor pojedynczej sceny */}
        <main className="lg:col-span-8 xl:col-span-9">
          {currentChapter && !currentScene && (
            <div className="rounded-2xl border border-stone-800 bg-stone-900/85 p-6 sm:p-8 shadow-xl">
              {/* Pasek narzędzi rozdziału */}
              <div className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-stone-800 pb-4">
                <div>
                  <span className="text-xs font-bold uppercase tracking-wider text-amber-400">
                    Rozdział {currentChapter.chapter_number}
                  </span>
                  <h3 className="text-2xl font-bold text-stone-100">{currentChapter.title}</h3>
                  <p className="mt-1 text-xs text-stone-400">
                    Napisano {currentChapter.written_pages || 0} z {currentChapter.target_pages} planowanych stron maszynopisu (
                    {(currentChapter.word_count || 0).toLocaleString('pl-PL')} słów)
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  {currentChapter.id &&
                    currentChapter.scenes.some((s) => s.status !== 'completed') && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => currentChapter.id && onStartAutopilot(currentChapter.id)}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500 px-4 py-2 text-xs font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
                      >
                        <Feather className="h-3.5 w-3.5" />
                        Napisz ten rozdział
                      </button>
                    )}

                  {currentChapter.id &&
                    currentChapter.scenes.some((s) => s.content?.trim()) && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => currentChapter.id && onPolishChapter(currentChapter.id)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20 disabled:opacity-50"
                        title="Wygładza przejścia między scenami, usuwa powtórzenia wyrazów i dopracowuje interpunkcję dialogową"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Szlif redaktorski rozdziału
                      </button>
                    )}
                </div>
              </div>

              {/* Treść czytelnicza rozdziału */}
              {currentChapter.scenes.every((s) => !s.content?.trim()) ? (
                <div className="py-16 text-center space-y-3">
                  <Feather className="mx-auto h-10 w-10 text-stone-600" />
                  <p className="text-sm text-stone-400">
                    Ten rozdział czeka na napisanie. Uruchom <strong>Autopilot</strong> powyżej lub wybierz pojedynczą scenę z panelu po lewej.
                  </p>
                </div>
              ) : (
                <article className="mx-auto max-w-3xl space-y-8 font-serif-book text-[16.5px] leading-[1.85] text-stone-200">
                  {currentChapter.scenes.map((sc, sIdx) => (
                    <div key={sc.id || sIdx} className="group relative">
                      {sIdx > 0 && sc.content?.trim() && (
                        <div className="my-8 text-center tracking-[0.5em] text-stone-500">* * *</div>
                      )}
                      {sc.content?.trim() ? (
                        <div className="space-y-4">
                          <div className="flex items-center justify-between rounded-lg bg-stone-950/60 px-3 py-1.5 font-sans text-xs text-stone-400">
                            <span>
                              Scena {sc.scene_number}: <strong className="text-stone-300">{sc.title}</strong> (POV: {sc.pov_character} •{' '}
                              {sc.written_pages} str.)
                            </span>
                            <button
                              type="button"
                              onClick={() => currentChapter.id && sc.id && handleSelectScene(currentChapter.id, sc.id)}
                              className="inline-flex items-center gap-1 text-amber-400 hover:text-amber-300"
                            >
                              <Edit3 className="h-3.5 w-3.5" /> Edytuj / Przepisz scenę
                            </button>
                          </div>
                          {sc.content
                            .split(/\n\s*\n|\n/)
                            .filter((p) => p.trim())
                            .map((para, pIdx) => (
                              <p key={pIdx} className="text-justify indent-6 first:indent-0">
                                {para}
                              </p>
                            ))}
                        </div>
                      ) : (
                        <div className="rounded-xl border border-dashed border-stone-800 p-4 font-sans text-xs text-stone-500">
                          Scena {sc.scene_number} ({sc.title}) — jeszcze nienapisana.
                        </div>
                      )}
                    </div>
                  ))}
                </article>
              )}
            </div>
          )}

          {/* Widok edycji pojedynczej sceny */}
          {currentChapter && currentScene && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-stone-800 bg-stone-900/85 p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="text-xs font-bold text-amber-400">
                      Rozdział {currentChapter.chapter_number} • Scena {currentScene.scene_number} (POV: {currentScene.pov_character})
                    </span>
                    <h3 className="text-lg font-bold text-stone-100">{currentScene.title}</h3>
                  </div>

                  <div className="flex items-center gap-2.5">
                    <span className="text-xs text-stone-400">
                      Objętość: <strong className="text-amber-300">{liveScenePages}</strong> / {currentScene.target_pages} str. ({liveSceneWords} słów)
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={handleSaveManual}
                      className={`inline-flex items-center gap-1.5 rounded-xl border px-4 py-2 text-xs font-semibold ${
                        dirtyText
                          ? 'border-amber-500 bg-amber-500/15 text-amber-300'
                          : 'border-stone-700 bg-stone-800 text-stone-200 hover:bg-stone-700'
                      }`}
                    >
                      <Save className="h-3.5 w-3.5" />
                      {dirtyText ? 'Zapisz tekst sceny *' : 'Zapisano'}
                    </button>
                  </div>
                </div>

                {/* Ściągawka z konspektu tej sceny */}
                <details className="mt-3 rounded-xl border border-stone-800 bg-stone-950/70 p-3 text-xs text-stone-300">
                  <summary className="cursor-pointer font-semibold text-stone-200">
                    Podgląd konspektu tej sceny ({currentScene.setting_and_time})
                  </summary>
                  <div className="mt-2 space-y-1.5 text-stone-400">
                    <p>
                      <strong className="text-stone-300">Przebieg:</strong> {currentScene.synopsis}
                    </p>
                    <p>
                      <strong className="text-stone-300">Konflikt:</strong> {currentScene.conflict_and_stakes}
                    </p>
                    <p>
                      <strong className="text-stone-300">Zakończenie / Hook:</strong> {currentScene.emotional_beat_and_hook}
                    </p>
                  </div>
                </details>

                {/* Wygeneruj lub przepisz scenę z uwagami AI */}
                <div className="mt-3 flex flex-col gap-2.5 sm:flex-row">
                  <input
                    type="text"
                    value={rewriteInstructions}
                    onChange={(e) => setRewriteInstructions(e.target.value)}
                    placeholder={
                      currentScene.content?.trim()
                        ? 'Opcjonalne instrukcje przepisania sceny przez AI, np. "Dodaj więcej dialogu i napięcia przy kolacji"...'
                        : 'Opcjonalne wskazówki przed napisaniem sceny przez AI...'
                    }
                    className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2 text-xs text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={busy || !currentScene.id}
                    onClick={async () => {
                      if (!currentScene.id) return;
                      if (dirtyText) await handleSaveManual();
                      await onWriteSingleScene(currentScene.id, rewriteInstructions);
                      setRewriteInstructions('');
                    }}
                    className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-amber-500 px-4 py-2 text-xs font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
                  >
                    <Wand2 className="h-3.5 w-3.5" />
                    {currentScene.content?.trim() ? 'Przepisz scenę przez AI' : 'Napisz tę scenę przez AI'}
                  </button>
                </div>
              </div>

              <textarea
                rows={24}
                value={editorText}
                onChange={(e) => {
                  setEditorText(e.target.value);
                  setDirtyText(true);
                }}
                placeholder="Tutaj pojawi się wygenerowana treść sceny lub możesz wpisać ją własnoręcznie..."
                className="w-full rounded-2xl border border-stone-800 bg-stone-900/90 p-6 font-serif-book text-base leading-relaxed text-stone-100 placeholder-stone-600 focus:border-amber-500 focus:outline-none"
              />
            </div>
          )}
        </main>
      </div>
    </div>
  );
};

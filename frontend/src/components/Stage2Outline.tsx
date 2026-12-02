import React, { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  CheckCircle2,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
} from 'lucide-react';
import type { Chapter, ProjectFull, Scene } from '../types';

interface Props {
  project: ProjectFull;
  busy: boolean;
  onSaveChapterScenes: (chapterId: string, scenes: Partial<Scene>[]) => Promise<void>;
  onReviseOutlineAi: (instructions: string, chapterId?: string) => Promise<void>;
  onRegenerateFullOutline: () => Promise<void>;
  onApproveOutline: () => Promise<void>;
}

export const Stage2Outline: React.FC<Props> = ({
  project,
  busy,
  onSaveChapterScenes,
  onReviseOutlineAi,
  onRegenerateFullOutline,
  onApproveOutline,
}) => {
  const [selectedChapterId, setSelectedChapterId] = useState<string>(
    project.chapters[0]?.id || ''
  );
  const [localScenes, setLocalScenes] = useState<Scene[]>([]);
  const [dirty, setDirty] = useState(false);

  const [aiInstructions, setAiInstructions] = useState('');
  const [aiScopeAll, setAiScopeAll] = useState(false);

  const currentChapter: Chapter | undefined =
    project.chapters.find((c) => c.id === selectedChapterId) || project.chapters[0];

  useEffect(() => {
    if (!selectedChapterId && project.chapters[0]?.id) {
      setSelectedChapterId(project.chapters[0].id);
    }
  }, [project.chapters]);

  useEffect(() => {
    if (currentChapter) {
      setLocalScenes(currentChapter.scenes || []);
      setDirty(false);
    }
  }, [currentChapter?.id, project.updated_at]);

  const selectChapter = async (newChId: string) => {
    if (dirty && currentChapter?.id) {
      await onSaveChapterScenes(currentChapter.id, localScenes);
    }
    setSelectedChapterId(newChId);
  };

  const updateScene = (idx: number, patch: Partial<Scene>) => {
    setLocalScenes((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
    setDirty(true);
  };

  const moveScene = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= localScenes.length) return;
    const copy = [...localScenes];
    const [item] = copy.splice(idx, 1);
    copy.splice(target, 0, item);
    setLocalScenes(copy.map((s, i) => ({ ...s, scene_number: i + 1 })));
    setDirty(true);
  };

  const addScene = () => {
    const nextNum = localScenes.length + 1;
    const defaultPov = project.story_bible?.characters?.[0]?.name || 'Główny bohater';
    setLocalScenes((prev) => [
      ...prev,
      {
        scene_number: nextNum,
        title: `Nowa scena ${nextNum}`,
        pov_character: defaultPov,
        setting_and_time: '',
        characters_present: defaultPov,
        synopsis: 'Szczegółowy opis przebiegu wydarzeń w scenie...',
        conflict_and_stakes: '',
        emotional_beat_and_hook: '',
        target_pages: 3.5,
        content: '',
        char_count: 0,
        word_count: 0,
        status: 'pending',
      },
    ]);
    setDirty(true);
  };

  const removeScene = (idx: number) => {
    setLocalScenes((prev) =>
      prev.filter((_, i) => i !== idx).map((s, i) => ({ ...s, scene_number: i + 1 }))
    );
    setDirty(true);
  };

  const handleSaveCurrent = async () => {
    if (!currentChapter?.id) return;
    await onSaveChapterScenes(currentChapter.id, localScenes);
    setDirty(false);
  };

  const handleReviseAi = async () => {
    if (!aiInstructions.trim()) return;
    if (dirty && currentChapter?.id) {
      await handleSaveCurrent();
    }
    await onReviseOutlineAi(
      aiInstructions.trim(),
      aiScopeAll ? undefined : currentChapter?.id
    );
    setAiInstructions('');
  };

  const handleApprove = async () => {
    if (dirty && currentChapter?.id) {
      await handleSaveCurrent();
    }
    await onApproveOutline();
  };

  const chapterScenesPages = localScenes.reduce((s, x) => s + Number(x.target_pages || 0), 0);

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-16">
      {/* Górny pasek podsumowania i akceptacji */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-800 bg-stone-900/85 p-5">
        <div>
          <h2 className="text-lg font-bold text-stone-100">
            Etap 2: Szczegółowy Konspekt Scen ({project.stats.scene_count} scen w {project.chapters.length} rozdziałach)
          </h2>
          <p className="text-xs text-stone-400">
            Zaplanowana objętość scen: <strong className="text-amber-300">{project.stats.planned_scene_pages}</strong> /{' '}
            {project.target_pages} stron maszynopisu
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {project.stats.scene_count === 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={onRegenerateFullOutline}
              className="inline-flex items-center gap-2 rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              Wygeneruj szczegółowy konspekt scen
            </button>
          )}

          <button
            type="button"
            disabled={busy || !currentChapter?.id}
            onClick={handleSaveCurrent}
            className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
              dirty
                ? 'border-amber-500 bg-amber-500/15 text-amber-300'
                : 'border-stone-700 bg-stone-800 text-stone-200 hover:bg-stone-700'
            }`}
          >
            <Save className="h-4 w-4" />
            {dirty ? 'Zapisz sceny rozdziału *' : 'Zapisano rozdział'}
          </button>

          <button
            type="button"
            disabled={busy || project.stats.scene_count === 0}
            onClick={handleApprove}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 px-5 py-2.5 text-sm font-bold text-stone-950 shadow-lg shadow-emerald-500/20 hover:from-emerald-400 hover:to-teal-400 disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            Zaakceptuj Konspekt i przejdź do Pisania Powieści
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Panel korekt AI */}
      <div className="rounded-2xl border border-amber-500/30 bg-gradient-to-r from-amber-950/30 via-stone-900 to-stone-900 p-5">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-300">
            <Sparkles className="h-4 w-4" />
            Wdróż uwagi do konspektu scen przez AI
          </div>
          <div className="flex items-center gap-3 text-xs text-stone-300">
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="radio"
                checked={!aiScopeAll}
                onChange={() => setAiScopeAll(false)}
                className="accent-amber-500"
              />
              Tylko wybrany rozdział ({currentChapter ? `Rozdz. ${currentChapter.chapter_number}` : ''})
            </label>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input
                type="radio"
                checked={aiScopeAll}
                onChange={() => setAiScopeAll(true)}
                className="accent-amber-500"
              />
              Wszystkie rozdziały konspektu
            </label>
          </div>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row">
          <textarea
            rows={2}
            value={aiInstructions}
            onChange={(e) => setAiInstructions(e.target.value)}
            placeholder="Np. 'W scenie 2 zmień POV na Marka i spraw, aby podsłuchał rozmowę telefoniczną Julii; dodaj czwartą scenę konfrontacji na tarasie'..."
            className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
          />
          <button
            type="button"
            disabled={busy || !aiInstructions.trim()}
            onClick={handleReviseAi}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-amber-500 px-5 py-2.5 text-sm font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            Wdróż uwagi AI
          </button>
        </div>
      </div>

      {/* Układ dwukolumnowy: Nawigacja rozdziałów po lewej + Sceny wybranego rozdziału po prawej */}
      <div className="grid gap-6 lg:grid-cols-12">
        <aside className="lg:col-span-4 xl:col-span-3">
          <div className="max-h-[75vh] space-y-1.5 overflow-y-auto rounded-2xl border border-stone-800 bg-stone-900/75 p-3">
            {project.chapters.map((ch) => {
              const isSelected = ch.id === currentChapter?.id;
              const scCount = ch.scenes?.length || 0;
              return (
                <button
                  key={ch.id || ch.chapter_number}
                  type="button"
                  onClick={() => ch.id && selectChapter(ch.id)}
                  className={`flex w-full flex-col rounded-xl border px-3.5 py-2.5 text-left transition ${
                    isSelected
                      ? 'border-amber-500/70 bg-amber-500/15'
                      : 'border-transparent bg-stone-950/50 hover:border-stone-800 hover:bg-stone-900'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-amber-400">
                      Rozdział {ch.chapter_number}
                    </span>
                    <span className="text-[11px] text-stone-400">
                      {scCount} scen • {ch.target_pages} str.
                    </span>
                  </div>
                  <span className="mt-0.5 line-clamp-1 text-sm font-medium text-stone-100">
                    {ch.title}
                  </span>
                </button>
              );
            })}
          </div>
        </aside>

        <div className="space-y-4 lg:col-span-8 xl:col-span-9">
          {currentChapter && (
            <div className="rounded-2xl border border-stone-800 bg-stone-900/60 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-bold text-stone-100">
                  Rozdział {currentChapter.chapter_number}: {currentChapter.title}
                </h3>
                <span className="text-xs text-amber-300">
                  Suma scen: {chapterScenesPages.toFixed(1)} / {currentChapter.target_pages} str. maszynopisu
                </span>
              </div>
              <p className="mt-1 text-xs leading-relaxed text-stone-400">{currentChapter.summary}</p>
            </div>
          )}

          {localScenes.map((sc, idx) => (
            <div
              key={sc.id || idx}
              className="rounded-2xl border border-stone-800 bg-stone-900/80 p-5 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-1 items-center gap-2.5">
                  <span className="rounded-lg bg-amber-500/15 px-2.5 py-1 text-xs font-bold text-amber-300">
                    Scena {idx + 1}
                  </span>
                  <input
                    type="text"
                    value={sc.title}
                    onChange={(e) => updateScene(idx, { title: e.target.value })}
                    placeholder="Tytuł roboczy sceny"
                    className="flex-1 rounded-lg border border-stone-700 bg-stone-950 px-3 py-1.5 text-sm font-semibold text-stone-100 focus:border-amber-500 focus:outline-none"
                  />
                </div>

                <div className="flex items-center gap-2">
                  <div className="flex items-center gap-1 rounded-lg border border-stone-700 bg-stone-950 px-2.5 py-1">
                    <span className="text-[11px] text-stone-400">Stron:</span>
                    <input
                      type="number"
                      step={0.5}
                      min={1}
                      max={15}
                      value={sc.target_pages}
                      onChange={(e) => updateScene(idx, { target_pages: Number(e.target.value) })}
                      className="w-12 bg-transparent text-center text-xs font-bold text-amber-300 focus:outline-none"
                    />
                  </div>
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={() => moveScene(idx, -1)}
                    className="rounded-lg border border-stone-800 p-1.5 text-stone-400 hover:bg-stone-800 disabled:opacity-30"
                  >
                    <ArrowUp className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === localScenes.length - 1}
                    onClick={() => moveScene(idx, 1)}
                    className="rounded-lg border border-stone-800 p-1.5 text-stone-400 hover:bg-stone-800 disabled:opacity-30"
                  >
                    <ArrowDown className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => removeScene(idx)}
                    className="rounded-lg border border-stone-800 p-1.5 text-stone-400 hover:text-red-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-3">
                <div>
                  <label className="mb-1 block text-[11px] text-stone-400">Bohater POV (perspektywa)</label>
                  <input
                    type="text"
                    value={sc.pov_character}
                    onChange={(e) => updateScene(idx, { pov_character: e.target.value })}
                    className="w-full rounded-lg border border-stone-800 bg-stone-950 px-3 py-1.5 text-xs font-medium text-amber-200"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-stone-400">Miejsce i pora dnia</label>
                  <input
                    type="text"
                    value={sc.setting_and_time}
                    onChange={(e) => updateScene(idx, { setting_and_time: e.target.value })}
                    className="w-full rounded-lg border border-stone-800 bg-stone-950 px-3 py-1.5 text-xs text-stone-200"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-stone-400">Postacie obecne w scenie</label>
                  <input
                    type="text"
                    value={sc.characters_present}
                    onChange={(e) => updateScene(idx, { characters_present: e.target.value })}
                    className="w-full rounded-lg border border-stone-800 bg-stone-950 px-3 py-1.5 text-xs text-stone-200"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-stone-400">
                  Szczegółowy przebieg sceny (co się dzieje krok po kroku)
                </label>
                <textarea
                  rows={4}
                  value={sc.synopsis}
                  onChange={(e) => updateScene(idx, { synopsis: e.target.value })}
                  className="w-full rounded-xl border border-stone-800 bg-stone-950 px-3 py-2 text-xs leading-relaxed text-stone-200 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  <label className="mb-1 block text-[11px] text-stone-400">Konflikt i stawka w scenie</label>
                  <textarea
                    rows={2}
                    value={sc.conflict_and_stakes}
                    onChange={(e) => updateScene(idx, { conflict_and_stakes: e.target.value })}
                    className="w-full rounded-xl border border-stone-800 bg-stone-950 px-3 py-1.5 text-xs text-stone-300"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-stone-400">
                    Punkt emocjonalny i zakończenie sceny (hook)
                  </label>
                  <textarea
                    rows={2}
                    value={sc.emotional_beat_and_hook}
                    onChange={(e) => updateScene(idx, { emotional_beat_and_hook: e.target.value })}
                    className="w-full rounded-xl border border-stone-800 bg-stone-950 px-3 py-1.5 text-xs text-stone-300"
                  />
                </div>
              </div>
            </div>
          ))}

          {currentChapter && (
            <button
              type="button"
              onClick={addScene}
              className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-stone-700 bg-stone-900/40 py-3.5 text-sm font-medium text-stone-300 hover:border-amber-500/60 hover:text-amber-300"
            >
              <Plus className="h-4 w-4" />
              Dodaj scenę do Rozdziału {currentChapter.chapter_number}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

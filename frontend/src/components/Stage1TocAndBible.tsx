import React, { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  BookMarked,
  CheckCircle2,
  ListOrdered,
  MapPin,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Users,
} from 'lucide-react';
import type {
  Chapter,
  CharacterCard,
  LocationItem,
  ProjectFull,
  RelationshipItem,
  StoryBible,
} from '../types';

interface Props {
  project: ProjectFull;
  busy: boolean;
  onSaveMetaAndBible: (data: {
    title: string;
    subtitle: string;
    logline: string;
    story_bible: StoryBible;
  }) => Promise<void>;
  onSaveChapters: (chapters: Partial<Chapter>[]) => Promise<void>;
  onReviseAi: (instructions: string, chapterId?: string) => Promise<void>;
  onApproveAndGenerateOutline: () => Promise<void>;
}

const EMPTY_BIBLE: StoryBible = {
  main_conflict_and_arc: '',
  world_and_rules: '',
  style_guide: '',
  characters: [],
  relationships: [],
  locations: [],
};

export const Stage1TocAndBible: React.FC<Props> = ({
  project,
  busy,
  onSaveMetaAndBible,
  onSaveChapters,
  onReviseAi,
  onApproveAndGenerateOutline,
}) => {
  const [subTab, setSubTab] = useState<'toc' | 'bible'>('toc');
  const [title, setTitle] = useState(project.title);
  const [subtitle, setSubtitle] = useState(project.subtitle || '');
  const [logline, setLogline] = useState(project.logline || '');
  const [chapters, setChapters] = useState<Chapter[]>(project.chapters || []);
  const [bible, setBible] = useState<StoryBible>({ ...EMPTY_BIBLE, ...(project.story_bible || {}) });

  const [aiInstructions, setAiInstructions] = useState('');
  const [aiScopeChapterId, setAiScopeChapterId] = useState<string>('');
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setTitle(project.title);
    setSubtitle(project.subtitle || '');
    setLogline(project.logline || '');
    setChapters(project.chapters || []);
    setBible({
      ...EMPTY_BIBLE,
      ...(project.story_bible || {}),
      characters: project.story_bible?.characters || [],
      relationships: project.story_bible?.relationships || [],
      locations: project.story_bible?.locations || [],
    });
    setDirty(false);
  }, [project.updated_at, project.id]);

  const plannedSum = chapters.reduce((acc, c) => acc + Number(c.target_pages || 0), 0);

  const handleSaveAllManual = async () => {
    await onSaveMetaAndBible({ title, subtitle, logline, story_bible: bible });
    await onSaveChapters(chapters);
    setDirty(false);
  };

  const updateChapter = (idx: number, patch: Partial<Chapter>) => {
    setChapters((prev) => prev.map((c, i) => (i === idx ? { ...c, ...patch } : c)));
    setDirty(true);
  };

  const moveChapter = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= chapters.length) return;
    const copy = [...chapters];
    const [item] = copy.splice(idx, 1);
    copy.splice(target, 0, item);
    setChapters(copy.map((c, i) => ({ ...c, chapter_number: i + 1 })));
    setDirty(true);
  };

  const addChapter = () => {
    const nextNum = chapters.length + 1;
    setChapters((prev) => [
      ...prev,
      {
        chapter_number: nextNum,
        title: `Nowy rozdział ${nextNum}`,
        summary: 'Opisz główne wydarzenia tego rozdziału...',
        turning_point: 'Punkt zwrotny rozdziału...',
        target_pages: 12,
        scenes: [],
      },
    ]);
    setDirty(true);
  };

  const removeChapter = (idx: number) => {
    setChapters((prev) => prev.filter((_, i) => i !== idx).map((c, i) => ({ ...c, chapter_number: i + 1 })));
    setDirty(true);
  };

  // Edycja Biblii Powieści
  const updateCharacter = (idx: number, patch: Partial<CharacterCard>) => {
    setBible((b) => ({
      ...b,
      characters: b.characters.map((c, i) => (i === idx ? { ...c, ...patch } : c)),
    }));
    setDirty(true);
  };

  const addCharacter = () => {
    setBible((b) => ({
      ...b,
      characters: [
        ...b.characters,
        {
          name: 'Nowa postać',
          role: 'Drugoplanowa',
          age: '30',
          appearance: '',
          personality: '',
          backstory_and_secret: '',
          motivation_and_goal: '',
          arc: '',
          speech_style: '',
        },
      ],
    }));
    setDirty(true);
  };

  const removeCharacter = (idx: number) => {
    setBible((b) => ({ ...b, characters: b.characters.filter((_, i) => i !== idx) }));
    setDirty(true);
  };

  const addRelationship = () => {
    setBible((b) => ({
      ...b,
      relationships: [...b.relationships, { characters: '', dynamic: '', evolution: '' }],
    }));
    setDirty(true);
  };

  const updateRelationship = (idx: number, patch: Partial<RelationshipItem>) => {
    setBible((b) => ({
      ...b,
      relationships: b.relationships.map((r, i) => (i === idx ? { ...r, ...patch } : r)),
    }));
    setDirty(true);
  };

  const removeRelationship = (idx: number) => {
    setBible((b) => ({ ...b, relationships: b.relationships.filter((_, i) => i !== idx) }));
    setDirty(true);
  };

  const addLocation = () => {
    setBible((b) => ({
      ...b,
      locations: [...b.locations, { name: '', atmosphere_and_details: '', significance: '' }],
    }));
    setDirty(true);
  };

  const updateLocation = (idx: number, patch: Partial<LocationItem>) => {
    setBible((b) => ({
      ...b,
      locations: b.locations.map((l, i) => (i === idx ? { ...l, ...patch } : l)),
    }));
    setDirty(true);
  };

  const removeLocation = (idx: number) => {
    setBible((b) => ({ ...b, locations: b.locations.filter((_, i) => i !== idx) }));
    setDirty(true);
  };

  const handleAiRevise = async () => {
    if (!aiInstructions.trim()) return;
    if (dirty) {
      await handleSaveAllManual();
    }
    await onReviseAi(aiInstructions.trim(), aiScopeChapterId || undefined);
    setAiInstructions('');
  };

  const handleApprove = async () => {
    if (dirty) {
      await handleSaveAllManual();
    }
    await onApproveAndGenerateOutline();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-16">
      {/* Nagłówek tytułu i logline powieści */}
      <div className="rounded-2xl border border-stone-800 bg-stone-900/80 p-6 shadow-xl">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-stone-400">Tytuł powieści</label>
            <input
              type="text"
              value={title}
              onChange={(e) => {
                setTitle(e.target.value);
                setDirty(true);
              }}
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-base font-bold text-stone-100 focus:border-amber-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-stone-400">Podtytuł</label>
            <input
              type="text"
              value={subtitle}
              onChange={(e) => {
                setSubtitle(e.target.value);
                setDirty(true);
              }}
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-200 focus:border-amber-500 focus:outline-none"
            />
          </div>
        </div>
        <div className="mt-3">
          <label className="mb-1 block text-xs font-medium text-stone-400">
            Logline / Główna obietnica fabularna
          </label>
          <textarea
            rows={2}
            value={logline}
            onChange={(e) => {
              setLogline(e.target.value);
              setDirty(true);
            }}
            className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2 text-sm text-stone-200 focus:border-amber-500 focus:outline-none"
          />
        </div>
      </div>

      {/* Panel asystenta korekt AI ("Wdróż uwagi przez AI") */}
      <div className="rounded-2xl border border-amber-500/30 bg-gradient-to-r from-amber-950/30 via-stone-900 to-stone-900 p-5">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-300">
            <Sparkles className="h-4 w-4" />
            Wdróż zmiany i uwagi przez AI (Spis Treści + Biblia Powieści)
          </div>
          <select
            value={aiScopeChapterId}
            onChange={(e) => setAiScopeChapterId(e.target.value)}
            className="rounded-lg border border-stone-700 bg-stone-950 px-3 py-1.5 text-xs text-stone-200"
          >
            <option value="">Zakres: Cały plan powieści i Biblia</option>
            {chapters.map((ch) => (
              <option key={ch.id || ch.chapter_number} value={ch.id || ''}>
                Skup się na Rozdziale {ch.chapter_number}: {ch.title}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row">
          <textarea
            rows={2}
            value={aiInstructions}
            onChange={(e) => setAiInstructions(e.target.value)}
            placeholder="Wpisz swoje uwagi, np. 'Dodaj w środkowych rozdziałach wątek rywalki z przeszłości, zmień imię głównego bohatera na Aleksander i wydłuż finał o dwa rozdziały'..."
            className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
          />
          <button
            type="button"
            disabled={busy || !aiInstructions.trim()}
            onClick={handleAiRevise}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-amber-500 px-5 py-2.5 text-sm font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            Przebuduj przez AI
          </button>
        </div>
      </div>

      {/* Przełącznik zakładek Spis Treści / Biblia Powieści + Pasek zapisu i akceptacji */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="inline-flex rounded-xl border border-stone-800 bg-stone-900 p-1">
          <button
            type="button"
            onClick={() => setSubTab('toc')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
              subTab === 'toc' ? 'bg-amber-500 text-stone-950 font-semibold' : 'text-stone-300 hover:text-stone-100'
            }`}
          >
            <ListOrdered className="h-4 w-4" />
            Spis Treści ({chapters.length} rozdz. • {plannedSum.toFixed(0)} / {project.target_pages} str.)
          </button>
          <button
            type="button"
            onClick={() => setSubTab('bible')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
              subTab === 'bible' ? 'bg-amber-500 text-stone-950 font-semibold' : 'text-stone-300 hover:text-stone-100'
            }`}
          >
            <BookMarked className="h-4 w-4" />
            Biblia Powieści ({bible.characters.length} postaci, {bible.locations.length} lokacji)
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={handleSaveAllManual}
            className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
              dirty
                ? 'border-amber-500 bg-amber-500/15 text-amber-300 hover:bg-amber-500/25'
                : 'border-stone-700 bg-stone-800 text-stone-200 hover:bg-stone-700'
            }`}
          >
            <Save className="h-4 w-4" />
            {dirty ? 'Zapisz ręczne zmiany *' : 'Zapisano zmiany'}
          </button>

          <button
            type="button"
            disabled={busy || chapters.length === 0}
            onClick={handleApprove}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 px-5 py-2.5 text-sm font-bold text-stone-950 shadow-lg shadow-emerald-500/20 hover:from-emerald-400 hover:to-teal-400 disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            Zaakceptuj Spis Treści i wygeneruj Konspekt Scen
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* WIDOK A: SPIS TREŚCI */}
      {subTab === 'toc' && (
        <div className="space-y-4">
          {chapters.map((ch, idx) => (
            <div
              key={ch.id || idx}
              className="rounded-2xl border border-stone-800 bg-stone-900/75 p-5 transition hover:border-stone-700"
            >
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-1 items-center gap-3">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-amber-500/15 text-sm font-bold text-amber-300">
                    {idx + 1}
                  </span>
                  <input
                    type="text"
                    value={ch.title}
                    onChange={(e) => updateChapter(idx, { title: e.target.value })}
                    placeholder="Tytuł rozdziału"
                    className="flex-1 rounded-lg border border-stone-700 bg-stone-950 px-3 py-1.5 text-sm font-semibold text-stone-100 focus:border-amber-500 focus:outline-none"
                  />
                </div>

                <div className="flex items-center gap-2">
                  <div className="flex items-center gap-1.5 rounded-lg border border-stone-700 bg-stone-950 px-2.5 py-1">
                    <span className="text-xs text-stone-400">Stron:</span>
                    <input
                      type="number"
                      step={0.5}
                      min={2}
                      max={40}
                      value={ch.target_pages}
                      onChange={(e) => updateChapter(idx, { target_pages: Number(e.target.value) })}
                      className="w-14 bg-transparent text-center text-xs font-bold text-amber-300 focus:outline-none"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => moveChapter(idx, -1)}
                    disabled={idx === 0}
                    className="rounded-lg border border-stone-800 p-1.5 text-stone-400 hover:bg-stone-800 hover:text-stone-200 disabled:opacity-30"
                    title="Przesuń rozdział wyżej"
                  >
                    <ArrowUp className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => moveChapter(idx, 1)}
                    disabled={idx === chapters.length - 1}
                    className="rounded-lg border border-stone-800 p-1.5 text-stone-400 hover:bg-stone-800 hover:text-stone-200 disabled:opacity-30"
                    title="Przesuń rozdział niżej"
                  >
                    <ArrowDown className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => removeChapter(idx)}
                    className="rounded-lg border border-stone-800 p-1.5 text-stone-400 hover:border-red-900 hover:bg-red-950/40 hover:text-red-400"
                    title="Usuń rozdział"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-3">
                <div className="md:col-span-2">
                  <label className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-stone-400">
                    Zarys wydarzeń w rozdziale
                  </label>
                  <textarea
                    rows={3}
                    value={ch.summary}
                    onChange={(e) => updateChapter(idx, { summary: e.target.value })}
                    className="w-full rounded-xl border border-stone-800 bg-stone-950 px-3 py-2 text-xs leading-relaxed text-stone-200 focus:border-amber-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-stone-400">
                    Punkt zwrotny / Haczyk końca rozdziału
                  </label>
                  <textarea
                    rows={3}
                    value={ch.turning_point}
                    onChange={(e) => updateChapter(idx, { turning_point: e.target.value })}
                    className="w-full rounded-xl border border-stone-800 bg-stone-950 px-3 py-2 text-xs leading-relaxed text-stone-200 focus:border-amber-500 focus:outline-none"
                  />
                </div>
              </div>
            </div>
          ))}

          <button
            type="button"
            onClick={addChapter}
            className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-stone-700 bg-stone-900/40 py-4 text-sm font-medium text-stone-300 hover:border-amber-500/60 hover:text-amber-300"
          >
            <Plus className="h-4 w-4" />
            Dodaj nowy rozdział na końcu spisu treści
          </button>
        </div>
      )}

      {/* WIDOK B: BIBLIA POWIEŚCI */}
      {subTab === 'bible' && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-stone-800 bg-stone-900/80 p-5 space-y-4">
            <h3 className="text-base font-semibold text-stone-100">Główna oś fabularna, świat i wytyczne stylu</h3>
            <div>
              <label className="mb-1 block text-xs text-stone-400">Główny konflikt i łuk dramaturgiczny powieści</label>
              <textarea
                rows={3}
                value={bible.main_conflict_and_arc}
                onChange={(e) => {
                  setBible((b) => ({ ...b, main_conflict_and_arc: e.target.value }));
                  setDirty(true);
                }}
                className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2 text-xs leading-relaxed text-stone-200"
              />
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-stone-400">Świat przedstawiony, realia i zasady</label>
                <textarea
                  rows={3}
                  value={bible.world_and_rules}
                  onChange={(e) => {
                    setBible((b) => ({ ...b, world_and_rules: e.target.value }));
                    setDirty(true);
                  }}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2 text-xs leading-relaxed text-stone-200"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-stone-400">Wytyczne tonu i stylu narracji</label>
                <textarea
                  rows={3}
                  value={bible.style_guide}
                  onChange={(e) => {
                    setBible((b) => ({ ...b, style_guide: e.target.value }));
                    setDirty(true);
                  }}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2 text-xs leading-relaxed text-stone-200"
                />
              </div>
            </div>
          </div>

          {/* Karty Postaci */}
          <div className="rounded-2xl border border-stone-800 bg-stone-900/80 p-5">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Users className="h-5 w-5 text-amber-400" />
                <h3 className="text-base font-semibold text-stone-100">Karty Postaci ({bible.characters.length})</h3>
              </div>
              <button
                type="button"
                onClick={addCharacter}
                className="inline-flex items-center gap-1.5 rounded-lg border border-stone-700 bg-stone-800 px-3 py-1.5 text-xs font-medium text-stone-200 hover:bg-stone-700"
              >
                <Plus className="h-3.5 w-3.5" />
                Dodaj postać
              </button>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              {bible.characters.map((ch, idx) => (
                <div key={idx} className="rounded-xl border border-stone-800 bg-stone-950/70 p-4 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <input
                      type="text"
                      value={ch.name}
                      onChange={(e) => updateCharacter(idx, { name: e.target.value })}
                      placeholder="Imię i nazwisko"
                      className="flex-1 rounded-lg border border-stone-700 bg-stone-900 px-2.5 py-1.5 text-sm font-bold text-amber-300"
                    />
                    <input
                      type="text"
                      value={ch.role}
                      onChange={(e) => updateCharacter(idx, { role: e.target.value })}
                      placeholder="Rola"
                      className="w-36 rounded-lg border border-stone-700 bg-stone-900 px-2.5 py-1.5 text-xs text-stone-300"
                    />
                    <input
                      type="text"
                      value={ch.age}
                      onChange={(e) => updateCharacter(idx, { age: e.target.value })}
                      placeholder="Wiek"
                      className="w-16 rounded-lg border border-stone-700 bg-stone-900 px-2 py-1.5 text-center text-xs text-stone-300"
                    />
                    <button
                      type="button"
                      onClick={() => removeCharacter(idx)}
                      className="p-1 text-stone-500 hover:text-red-400"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  {(
                    [
                      ['appearance', 'Wygląd i cechy szczególne'],
                      ['personality', 'Charakter, zalety i wady'],
                      ['backstory_and_secret', 'Przeszłość i sekret'],
                      ['motivation_and_goal', 'Motywacja i cel'],
                      ['arc', 'Łuk przemiany w powieści'],
                      ['speech_style', 'Sposób mówienia w dialogach'],
                    ] as const
                  ).map(([field, label]) => (
                    <div key={field}>
                      <label className="block text-[11px] text-stone-400">{label}</label>
                      <textarea
                        rows={2}
                        value={ch[field]}
                        onChange={(e) => updateCharacter(idx, { [field]: e.target.value })}
                        className="mt-0.5 w-full rounded-lg border border-stone-800 bg-stone-900 px-2.5 py-1.5 text-xs text-stone-200"
                      />
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>

          {/* Relacje i Lokacje */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-stone-800 bg-stone-900/80 p-5">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-stone-100">Relacje między bohaterami</h3>
                <button
                  type="button"
                  onClick={addRelationship}
                  className="inline-flex items-center gap-1 rounded-lg border border-stone-700 bg-stone-800 px-2.5 py-1 text-xs text-stone-200"
                >
                  <Plus className="h-3.5 w-3.5" /> Dodaj
                </button>
              </div>
              <div className="space-y-3">
                {bible.relationships.map((r, idx) => (
                  <div key={idx} className="rounded-xl border border-stone-800 bg-stone-950 p-3 space-y-2">
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={r.characters}
                        onChange={(e) => updateRelationship(idx, { characters: e.target.value })}
                        placeholder="Postacie, np. Anna i Wiktor"
                        className="flex-1 rounded-lg border border-stone-700 bg-stone-900 px-2.5 py-1 text-xs font-semibold text-stone-200"
                      />
                      <button
                        type="button"
                        onClick={() => removeRelationship(idx)}
                        className="text-stone-500 hover:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <textarea
                      rows={2}
                      value={r.dynamic}
                      onChange={(e) => updateRelationship(idx, { dynamic: e.target.value })}
                      placeholder="Dynamika relacji i źródło napięcia"
                      className="w-full rounded-lg border border-stone-800 bg-stone-900 px-2.5 py-1 text-xs text-stone-300"
                    />
                    <textarea
                      rows={2}
                      value={r.evolution}
                      onChange={(e) => updateRelationship(idx, { evolution: e.target.value })}
                      placeholder="Jak relacja zmienia się w trakcie powieści"
                      className="w-full rounded-lg border border-stone-800 bg-stone-900 px-2.5 py-1 text-xs text-stone-300"
                    />
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-stone-800 bg-stone-900/80 p-5">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <MapPin className="h-4 w-4 text-amber-400" />
                  <h3 className="text-sm font-semibold text-stone-100">Kluczowe lokacje</h3>
                </div>
                <button
                  type="button"
                  onClick={addLocation}
                  className="inline-flex items-center gap-1 rounded-lg border border-stone-700 bg-stone-800 px-2.5 py-1 text-xs text-stone-200"
                >
                  <Plus className="h-3.5 w-3.5" /> Dodaj
                </button>
              </div>
              <div className="space-y-3">
                {bible.locations.map((loc, idx) => (
                  <div key={idx} className="rounded-xl border border-stone-800 bg-stone-950 p-3 space-y-2">
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={loc.name}
                        onChange={(e) => updateLocation(idx, { name: e.target.value })}
                        placeholder="Nazwa miejsca"
                        className="flex-1 rounded-lg border border-stone-700 bg-stone-900 px-2.5 py-1 text-xs font-semibold text-stone-200"
                      />
                      <button
                        type="button"
                        onClick={() => removeLocation(idx)}
                        className="text-stone-500 hover:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <textarea
                      rows={2}
                      value={loc.atmosphere_and_details}
                      onChange={(e) => updateLocation(idx, { atmosphere_and_details: e.target.value })}
                      placeholder="Atmosfera, wygląd, detale zmysłowe"
                      className="w-full rounded-lg border border-stone-800 bg-stone-900 px-2.5 py-1 text-xs text-stone-300"
                    />
                    <input
                      type="text"
                      value={loc.significance}
                      onChange={(e) => updateLocation(idx, { significance: e.target.value })}
                      placeholder="Znaczenie dla fabuły"
                      className="w-full rounded-lg border border-stone-800 bg-stone-900 px-2.5 py-1 text-xs text-stone-300"
                    />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

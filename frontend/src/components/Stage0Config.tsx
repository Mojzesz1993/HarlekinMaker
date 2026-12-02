import React, { useEffect, useState } from 'react';
import {
  BookOpen,
  Flame,
  Globe,
  Plus,
  Save,
  Sliders,
  Sparkles,
  Trash2,
  Wand2,
} from 'lucide-react';
import type { CustomSlider, MetaResponse, ProjectFull, StoryParameters } from '../types';

interface Props {
  meta: MetaResponse;
  project: ProjectFull | null; // null = tworzenie nowego projektu
  busy: boolean;
  onCreateAndGenerateToc: (data: {
    title: string;
    topic: string;
    target_language: string;
    outline_in_polish: boolean;
    target_pages: number;
    parameters: StoryParameters;
  }) => Promise<void>;
  onUpdateConfig: (data: {
    title: string;
    topic: string;
    target_language: string;
    outline_in_polish: boolean;
    target_pages: number;
    parameters: StoryParameters;
  }) => Promise<void>;
  onRegenerateToc?: () => Promise<void>;
}

const DEFAULT_PARAMS: StoryParameters = {
  genre: 'Romans współczesny',
  romance: 10,
  spice: 6,
  adventure: 4,
  mystery: 4,
  darkness: 3,
  humor: 5,
  pacing: 5,
  dialogue_ratio: 6,
  climate: 'Zmysłowy, emocjonalny, pełen napięcia między bohaterami i malowniczych detali codzienności',
  pov: 'dual_pov_1st',
  tense: 'past',
  style: 'Płynny, emocjonalny, bogaty w podteksty w dialogach i zmysłowe obserwacje',
  ending_type: 'hea',
  tropes: ['Silne przyciąganie', 'Tajemnica z przeszłości'],
  custom_sliders: [],
  additional_notes: '',
};

const SLIDER_DEFS: {
  key: keyof Pick<
    StoryParameters,
    'romance' | 'spice' | 'adventure' | 'mystery' | 'darkness' | 'humor' | 'pacing' | 'dialogue_ratio'
  >;
  label: string;
  lowLabel: string;
  highLabel: string;
  accent: string;
}[] = [
  {
    key: 'romance',
    label: 'Romantyczność (wątek miłosny)',
    lowLabel: 'Brak / tło',
    highLabel: 'Oś całej powieści',
    accent: 'accent-rose-500',
  },
  {
    key: 'spice',
    label: 'Pikantność / Erotyzm (Spice)',
    lowLabel: 'Subtelnie (0)',
    highLabel: 'Gorąco / odważnie (10)',
    accent: 'accent-orange-500',
  },
  {
    key: 'adventure',
    label: 'Przygodowość i akcja',
    lowLabel: 'Kameralnie',
    highLabel: 'Wyprawy i pościgi',
    accent: 'accent-amber-500',
  },
  {
    key: 'mystery',
    label: 'Tajemnica i intryga',
    lowLabel: 'Przejrzysta fabuła',
    highLabel: 'Gęsta sieć sekretów',
    accent: 'accent-purple-500',
  },
  {
    key: 'darkness',
    label: 'Mroczność i dramatyzm',
    lowLabel: 'Ciepło i bezpiecznie',
    highLabel: 'Mrocznie i brutalnie',
    accent: 'accent-red-500',
  },
  {
    key: 'humor',
    label: 'Humor i lekkość',
    lowLabel: 'Całkowita powaga',
    highLabel: 'Błyskotliwy dowcip',
    accent: 'accent-emerald-500',
  },
  {
    key: 'pacing',
    label: 'Tempo fabuły',
    lowLabel: 'Powolny slow-burn',
    highLabel: 'Błyskawiczny thriller',
    accent: 'accent-cyan-500',
  },
  {
    key: 'dialogue_ratio',
    label: 'Balans: Opisy vs Dialogi',
    lowLabel: 'Bogate opisy',
    highLabel: 'Dominacja dialogów',
    accent: 'accent-indigo-500',
  },
];

export const Stage0Config: React.FC<Props> = ({
  meta,
  project,
  busy,
  onCreateAndGenerateToc,
  onUpdateConfig,
  onRegenerateToc,
}) => {
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [targetLanguage, setTargetLanguage] = useState('Polski');
  const [customLanguage, setCustomLanguage] = useState('');
  const [outlineInPolish, setOutlineInPolish] = useState(false);
  const [targetPages, setTargetPages] = useState(320);
  const [params, setParams] = useState<StoryParameters>(DEFAULT_PARAMS);

  const [newTrope, setNewTrope] = useState('');
  const [newSliderName, setNewSliderName] = useState('');
  const [newSliderVal, setNewSliderVal] = useState(7);

  useEffect(() => {
    if (project) {
      setTitle(project.title === 'Nowa powieść (bez tytułu)' ? '' : project.title);
      setTopic(project.topic);
      const knownLang = meta.languages.some((l) => l.label === project.target_language);
      if (knownLang) {
        setTargetLanguage(project.target_language);
        setCustomLanguage('');
      } else {
        setTargetLanguage('__custom__');
        setCustomLanguage(project.target_language);
      }
      setOutlineInPolish(project.outline_in_polish);
      setTargetPages(project.target_pages);
      setParams({
        ...DEFAULT_PARAMS,
        ...project.parameters,
        tropes: project.parameters?.tropes || [],
        custom_sliders: project.parameters?.custom_sliders || [],
      });
    } else {
      setTitle('');
      setTopic('');
      setTargetLanguage('Polski');
      setCustomLanguage('');
      setOutlineInPolish(false);
      setTargetPages(320);
      setParams(DEFAULT_PARAMS);
    }
  }, [project?.id]);

  const effectiveLang = targetLanguage === '__custom__' ? customLanguage.trim() || 'Polski' : targetLanguage;
  const isForeignLang = !effectiveLang.toLowerCase().startsWith('pol');
  const estimatedChars = targetPages * meta.chars_per_page;
  const estimatedWords = Math.round(estimatedChars / 6.5);
  const estimatedChapters = Math.max(20, Math.min(46, Math.round(targetPages / 13.5)));

  const applyPreset = (presetId: string) => {
    const preset = meta.genre_presets.find((g) => g.id === presetId);
    if (!preset) return;
    setParams((prev) => ({
      ...prev,
      ...preset.parameters,
      tropes: preset.parameters.tropes ? [...preset.parameters.tropes] : prev.tropes,
    }));
  };

  const addTrope = () => {
    const t = newTrope.trim();
    if (!t || params.tropes.includes(t)) return;
    setParams((p) => ({ ...p, tropes: [...p.tropes, t] }));
    setNewTrope('');
  };

  const removeTrope = (t: string) => {
    setParams((p) => ({ ...p, tropes: p.tropes.filter((x) => x !== t) }));
  };

  const addCustomSlider = () => {
    const name = newSliderName.trim();
    if (!name) return;
    const item: CustomSlider = { name, value: newSliderVal };
    setParams((p) => ({ ...p, custom_sliders: [...p.custom_sliders, item] }));
    setNewSliderName('');
    setNewSliderVal(7);
  };

  const updateCustomSlider = (idx: number, value: number) => {
    setParams((p) => ({
      ...p,
      custom_sliders: p.custom_sliders.map((cs, i) => (i === idx ? { ...cs, value } : cs)),
    }));
  };

  const removeCustomSlider = (idx: number) => {
    setParams((p) => ({
      ...p,
      custom_sliders: p.custom_sliders.filter((_, i) => i !== idx),
    }));
  };

  const buildPayload = () => ({
    title: title.trim(),
    topic: topic.trim(),
    target_language: effectiveLang,
    outline_in_polish: isForeignLang ? outlineInPolish : false,
    target_pages: Math.min(600, Math.max(250, targetPages)),
    parameters: params,
  });

  const handlePrimarySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    if (!project) {
      await onCreateAndGenerateToc(buildPayload());
    } else {
      await onUpdateConfig(buildPayload());
    }
  };

  return (
    <form onSubmit={handlePrimarySubmit} className="mx-auto max-w-5xl space-y-8 pb-16">
      {/* Sekcja 1: Temat, Objętość i Język */}
      <section className="rounded-2xl border border-stone-800 bg-stone-900/80 p-6 shadow-xl">
        <div className="mb-5 flex items-center gap-2.5">
          <BookOpen className="h-5 w-5 text-amber-400" />
          <h2 className="text-lg font-semibold text-stone-100">
            1. Pomysł na powieść, objętość i język docelowy
          </h2>
        </div>

        <div className="space-y-5">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-stone-300">
              Temat, zarys fabuły lub punkt wyjścia historii <span className="text-rose-400">*</span>
            </label>
            <textarea
              required
              rows={4}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Np. Młoda konserwatorka zabytków z Warszawy wyjeżdża na sycylijską wyspę, by odrestaurować renesansowe freski w posiadłości zgorzkniałego arystokraty skrywającego tajemnicę zaginięcia swojej pierwszej żony..."
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-4 py-3 text-sm leading-relaxed text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-medium text-stone-300">
                Roboczy tytuł powieści (opcjonalnie — AI zaproponuje własny, jeśli zostawisz puste)
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Np. Cienie sycylijskiego lata"
                className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-sm font-medium text-stone-300">
                <Globe className="h-4 w-4 text-amber-400" />
                Język docelowy powieści
              </label>
              <div className="flex gap-2">
                <select
                  value={targetLanguage}
                  onChange={(e) => setTargetLanguage(e.target.value)}
                  className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
                >
                  {meta.languages.map((l) => (
                    <option key={l.code} value={l.label}>
                      {l.label}
                    </option>
                  ))}
                  <option value="__custom__">Inny język (wpisz ręcznie)...</option>
                </select>
                {targetLanguage === '__custom__' && (
                  <input
                    type="text"
                    value={customLanguage}
                    onChange={(e) => setCustomLanguage(e.target.value)}
                    placeholder="Np. Szwedzki (Svenska)"
                    className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
                  />
                )}
              </div>

              {isForeignLang && (
                <label className="mt-2.5 flex cursor-pointer items-center gap-2 text-xs text-stone-300">
                  <input
                    type="checkbox"
                    checked={outlineInPolish}
                    onChange={(e) => setOutlineInPolish(e.target.checked)}
                    className="h-4 w-4 rounded border-stone-600 bg-stone-900 text-amber-500"
                  />
                  Konspekt roboczy i opisy Biblii Powieści generuj po polsku (finalna powieść w języku: {effectiveLang})
                </label>
              )}
            </div>
          </div>

          {/* Suwak objętości 250 - 600 stron maszynopisu */}
          <div className="rounded-xl border border-stone-800 bg-stone-950/70 p-4">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <label className="text-sm font-semibold text-stone-200">
                Docelowa objętość powieści (250–600 stron maszynopisu)
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={250}
                  max={600}
                  step={10}
                  value={targetPages}
                  onChange={(e) => setTargetPages(Number(e.target.value))}
                  className="w-24 rounded-lg border border-amber-500/50 bg-stone-900 px-2.5 py-1 text-center text-sm font-bold text-amber-300"
                />
                <span className="text-xs font-medium text-stone-400">stron (1 str. = 1800 zn.)</span>
              </div>
            </div>
            <input
              type="range"
              min={250}
              max={600}
              step={10}
              value={targetPages}
              onChange={(e) => setTargetPages(Number(e.target.value))}
              className="w-full cursor-pointer accent-amber-500"
            />
            <div className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-stone-400">
              <span>250 str. (klasyczny Harlekin / zwarta powieść)</span>
              <span className="text-amber-300/90">
                ≈ {(estimatedChars / 1000).toFixed(0)} tys. znaków ze spacjami • ≈ {(estimatedWords / 1000).toFixed(0)} tys. słów • ok. {estimatedChapters} rozdziałów
              </span>
              <span>600 str. (rozbudowana epicka powieść)</span>
            </div>
          </div>
        </div>
      </section>

      {/* Sekcja 2: Presety gatunkowe */}
      <section className="rounded-2xl border border-stone-800 bg-stone-900/80 p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-5 w-5 text-rose-400" />
            <h2 className="text-lg font-semibold text-stone-100">2. Presety gatunkowe (szybki punkt wyjścia)</h2>
          </div>
          <span className="text-xs text-stone-400">Kliknij preset, a następnie dowolnie dostrój suwaki poniżej</span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {meta.genre_presets.map((preset) => {
            const active = params.genre === preset.parameters.genre;
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => applyPreset(preset.id)}
                className={`flex flex-col items-start rounded-xl border p-3.5 text-left transition ${
                  active
                    ? 'border-amber-500 bg-amber-500/10 shadow-md shadow-amber-500/5'
                    : 'border-stone-800 bg-stone-950/60 hover:border-stone-700 hover:bg-stone-900'
                }`}
              >
                <span className="text-sm font-semibold text-stone-100">{preset.name}</span>
                <span className="mt-1 text-xs leading-snug text-stone-400">{preset.description}</span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Sekcja 3: Suwaki natężenia 0-10 */}
      <section className="rounded-2xl border border-stone-800 bg-stone-900/80 p-6 shadow-xl">
        <div className="mb-5 flex items-center gap-2.5">
          <Sliders className="h-5 w-5 text-amber-400" />
          <h2 className="text-lg font-semibold text-stone-100">3. Suwaki parametrów historii (0–10)</h2>
        </div>

        <div className="grid gap-5 md:grid-cols-2">
          {SLIDER_DEFS.map((s) => {
            const val = params[s.key];
            return (
              <div key={s.key} className="rounded-xl border border-stone-800/80 bg-stone-950/60 p-4">
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-sm font-medium text-stone-200">{s.label}</span>
                  <span className="rounded-md bg-stone-800 px-2 py-0.5 text-xs font-bold text-amber-300">
                    {val} / 10
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={10}
                  step={1}
                  value={val}
                  onChange={(e) => setParams((p) => ({ ...p, [s.key]: Number(e.target.value) }))}
                  className={`w-full cursor-pointer ${s.accent}`}
                />
                <div className="mt-1 flex justify-between text-[11px] text-stone-500">
                  <span>{s.lowLabel}</span>
                  <span>{s.highLabel}</span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Własne suwaki użytkownika */}
        <div className="mt-6 rounded-xl border border-stone-800 bg-stone-950/40 p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-stone-400">
              Własne dodatkowe parametry (opcjonalnie)
            </span>
          </div>

          {params.custom_sliders.length > 0 && (
            <div className="mb-4 grid gap-3 md:grid-cols-2">
              {params.custom_sliders.map((cs, idx) => (
                <div key={idx} className="rounded-lg border border-stone-800 bg-stone-900 p-3">
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-sm font-medium text-stone-200">{cs.name}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-amber-300">{cs.value}/10</span>
                      <button
                        type="button"
                        onClick={() => removeCustomSlider(idx)}
                        className="text-stone-500 hover:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={10}
                    value={cs.value}
                    onChange={(e) => updateCustomSlider(idx, Number(e.target.value))}
                    className="w-full cursor-pointer accent-amber-500"
                  />
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              value={newSliderName}
              onChange={(e) => setNewSliderName(e.target.value)}
              placeholder="Nazwa własnego parametru, np. Nostalgia, Elementy nadprzyrodzone, Erotyczne napięcie slow-burn..."
              className="min-w-[240px] flex-1 rounded-lg border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
            />
            <div className="flex items-center gap-2 rounded-lg border border-stone-700 bg-stone-950 px-3 py-1.5">
              <span className="text-xs text-stone-400">Siła:</span>
              <input
                type="number"
                min={0}
                max={10}
                value={newSliderVal}
                onChange={(e) => setNewSliderVal(Number(e.target.value))}
                className="w-12 bg-transparent text-center text-xs font-bold text-amber-300 focus:outline-none"
              />
            </div>
            <button
              type="button"
              onClick={addCustomSlider}
              className="inline-flex items-center gap-1.5 rounded-lg border border-stone-700 bg-stone-800 px-3.5 py-2 text-xs font-medium text-stone-200 hover:bg-stone-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Dodaj suwak
            </button>
          </div>
        </div>
      </section>

      {/* Sekcja 4: Klimat, Narracja, Styl i Motywy */}
      <section className="rounded-2xl border border-stone-800 bg-stone-900/80 p-6 shadow-xl">
        <div className="mb-5 flex items-center gap-2.5">
          <Flame className="h-5 w-5 text-amber-400" />
          <h2 className="text-lg font-semibold text-stone-100">4. Klimat, narracja (POV), styl i motywy</h2>
        </div>

        <div className="grid gap-5 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-stone-300">Gatunek / Podgatunek</label>
            <input
              type="text"
              value={params.genre}
              onChange={(e) => setParams((p) => ({ ...p, genre: e.target.value }))}
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-stone-300">Typ zakończenia</label>
            <select
              value={params.ending_type}
              onChange={(e) => setParams((p) => ({ ...p, ending_type: e.target.value }))}
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
            >
              {meta.ending_options.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-stone-300">Perspektywa narracji (POV)</label>
            <select
              value={params.pov}
              onChange={(e) => setParams((p) => ({ ...p, pov: e.target.value }))}
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
            >
              {meta.pov_options.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-stone-300">Czas narracji</label>
            <select
              value={params.tense}
              onChange={(e) => setParams((p) => ({ ...p, tense: e.target.value }))}
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
            >
              {meta.tense_options.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-stone-300">Klimat i atmosfera świata</label>
            <input
              type="text"
              value={params.climate}
              onChange={(e) => setParams((p) => ({ ...p, climate: e.target.value }))}
              placeholder="Np. Duszne upalne lato nad morzem, zapach jaśminu i starego wina..."
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-stone-300">Styl literacki języka</label>
            <input
              type="text"
              value={params.style}
              onChange={(e) => setParams((p) => ({ ...p, style: e.target.value }))}
              placeholder="Np. Zmysłowy, współczesny, z ciętymi ripostami w dialogach"
              className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Motywy (Tropes) */}
        <div className="mt-5">
          <label className="mb-1.5 block text-xs font-medium text-stone-300">
            Motywy fabularne (Tropes)
          </label>
          <div className="mb-2.5 flex flex-wrap gap-2">
            {params.tropes.map((t) => (
              <span
                key={t}
                className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-200"
              >
                {t}
                <button
                  type="button"
                  onClick={() => removeTrope(t)}
                  className="text-amber-400/70 hover:text-amber-200"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={newTrope}
              onChange={(e) => setNewTrope(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addTrope();
                }
              }}
              placeholder="Dodaj motyw, np. Enemies to lovers, Fake dating, Małe miasteczko, Różnica wieku..."
              className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2 text-xs text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
            />
            <button
              type="button"
              onClick={addTrope}
              className="rounded-xl border border-stone-700 bg-stone-800 px-4 py-2 text-xs font-medium text-stone-200 hover:bg-stone-700"
            >
              Dodaj motyw
            </button>
          </div>
        </div>

        <div className="mt-5">
          <label className="mb-1.5 block text-xs font-medium text-stone-300">
            Dodatkowe wytyczne autorskie (czego unikać, konkretne życzenia co do bohaterów lub scen)
          </label>
          <textarea
            rows={3}
            value={params.additional_notes}
            onChange={(e) => setParams((p) => ({ ...p, additional_notes: e.target.value }))}
            placeholder="Np. Nie chcę zdrady między głównymi bohaterami; bohater ma mieć psa rasy owczarek; w połowie książki ma być scena burzy na jachcie..."
            className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-sm text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
          />
        </div>
      </section>

      {/* Pasek akcji */}
      <div className="flex flex-wrap items-center justify-end gap-3">
        {!project ? (
          <button
            type="submit"
            disabled={busy || !topic.trim()}
            className="inline-flex items-center gap-2.5 rounded-2xl bg-gradient-to-r from-amber-500 to-rose-500 px-7 py-3.5 text-sm font-bold text-stone-950 shadow-lg shadow-amber-500/20 hover:from-amber-400 hover:to-rose-400 disabled:opacity-50"
          >
            <Wand2 className="h-5 w-5" />
            Utwórz projekt i zaproponuj Spis Treści + Biblię Powieści
          </button>
        ) : (
          <>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl border border-stone-700 bg-stone-800 px-5 py-3 text-sm font-semibold text-stone-100 hover:bg-stone-700 disabled:opacity-50"
            >
              <Save className="h-4 w-4 text-amber-400" />
              Zapisz parametry projektu
            </button>
            {onRegenerateToc && (
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  await onUpdateConfig(buildPayload());
                  await onRegenerateToc();
                }}
                className="inline-flex items-center gap-2 rounded-xl bg-amber-500 px-6 py-3 text-sm font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
              >
                <Wand2 className="h-4 w-4" />
                {project.chapters.length > 0
                  ? 'Wygeneruj ponownie Spis Treści od zera'
                  : 'Wygeneruj Spis Treści i Biblię Powieści'}
              </button>
            )}
          </>
        )}
      </div>
    </form>
  );
};

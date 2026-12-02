import React, { useRef } from 'react';
import { BookOpen, Feather, Plus, Trash2, Upload } from 'lucide-react';
import { api } from '../api';
import type { ProjectStage, ProjectSummary } from '../types';

interface Props {
  projects: ProjectSummary[];
  onSelectProject: (id: string) => void;
  onCreateNew: () => void;
  onDeleteProject: (id: string) => void;
  onImportJson: (payload: unknown) => Promise<void>;
}

const STAGE_LABELS: Record<ProjectStage, { label: string; color: string }> = {
  config: { label: 'Konfiguracja parametrów', color: 'bg-stone-800 text-stone-300' },
  toc_draft: { label: 'Etap 1: Spis treści (szkic)', color: 'bg-amber-500/20 text-amber-300' },
  toc_approved: { label: 'Etap 1: Spis zaakceptowany', color: 'bg-amber-500/20 text-amber-200' },
  outline_draft: { label: 'Etap 2: Konspekt scen (szkic)', color: 'bg-purple-500/20 text-purple-300' },
  outline_approved: { label: 'Etap 2: Konspekt zaakceptowany', color: 'bg-indigo-500/20 text-indigo-300' },
  writing: { label: 'Etap 3: W trakcie pisania', color: 'bg-rose-500/20 text-rose-300' },
  completed: { label: 'Powieść ukończona', color: 'bg-emerald-500/20 text-emerald-300' },
};

export const ProjectLibrary: React.FC<Props> = ({
  projects,
  onSelectProject,
  onCreateNew,
  onDeleteProject,
  onImportJson,
}) => {
  const fileRef = useRef<HTMLInputElement | null>(null);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      await onImportJson(parsed);
    } catch {
      alert('Nieprawidłowy plik JSON kopii zapasowej projektu.');
    } finally {
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-16">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-800 bg-gradient-to-br from-stone-900 via-stone-900 to-amber-950/25 p-6 shadow-xl">
        <div>
          <h1 className="text-2xl font-bold text-stone-100">Twoja Biblioteka Powieści</h1>
          <p className="mt-1 text-sm text-stone-400">
            Ustrukturyzowane tworzenie pełnowymiarowych powieści (250–600 stron maszynopisu): Parametry → Spis Treści i Biblia → Szczegółowy Konspekt → Spójna Proza.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <input
            ref={fileRef}
            type="file"
            accept=".json,application/json"
            onChange={handleFileChange}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-xl border border-stone-700 bg-stone-800 px-4 py-2.5 text-xs font-semibold text-stone-200 hover:bg-stone-700"
          >
            <Upload className="h-4 w-4 text-amber-400" />
            Importuj JSON
          </button>

          <button
            type="button"
            onClick={onCreateNew}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-rose-500 px-5 py-2.5 text-sm font-bold text-stone-950 shadow-lg shadow-amber-500/20 hover:from-amber-400 hover:to-rose-400"
          >
            <Plus className="h-4 w-4" />
            Nowa powieść
          </button>
        </div>
      </div>

      {projects.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-stone-800 bg-stone-900/50 py-20 text-center space-y-4">
          <Feather className="mx-auto h-12 w-12 text-amber-400/70" />
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-stone-200">Brak zapisanych powieści</h2>
            <p className="text-sm text-stone-400">
              Rozpocznij swój pierwszy projekt, ustaw suwaki romantyczności, przygodowości i klimatu, a Gemini zbuduje z Tobą kompletną książkę.
            </p>
          </div>
          <button
            type="button"
            onClick={onCreateNew}
            className="inline-flex items-center gap-2 rounded-xl bg-amber-500 px-6 py-3 text-sm font-bold text-stone-950 hover:bg-amber-400"
          >
            <Plus className="h-4 w-4" />
            Rozpocznij pierwszą powieść
          </button>
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {projects.map((p) => {
            const badge = STAGE_LABELS[p.stage] || STAGE_LABELS.config;
            const pct = Math.min(100, Math.round((p.written_pages / Math.max(1, p.target_pages)) * 100));
            return (
              <div
                key={p.id}
                onClick={() => onSelectProject(p.id)}
                className="group flex cursor-pointer flex-col justify-between rounded-2xl border border-stone-800 bg-stone-900/80 p-5 transition hover:border-amber-500/60 hover:bg-stone-900"
              >
                <div>
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${badge.color}`}>
                      {badge.label}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (window.confirm(`Czy na pewno usunąć powieść "${p.title}"?`)) {
                          onDeleteProject(p.id);
                        }
                      }}
                      className="rounded-lg p-1 text-stone-500 hover:bg-red-950/40 hover:text-red-400"
                      title="Usuń projekt"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="flex gap-3.5">
                    {p.has_cover_image && (
                      <img
                        src={api.getCoverPngUrl(p.id, false, p.updated_at)}
                        alt={p.title}
                        className="h-24 w-16 shrink-0 rounded-md border border-stone-700 object-cover shadow-md"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <h3 className="line-clamp-1 text-base font-bold text-stone-100 group-hover:text-amber-300">
                        {p.title}
                      </h3>
                      <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-stone-400">
                        {p.logline || p.topic}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="mt-5 space-y-2.5 border-t border-stone-800/80 pt-3">
                  <div className="flex items-center justify-between text-xs text-stone-400">
                    <span className="flex items-center gap-1">
                      <BookOpen className="h-3.5 w-3.5 text-amber-400" />
                      {p.written_pages} / {p.target_pages} str.
                    </span>
                    <span>{p.target_language}</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-950">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-amber-500 to-rose-500"
                      style={{ width: `${Math.max(3, pct)}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-[11px] text-stone-500">
                    <span>{p.chapter_count} rozdz. • {p.completed_scene_count}/{p.scene_count} scen</span>
                    <span>{p.parameters?.genre}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

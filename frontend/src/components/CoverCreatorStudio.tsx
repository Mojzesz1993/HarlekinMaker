import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  BookOpen,
  Check,
  Download,
  FileText,
  Image as ImageIcon,
  Loader2,
  Palette,
  Save,
  Sparkles,
  Trash2,
  Type as TypeIcon,
  Upload,
  Wand2,
} from 'lucide-react';
import { api } from '../api';
import type { CoverDesign, ProjectFull } from '../types';

interface Props {
  project: ProjectFull;
  onSavedProject: (updated: ProjectFull) => void;
  ensureApiKey: () => boolean;
}

const CANVAS_W = 1600;
const CANVAS_H = 2560;

const PALETTES = [
  {
    id: 'gold_crimson',
    name: 'Szkarłat i Złoto (Harlekin)',
    start: '#4a0920',
    mid: '#1f0818',
    end: '#0a050d',
    accent: '#f59e0b',
    text: '#fafaf9',
  },
  {
    id: 'royal_night',
    name: 'Królewska Noc (Romantasy)',
    start: '#1e1b4b',
    mid: '#170f2e',
    end: '#070510',
    accent: '#eab308',
    text: '#f8fafc',
  },
  {
    id: 'sicilian_sunset',
    name: 'Sycylijski Bursztyn',
    start: '#7c2d12',
    mid: '#3b1512',
    end: '#120807',
    accent: '#fbbf24',
    text: '#fffbeb',
  },
  {
    id: 'emerald_secret',
    name: 'Szmaragdowa Tajemnica',
    start: '#064e3b',
    mid: '#062822',
    end: '#040d0c',
    accent: '#d97706',
    text: '#f0fdf4',
  },
  {
    id: 'noir_thriller',
    name: 'Chłodny Thriller Noir',
    start: '#1e293b',
    mid: '#0f172a',
    end: '#020617',
    accent: '#e11d48',
    text: '#f1f5f9',
  },
  {
    id: 'ivory_rose',
    name: 'Różane Złoto i Krem (Jasna)',
    start: '#fff1f2',
    mid: '#ffe4e6',
    end: '#fecdd3',
    accent: '#9f1239',
    text: '#1c1917',
  },
];

const DEFAULT_COVER_DESIGN: CoverDesign = {
  author_name: '',
  series_name: 'KOLEKCJA POWIEŚCIOWA',
  tagline: '',
  publisher: 'Wydawnictwo HarlekinMaker',
  publication_place_and_year: 'Warszawa 2026',
  dedication: '',
  epigraph_text: '',
  epigraph_author: '',
  blurb: '',
  palette_id: 'gold_crimson',
  bg_color_start: '#4a0920',
  bg_color_mid: '#1f0818',
  bg_color_end: '#0a050d',
  accent_color: '#f59e0b',
  text_color: '#fafaf9',
  frame_style: 'harlekin_gold',
  layout_style: 'classic_centered',
  font_style: 'serif_classic',
  overlay_dim: 30,
  vignette_strength: 55,
  art_prompt: '',
  background_svg: '',
  background_image_data_url: '',
};

function wrapCanvasLines(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number
): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  const lines: string[] = [];
  let current = words[0];
  for (let i = 1; i < words.length; i++) {
    const test = current + ' ' + words[i];
    if (ctx.measureText(test).width <= maxWidth) {
      current = test;
    } else {
      lines.push(current);
      current = words[i];
    }
  }
  lines.push(current);
  return lines;
}

export const CoverCreatorStudio: React.FC<Props> = ({
  project,
  onSavedProject,
  ensureApiKey,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [previewMode, setPreviewMode] = useState<'cover' | 'title_pages'>('cover');
  const [title, setTitle] = useState(project.title);
  const [subtitle, setSubtitle] = useState(project.subtitle || '');
  const [design, setDesign] = useState<CoverDesign>({
    ...DEFAULT_COVER_DESIGN,
    ...(project.cover_design || {}),
  });

  const [bgImageObj, setBgImageObj] = useState<HTMLImageElement | null>(null);
  const [loadingCopy, setLoadingCopy] = useState(false);
  const [loadingArt, setLoadingArt] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [infoNotice, setInfoNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setTitle(project.title);
    setSubtitle(project.subtitle || '');
    setDesign({
      ...DEFAULT_COVER_DESIGN,
      ...(project.cover_design || {}),
    });
  }, [project.id]);

  // Ładowanie obrazu tła (z data URL lub SVG data URI) do obiektu HTMLImageElement dla Canvasu
  useEffect(() => {
    let active = true;
    const srcUrl = design.background_image_data_url
      ? design.background_image_data_url
      : design.background_svg
      ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(design.background_svg)}`
      : '';

    if (!srcUrl) {
      setBgImageObj(null);
      return;
    }

    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      if (active) setBgImageObj(img);
    };
    img.onerror = () => {
      if (active) setBgImageObj(null);
    };
    img.src = srcUrl;
    return () => {
      active = false;
    };
  }, [design.background_image_data_url, design.background_svg]);

  const drawCoverOnCanvas = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.clearRect(0, 0, CANVAS_W, CANVAS_H);

    // 1. Bazowy gradient tła
    const bgGrad = ctx.createLinearGradient(0, 0, CANVAS_W * 0.25, CANVAS_H);
    bgGrad.addColorStop(0, design.bg_color_start);
    bgGrad.addColorStop(0.55, design.bg_color_mid);
    bgGrad.addColorStop(1, design.bg_color_end);
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);

    // Dekoracyjna poświata radialna (gdy brak zewnętrznej grafiki)
    if (!bgImageObj) {
      const glow = ctx.createRadialGradient(
        CANVAS_W / 2,
        CANVAS_H * 0.42,
        60,
        CANVAS_W / 2,
        CANVAS_H * 0.42,
        CANVAS_W * 0.72
      );
      glow.addColorStop(0, design.accent_color + '33');
      glow.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);
    }

    // 2. Grafika tła (AI SVG, AI Raster lub wgrany obraz — dopasowanie 'cover')
    if (bgImageObj && bgImageObj.width > 0 && bgImageObj.height > 0) {
      const scale = Math.max(CANVAS_W / bgImageObj.width, CANVAS_H / bgImageObj.height);
      const drawW = bgImageObj.width * scale;
      const drawH = bgImageObj.height * scale;
      const dx = (CANVAS_W - drawW) / 2;
      const dy = (CANVAS_H - drawH) / 2;
      ctx.drawImage(bgImageObj, dx, dy, drawW, drawH);
    }

    // 3. Warstwa przyciemnienia (overlay_dim)
    if (design.overlay_dim > 0) {
      ctx.fillStyle = `rgba(5, 4, 8, ${(design.overlay_dim / 100).toFixed(2)})`;
      ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);
    }

    // 4. Winieta krawędziowa (vignette_strength)
    if (design.vignette_strength > 0) {
      const vig = ctx.createRadialGradient(
        CANVAS_W / 2,
        CANVAS_H / 2,
        CANVAS_W * 0.3,
        CANVAS_W / 2,
        CANVAS_H / 2,
        CANVAS_H * 0.65
      );
      vig.addColorStop(0, 'rgba(0,0,0,0)');
      vig.addColorStop(1, `rgba(0,0,0,${((design.vignette_strength / 100) * 0.85).toFixed(2)})`);
      ctx.fillStyle = vig;
      ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);
    }

    // Subtelny cień grzbietu książki z lewej strony
    const spineGrad = ctx.createLinearGradient(0, 0, 58, 0);
    spineGrad.addColorStop(0, 'rgba(0,0,0,0.48)');
    spineGrad.addColorStop(0.5, 'rgba(255,255,255,0.06)');
    spineGrad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = spineGrad;
    ctx.fillRect(0, 0, 58, CANVAS_H);

    // 5. Ramki i ornamentyka wydawnicza
    ctx.save();
    ctx.strokeStyle = design.accent_color;
    ctx.fillStyle = design.accent_color;

    if (design.frame_style === 'harlekin_gold') {
      ctx.lineWidth = 6;
      ctx.strokeRect(84, 84, CANVAS_W - 168, CANVAS_H - 168);
      ctx.lineWidth = 2.5;
      ctx.strokeRect(106, 106, CANVAS_W - 212, CANVAS_H - 212);

      // Narożne rozety
      const corners = [
        [106, 106],
        [CANVAS_W - 106, 106],
        [106, CANVAS_H - 106],
        [CANVAS_W - 106, CANVAS_H - 106],
      ];
      corners.forEach(([cx, cy]) => {
        ctx.beginPath();
        ctx.arc(cx, cy, 14, 0, Math.PI * 2);
        ctx.fill();
      });

      // Górny drobny diament
      ctx.beginPath();
      ctx.moveTo(CANVAS_W / 2, 64);
      ctx.lineTo(CANVAS_W / 2 + 20, 84);
      ctx.lineTo(CANVAS_W / 2, 104);
      ctx.lineTo(CANVAS_W / 2 - 20, 84);
      ctx.closePath();
      ctx.fill();
    } else if (design.frame_style === 'royal_arch') {
      ctx.lineWidth = 5;
      ctx.strokeRect(78, 78, CANVAS_W - 156, CANVAS_H - 156);
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(120, CANVAS_H - 120);
      ctx.lineTo(120, 560);
      ctx.arc(CANVAS_W / 2, 560, CANVAS_W / 2 - 120, Math.PI, 0, false);
      ctx.lineTo(CANVAS_W - 120, CANVAS_H - 120);
      ctx.closePath();
      ctx.stroke();
    } else if (design.frame_style === 'classic_double') {
      ctx.lineWidth = 3;
      ctx.strokeRect(96, 96, CANVAS_W - 192, CANVAS_H - 192);
      ctx.lineWidth = 1.5;
      ctx.strokeRect(114, 114, CANVAS_W - 228, CANVAS_H - 228);
    } else if (design.frame_style === 'modern_minimal') {
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.moveTo(160, 140);
      ctx.lineTo(CANVAS_W - 160, 140);
      ctx.moveTo(160, CANVAS_H - 140);
      ctx.lineTo(CANVAS_W - 160, CANVAS_H - 140);
      ctx.stroke();
    }
    ctx.restore();

    // 6. Dobór rodzin czcionek
    const titleFontFamily =
      design.font_style === 'modern_sans'
        ? "'Inter', sans-serif"
        : "'Lora', Georgia, serif";
    const bodyFontFamily = "'Inter', sans-serif";

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    // Cień pod literami dla doskonałej czytelności na każdej ilustracji
    const setStrongShadow = () => {
      ctx.shadowColor = 'rgba(0, 0, 0, 0.82)';
      ctx.shadowBlur = 22;
      ctx.shadowOffsetX = 0;
      ctx.shadowOffsetY = 5;
    };

    const maxTextW = CANVAS_W - 320;

    // Seria wydawnicza na górze
    setStrongShadow();
    if (design.series_name.trim()) {
      ctx.font = `600 34px ${bodyFontFamily}`;
      ctx.fillStyle = design.accent_color;
      ctx.fillText(design.series_name.trim().toUpperCase(), CANVAS_W / 2, 210);
    }

    // Pozycjonowanie bloków zależnie od layout_style
    const isTopTitle = design.layout_style === 'editorial_top';
    const isBottomTitle = design.layout_style === 'cinematic_bottom';

    const authorY = isTopTitle ? CANVAS_H - 360 : isBottomTitle ? 310 : 340;
    const titleCenterY = isTopTitle ? 620 : isBottomTitle ? CANVAS_H - 760 : CANVAS_H * 0.45;

    // Imię i nazwisko autora
    if (design.author_name.trim()) {
      ctx.font = `500 58px ${titleFontFamily}`;
      ctx.fillStyle = design.text_color;
      ctx.fillText(design.author_name.trim().toUpperCase(), CANVAS_W / 2, authorY);
    }

    // Tytuł główny — automatyczne dopasowanie rozmiaru i łamanie wierszy
    const displayTitle = (title || 'Tytuł Powieści').trim();
    let titleFontSize = displayTitle.length > 28 ? 112 : displayTitle.length > 16 ? 134 : 154;
    const italicPrefix = design.font_style === 'romantic_italic' ? 'italic ' : '';
    ctx.font = `${italicPrefix}700 ${titleFontSize}px ${titleFontFamily}`;
    let titleLines = wrapCanvasLines(ctx, displayTitle, maxTextW);
    while (titleLines.length > 3 && titleFontSize > 82) {
      titleFontSize -= 12;
      ctx.font = `${italicPrefix}700 ${titleFontSize}px ${titleFontFamily}`;
      titleLines = wrapCanvasLines(ctx, displayTitle, maxTextW);
    }

    const lineHeight = titleFontSize * 1.16;
    const blockStartY = titleCenterY - ((titleLines.length - 1) * lineHeight) / 2;
    ctx.fillStyle = design.text_color;
    titleLines.forEach((line, idx) => {
      ctx.fillText(line, CANVAS_W / 2, blockStartY + idx * lineHeight);
    });

    // Złoty separator pod tytułem
    const afterTitleY = blockStartY + (titleLines.length - 1) * lineHeight + titleFontSize * 0.72;
    ctx.save();
    ctx.shadowBlur = 0;
    ctx.strokeStyle = design.accent_color;
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(CANVAS_W / 2 - 140, afterTitleY);
    ctx.lineTo(CANVAS_W / 2 + 140, afterTitleY);
    ctx.stroke();
    ctx.restore();

    // Podtytuł
    setStrongShadow();
    let cursorY = afterTitleY + 68;
    if (subtitle.trim()) {
      ctx.font = `italic 400 50px 'Lora', Georgia, serif`;
      ctx.fillStyle = design.accent_color;
      const subLines = wrapCanvasLines(ctx, subtitle.trim(), maxTextW);
      subLines.slice(0, 3).forEach((sl) => {
        ctx.fillText(sl, CANVAS_W / 2, cursorY);
        cursorY += 62;
      });
    }

    // Tagline (hasło reklamowe na okładce)
    if (design.tagline.trim()) {
      const tagY = isBottomTitle ? 420 : Math.max(cursorY + 70, CANVAS_H - 420);
      ctx.font = `italic 400 40px 'Lora', Georgia, serif`;
      ctx.fillStyle = design.text_color;
      const tagLines = wrapCanvasLines(ctx, `„${design.tagline.trim()}”`, maxTextW - 80);
      tagLines.slice(0, 2).forEach((tl, idx) => {
        ctx.fillText(tl, CANVAS_W / 2, tagY + idx * 52);
      });
    }

    // Stopka wydawnictwa na dole okładki
    if (design.publisher.trim()) {
      ctx.font = `600 30px ${bodyFontFamily}`;
      ctx.fillStyle = design.accent_color;
      ctx.fillText(design.publisher.trim().toUpperCase(), CANVAS_W / 2, CANVAS_H - 185);
    }
  }, [design, title, subtitle, bgImageObj]);

  useEffect(() => {
    drawCoverOnCanvas();
  }, [drawCoverOnCanvas]);

  const applyPalette = (p: (typeof PALETTES)[number]) => {
    setDesign((d) => ({
      ...d,
      palette_id: p.id,
      bg_color_start: p.start,
      bg_color_mid: p.mid,
      bg_color_end: p.end,
      accent_color: p.accent,
      text_color: p.text,
    }));
  };

  const handleGenerateCopyAi = async () => {
    if (!ensureApiKey()) return;
    setLoadingCopy(true);
    setError('');
    setInfoNotice('');
    try {
      const res = await api.generateCoverCopy(project.id);
      if (res.notice) setInfoNotice(res.notice);
      setDesign((d) => ({
        ...d,
        author_name: d.author_name.trim() || res.author_pen_name_suggestion,
        series_name: res.series_name_suggestion || d.series_name,
        tagline: res.tagline || d.tagline,
        blurb: res.blurb || d.blurb,
        dedication: res.dedication || d.dedication,
        epigraph_text: res.epigraph_text || d.epigraph_text,
        epigraph_author: res.epigraph_author || d.epigraph_author,
        art_prompt: res.art_prompt_suggestion || d.art_prompt,
      }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Nie udało się wygenerować tekstów okładkowych.');
    } finally {
      setLoadingCopy(false);
    }
  };

  const handleGenerateArtAi = async () => {
    if (!ensureApiKey()) return;
    setLoadingArt(true);
    setError('');
    setInfoNotice('');
    try {
      const res = await api.generateCoverArt(project.id, design.art_prompt, true);
      if (res.notice) setInfoNotice(res.notice);
      setDesign((d) => ({
        ...d,
        background_svg: res.background_svg || '',
        background_image_data_url: res.background_image_data_url || '',
        bg_color_start: res.suggested_bg_start || d.bg_color_start,
        bg_color_end: res.suggested_bg_end || d.bg_color_end,
        accent_color: res.suggested_accent || d.accent_color,
      }));
      setPreviewMode('cover');
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Nie udało się wygenerować ilustracji okładki.');
    } finally {
      setLoadingArt(false);
    }
  };

  const handleUploadImage = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setDesign((d) => ({
          ...d,
          background_image_data_url: reader.result as string,
          background_svg: '',
        }));
      }
    };
    reader.readAsDataURL(file);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSaveAll = async () => {
    setSaving(true);
    setError('');
    setSavedNotice(false);
    try {
      drawCoverOnCanvas();
      const pngDataUrl = canvasRef.current?.toDataURL('image/png') || undefined;
      if (title.trim() !== project.title || subtitle.trim() !== (project.subtitle || '')) {
        await api.patchProject(project.id, {
          title: title.trim(),
          subtitle: subtitle.trim(),
        });
      }
      const updated = await api.saveCover(project.id, design, pngDataUrl);
      onSavedProject(updated);
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 3500);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Błąd podczas zapisu okładki.');
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadPng = () => {
    drawCoverOnCanvas();
    const canvas = canvasRef.current;
    if (!canvas) return;
    const link = document.createElement('a');
    link.download = `${(title || 'okladka').replace(/\s+/g, '_')}_okladka_1600x2560.png`;
    link.href = canvas.toDataURL('image/png');
    link.click();
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-16">
      {error && (
        <div className="rounded-xl border border-red-800/70 bg-red-950/60 px-4 py-3 text-xs text-red-200">
          {error}
        </div>
      )}
      {infoNotice && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-950/40 px-4 py-3 text-xs text-amber-200">
          {infoNotice}
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-12">
        {/* LEWA KOLUMNA: Podgląd na żywo (Okładka 1600x2560 LUB Strona tytułowa i dedykacja) */}
        <div className="lg:col-span-5">
          <div className="sticky top-20 space-y-4">
            <div className="flex items-center justify-between rounded-xl border border-stone-800 bg-stone-900 p-1.5">
              <button
                type="button"
                onClick={() => setPreviewMode('cover')}
                className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                  previewMode === 'cover'
                    ? 'bg-amber-500 text-stone-950'
                    : 'text-stone-300 hover:text-stone-100'
                }`}
              >
                <ImageIcon className="h-3.5 w-3.5" />
                Przednia Okładka
              </button>
              <button
                type="button"
                onClick={() => setPreviewMode('title_pages')}
                className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                  previewMode === 'title_pages'
                    ? 'bg-amber-500 text-stone-950'
                    : 'text-stone-300 hover:text-stone-100'
                }`}
              >
                <FileText className="h-3.5 w-3.5" />
                Strona Tytułowa i Dedykacja
              </button>
            </div>

            {/* Canvas Okładki (zawsze w DOM, aby można było wyrenderować PNG przy zapisie) */}
            <div className={previewMode === 'cover' ? 'block' : 'hidden'}>
              <div className="mx-auto max-w-[380px] overflow-hidden rounded-xl border border-stone-700/80 bg-stone-950 shadow-[0_25px_60px_-15px_rgba(0,0,0,0.85)]">
                <canvas
                  ref={canvasRef}
                  width={CANVAS_W}
                  height={CANVAS_H}
                  className="h-auto w-full block"
                />
              </div>
              <p className="mt-2 text-center text-[11px] text-stone-500">
                Rozdzielczość wydawnicza e-book / druk: 1600 × 2560 px (proporcje 5:8)
              </p>
            </div>

            {/* Podgląd karty tytułowej, dedykacji i motta (styl papieru książkowego) */}
            {previewMode === 'title_pages' && (
              <div className="space-y-4">
                <div className="mx-auto flex aspect-[5/8] max-w-[380px] flex-col justify-between rounded-xl border border-stone-300 bg-[#fbf8f1] p-8 text-center text-stone-900 shadow-2xl font-serif-book">
                  <div>
                    {design.series_name && (
                      <p className="font-sans text-[10px] font-semibold uppercase tracking-[0.22em] text-stone-500">
                        {design.series_name}
                      </p>
                    )}
                  </div>

                  <div className="space-y-3 my-auto">
                    {design.author_name && (
                      <p className="text-sm tracking-wide text-stone-700">{design.author_name}</p>
                    )}
                    <h2 className="text-2xl font-bold leading-tight text-stone-950">
                      {title || 'Tytuł Powieści'}
                    </h2>
                    {subtitle && (
                      <p className="text-sm italic text-stone-700">{subtitle}</p>
                    )}
                    <div className="mx-auto my-3 h-px w-16 bg-stone-400" />
                    {design.tagline && (
                      <p className="text-xs italic text-stone-600">„{design.tagline}”</p>
                    )}
                  </div>

                  <div className="space-y-0.5 font-sans text-[11px] text-stone-600">
                    {design.publisher && <p className="font-semibold">{design.publisher}</p>}
                    {design.publication_place_and_year && <p>{design.publication_place_and_year}</p>}
                  </div>
                </div>

                {(design.dedication || design.epigraph_text || design.blurb) && (
                  <div className="mx-auto max-w-[380px] rounded-xl border border-stone-800 bg-stone-900/90 p-5 space-y-3 font-serif-book text-xs text-stone-200">
                    {design.dedication && (
                      <p className="text-center italic text-amber-200/90">{design.dedication}</p>
                    )}
                    {design.epigraph_text && (
                      <blockquote className="border-l-2 border-amber-500/50 pl-3 italic text-stone-300">
                        „{design.epigraph_text}”
                        {design.epigraph_author && (
                          <footer className="mt-1 not-italic text-[11px] text-stone-400">
                            — {design.epigraph_author}
                          </footer>
                        )}
                      </blockquote>
                    )}
                    {design.blurb && (
                      <div className="border-t border-stone-800 pt-3 font-sans text-[11px] leading-relaxed text-stone-300">
                        <strong className="block mb-1 text-amber-400 uppercase tracking-wider text-[10px]">
                          IV strona okładki (Blurb):
                        </strong>
                        {design.blurb}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Przyciski zapisu w projekcie i pobrania PNG */}
            <div className="flex flex-col gap-2.5 sm:flex-row">
              <button
                type="button"
                disabled={saving}
                onClick={handleSaveAll}
                className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-rose-500 px-4 py-3 text-xs font-bold text-stone-950 shadow-lg shadow-amber-500/20 hover:from-amber-400 hover:to-rose-400 disabled:opacity-50"
              >
                {saving ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : savedNotice ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <Save className="h-4 w-4" />
                )}
                {savedNotice
                  ? 'Zapisano w projekcie (DOCX/EPUB/PDF)!'
                  : 'Zapisz okładkę i stronę tytułową'}
              </button>

              <button
                type="button"
                onClick={handleDownloadPng}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-stone-700 bg-stone-800 px-4 py-3 text-xs font-semibold text-stone-200 hover:bg-stone-700"
              >
                <Download className="h-4 w-4 text-amber-400" />
                PNG
              </button>
            </div>
          </div>
        </div>

        {/* PRAWA KOLUMNA: Narzędzia AI, Grafika i Styl, Metadane Strony Tytułowej */}
        <div className="space-y-6 lg:col-span-7">
          {/* Panel 1: Asystent Wydawniczy i Ilustrator AI */}
          <section className="rounded-2xl border border-amber-500/30 bg-gradient-to-br from-amber-950/25 via-stone-900 to-stone-900 p-6 shadow-xl space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-amber-400" />
                <h3 className="text-base font-bold text-stone-100">
                  1. Generator AI: Teksty okładkowe i Ilustracja
                </h3>
              </div>

              <button
                type="button"
                disabled={loadingCopy}
                onClick={handleGenerateCopyAi}
                className="inline-flex items-center gap-2 rounded-xl bg-amber-500/20 border border-amber-500/50 px-4 py-2 text-xs font-semibold text-amber-200 hover:bg-amber-500/30 disabled:opacity-50"
              >
                {loadingCopy ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <BookOpen className="h-3.5 w-3.5" />
                )}
                Zaproponuj przez AI: Pseudonim, Tagline, Dedykację, Motto i Blurb
              </button>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-stone-300">
                Wizja sceny lub symboliki na ilustrację okładki (dla AI)
              </label>
              <div className="flex flex-col gap-2.5 sm:flex-row">
                <input
                  type="text"
                  value={design.art_prompt}
                  onChange={(e) => setDesign((d) => ({ ...d, art_prompt: e.target.value }))}
                  placeholder="Np. Złota korona spowita cierniami na tle nocnego zamku i księżyca we mgle..."
                  className="flex-1 rounded-xl border border-stone-700 bg-stone-950 px-3.5 py-2.5 text-xs text-stone-100 placeholder-stone-500 focus:border-amber-500 focus:outline-none"
                />
                <button
                  type="button"
                  disabled={loadingArt}
                  onClick={handleGenerateArtAi}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-amber-500 px-4 py-2.5 text-xs font-bold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
                >
                  {loadingArt ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Wand2 className="h-4 w-4" />
                  )}
                  Wygeneruj ilustrację AI
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                onChange={handleUploadImage}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-stone-700 bg-stone-800 px-3 py-1.5 text-xs font-medium text-stone-200 hover:bg-stone-700"
              >
                <Upload className="h-3.5 w-3.5 text-amber-400" />
                Wgraj własną grafikę tła (JPG/PNG)
              </button>

              {(design.background_svg || design.background_image_data_url) && (
                <button
                  type="button"
                  onClick={() =>
                    setDesign((d) => ({ ...d, background_svg: '', background_image_data_url: '' }))
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-stone-800 bg-stone-950 px-3 py-1.5 text-xs text-stone-400 hover:text-red-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Usuń grafikę (zostaw gradient i ornament)
                </button>
              )}
            </div>
          </section>

          {/* Panel 2: Dane Strony Tytułowej, Dedykacja, Motto i Blurb */}
          <section className="rounded-2xl border border-stone-800 bg-stone-900/85 p-6 shadow-xl space-y-4">
            <div className="flex items-center gap-2">
              <TypeIcon className="h-5 w-5 text-amber-400" />
              <h3 className="text-base font-bold text-stone-100">
                2. Dane Strony Tytułowej, Dedykacja i IV Strona Okładki
              </h3>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-stone-400">
                  Autor / Pseudonim literacki
                </label>
                <input
                  type="text"
                  value={design.author_name}
                  onChange={(e) => setDesign((d) => ({ ...d, author_name: e.target.value }))}
                  placeholder="Np. Klara Vane / Jan Kowalski"
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">
                  Seria wydawnicza (nadtytuł)
                </label>
                <input
                  type="text"
                  value={design.series_name}
                  onChange={(e) => setDesign((d) => ({ ...d, series_name: e.target.value }))}
                  placeholder="Np. KOLEKCJA HARLEKIN / KRONIKI CIENI"
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">Tytuł powieści</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-sm font-bold text-stone-100 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">Podtytuł</label>
                <input
                  type="text"
                  value={subtitle}
                  onChange={(e) => setSubtitle(e.target.value)}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-sm text-stone-100 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs text-stone-400">
                  Hasło na przód okładki (Tagline)
                </label>
                <input
                  type="text"
                  value={design.tagline}
                  onChange={(e) => setDesign((d) => ({ ...d, tagline: e.target.value }))}
                  placeholder="Np. Każda korona ma swoją cenę, a każde serce — swój sekret."
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">Wydawnictwo (stopka)</label>
                <input
                  type="text"
                  value={design.publisher}
                  onChange={(e) => setDesign((d) => ({ ...d, publisher: e.target.value }))}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">
                  Miejsce i rok wydania (na stronę tytułową)
                </label>
                <input
                  type="text"
                  value={design.publication_place_and_year}
                  onChange={(e) =>
                    setDesign((d) => ({ ...d, publication_place_and_year: e.target.value }))
                  }
                  placeholder="Np. Warszawa 2026"
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200 focus:border-amber-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 pt-2 border-t border-stone-800/80">
              <div>
                <label className="mb-1 block text-xs text-stone-400">
                  Dedykacja (na osobnej karcie po stronie tytułowej)
                </label>
                <textarea
                  rows={2}
                  value={design.dedication}
                  onChange={(e) => setDesign((d) => ({ ...d, dedication: e.target.value }))}
                  placeholder="Np. Dla wszystkich, którzy odważyli się zacząć od nowa..."
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200 focus:border-amber-500 focus:outline-none"
                />
              </div>

              <div className="space-y-2">
                <label className="block text-xs text-stone-400">
                  Motto / Epigraf otwierający powieść
                </label>
                <input
                  type="text"
                  value={design.epigraph_text}
                  onChange={(e) => setDesign((d) => ({ ...d, epigraph_text: e.target.value }))}
                  placeholder="Treść cytatu / motta..."
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-1.5 text-xs text-stone-200 focus:border-amber-500 focus:outline-none"
                />
                <input
                  type="text"
                  value={design.epigraph_author}
                  onChange={(e) => setDesign((d) => ({ ...d, epigraph_author: e.target.value }))}
                  placeholder="Źródło lub autor motta..."
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-1.5 text-xs text-stone-300 focus:border-amber-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs text-stone-400">
                Opis wydawniczy na IV stronę okładki / kartę e-booka (Blurb)
              </label>
              <textarea
                rows={4}
                value={design.blurb}
                onChange={(e) => setDesign((d) => ({ ...d, blurb: e.target.value }))}
                placeholder="Opis zachęcający czytelnika do sięgnięcia po powieść (dołączany do metadanych EPUB i DOCX)..."
                className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs leading-relaxed text-stone-200 focus:border-amber-500 focus:outline-none"
              />
            </div>
          </section>

          {/* Panel 3: Paleta barw, Ramka, Kompozycja i Światło */}
          <section className="rounded-2xl border border-stone-800 bg-stone-900/85 p-6 shadow-xl space-y-5">
            <div className="flex items-center gap-2">
              <Palette className="h-5 w-5 text-amber-400" />
              <h3 className="text-base font-bold text-stone-100">
                3. Kompozycja okładki, ramki i kolorystyka
              </h3>
            </div>

            <div>
              <label className="mb-2 block text-xs font-medium text-stone-400">
                Gotowe palety wydawnicze
              </label>
              <div className="grid gap-2.5 sm:grid-cols-3">
                {PALETTES.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => applyPalette(p)}
                    className={`flex items-center gap-2.5 rounded-xl border p-2.5 text-left text-xs transition ${
                      design.palette_id === p.id
                        ? 'border-amber-500 bg-amber-500/10 text-stone-100'
                        : 'border-stone-800 bg-stone-950/60 text-stone-300 hover:border-stone-700'
                    }`}
                  >
                    <span
                      className="h-6 w-6 shrink-0 rounded-full border border-white/20"
                      style={{
                        background: `linear-gradient(135deg, ${p.start}, ${p.end})`,
                        boxShadow: `inset 0 0 0 2px ${p.accent}`,
                      }}
                    />
                    <span className="font-medium leading-tight">{p.name}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Ręczne kolory HEX */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {(
                [
                  ['bg_color_start', 'Tło góra'],
                  ['bg_color_mid', 'Tło środek'],
                  ['bg_color_end', 'Tło dół'],
                  ['accent_color', 'Złoto / Akcent'],
                  ['text_color', 'Kolor tytułu'],
                ] as const
              ).map(([key, label]) => (
                <label
                  key={key}
                  className="flex items-center gap-2 rounded-xl border border-stone-800 bg-stone-950 px-2.5 py-2 text-xs text-stone-300"
                >
                  <input
                    type="color"
                    value={design[key]}
                    onChange={(e) => setDesign((d) => ({ ...d, [key]: e.target.value }))}
                    className="h-6 w-6 cursor-pointer rounded border-0 bg-transparent"
                  />
                  <span className="truncate">{label}</span>
                </label>
              ))}
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-stone-400">Styl ramki i ornamentu</label>
                <select
                  value={design.frame_style}
                  onChange={(e) => setDesign((d) => ({ ...d, frame_style: e.target.value }))}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200"
                >
                  <option value="harlekin_gold">Złota ramka Harlekin z rozetami</option>
                  <option value="royal_arch">Królewski łuk (Romantasy / Historyczna)</option>
                  <option value="classic_double">Klasyczna podwójna linia</option>
                  <option value="modern_minimal">Nowoczesny minimalizm</option>
                  <option value="none">Brak ramki (pełna ilustracja)</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">Układ typografii</label>
                <select
                  value={design.layout_style}
                  onChange={(e) => setDesign((d) => ({ ...d, layout_style: e.target.value }))}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200"
                >
                  <option value="classic_centered">Klasyczny centralny</option>
                  <option value="editorial_top">Tytuł u góry, autor na dole</option>
                  <option value="cinematic_bottom">Filmowy (tytuł w dolnej części)</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs text-stone-400">Charakter czcionki tytułu</label>
                <select
                  value={design.font_style}
                  onChange={(e) => setDesign((d) => ({ ...d, font_style: e.target.value }))}
                  className="w-full rounded-xl border border-stone-700 bg-stone-950 px-3 py-2 text-xs text-stone-200"
                >
                  <option value="serif_classic">Klasyczny szeryf książkowy (Lora)</option>
                  <option value="romantic_italic">Romantyczna kursywa szeryfowa</option>
                  <option value="modern_sans">Nowoczesny bezszeryfowy (Thriller)</option>
                </select>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <div className="mb-1 flex justify-between text-xs text-stone-400">
                  <span>Przyciemnienie ilustracji pod tekst</span>
                  <span className="font-semibold text-amber-300">{design.overlay_dim}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={85}
                  value={design.overlay_dim}
                  onChange={(e) => setDesign((d) => ({ ...d, overlay_dim: Number(e.target.value) }))}
                  className="w-full cursor-pointer accent-amber-500"
                />
              </div>

              <div>
                <div className="mb-1 flex justify-between text-xs text-stone-400">
                  <span>Winieta krawędziowa</span>
                  <span className="font-semibold text-amber-300">{design.vignette_strength}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={design.vignette_strength}
                  onChange={(e) =>
                    setDesign((d) => ({ ...d, vignette_strength: Number(e.target.value) }))
                  }
                  className="w-full cursor-pointer accent-amber-500"
                />
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};

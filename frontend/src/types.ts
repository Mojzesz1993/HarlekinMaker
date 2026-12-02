export interface CustomSlider {
  name: string;
  value: number;
}

export interface StoryParameters {
  genre: string;
  romance: number;
  spice: number;
  adventure: number;
  mystery: number;
  darkness: number;
  humor: number;
  pacing: number;
  dialogue_ratio: number;
  climate: string;
  pov: string;
  tense: string;
  style: string;
  ending_type: string;
  tropes: string[];
  custom_sliders: CustomSlider[];
  additional_notes: string;
}

export interface CharacterCard {
  name: string;
  role: string;
  age: string;
  appearance: string;
  personality: string;
  backstory_and_secret: string;
  motivation_and_goal: string;
  arc: string;
  speech_style: string;
}

export interface RelationshipItem {
  characters: string;
  dynamic: string;
  evolution: string;
}

export interface LocationItem {
  name: string;
  atmosphere_and_details: string;
  significance: string;
}

export interface StoryBible {
  main_conflict_and_arc: string;
  world_and_rules: string;
  style_guide: string;
  characters: CharacterCard[];
  relationships: RelationshipItem[];
  locations: LocationItem[];
}

export interface Scene {
  id?: string;
  project_id?: string;
  chapter_id?: string;
  scene_number: number;
  title: string;
  pov_character: string;
  setting_and_time: string;
  characters_present: string;
  synopsis: string;
  conflict_and_stakes: string;
  emotional_beat_and_hook: string;
  target_pages: number;
  content: string;
  char_count: number;
  word_count: number;
  written_pages?: number;
  status: 'pending' | 'generating' | 'completed' | 'error';
}

export interface Chapter {
  id?: string;
  project_id?: string;
  chapter_number: number;
  title: string;
  summary: string;
  turning_point: string;
  target_pages: number;
  chapter_memory_summary?: string;
  is_polished?: boolean;
  scenes: Scene[];
  char_count?: number;
  word_count?: number;
  written_pages?: number;
}

export interface ProjectStats {
  chapter_count: number;
  scene_count: number;
  completed_scene_count: number;
  total_chars: number;
  total_words: number;
  written_pages: number;
  planned_chapter_pages: number;
  planned_scene_pages: number;
}

export type ProjectStage =
  | 'config'
  | 'toc_draft'
  | 'toc_approved'
  | 'outline_draft'
  | 'outline_approved'
  | 'writing'
  | 'completed';

export interface CoverDesign {
  author_name: string;
  series_name: string;
  tagline: string;
  publisher: string;
  publication_place_and_year: string;
  dedication: string;
  epigraph_text: string;
  epigraph_author: string;
  blurb: string;
  palette_id: string;
  bg_color_start: string;
  bg_color_mid: string;
  bg_color_end: string;
  accent_color: string;
  text_color: string;
  frame_style: string;
  layout_style: string;
  font_style: string;
  overlay_dim: number;
  vignette_strength: number;
  art_prompt: string;
  background_svg: string;
  background_image_data_url: string;
}

export interface CoverCopySuggestion {
  author_pen_name_suggestion: string;
  series_name_suggestion: string;
  tagline: string;
  blurb: string;
  dedication: string;
  epigraph_text: string;
  epigraph_author: string;
  art_prompt_suggestion: string;
  notice?: string;
}

export interface CoverArtResponse {
  mode: 'raster_ai' | 'svg_ai' | 'procedural_fallback';
  background_svg: string;
  background_image_data_url: string;
  suggested_bg_start?: string;
  suggested_bg_end?: string;
  suggested_accent?: string;
  notice?: string;
}

export interface ProjectSummary {
  id: string;
  title: string;
  subtitle: string;
  logline: string;
  topic: string;
  target_language: string;
  outline_in_polish: boolean;
  target_pages: number;
  stage: ProjectStage;
  parameters: StoryParameters;
  has_cover_image?: boolean;
  job_status: string;
  job_message: string;
  job_progress: number;
  job_error: string;
  prompt_tokens: number;
  completion_tokens: number;
  chapter_count: number;
  scene_count: number;
  completed_scene_count: number;
  total_chars: number;
  total_words: number;
  written_pages: number;
  created_at: string;
  updated_at: string;
}

export interface ProjectFull {
  id: string;
  title: string;
  subtitle: string;
  logline: string;
  topic: string;
  target_language: string;
  outline_in_polish: boolean;
  target_pages: number;
  stage: ProjectStage;
  parameters: StoryParameters;
  story_bible: StoryBible;
  rolling_memory: Record<string, unknown>;
  cover_design?: Partial<CoverDesign>;
  has_cover_image?: boolean;
  job_status: string;
  job_message: string;
  job_progress: number;
  job_error: string;
  prompt_tokens: number;
  completion_tokens: number;
  chapters: Chapter[];
  stats: ProjectStats;
  is_busy?: boolean;
  created_at: string;
  updated_at: string;
}

export interface GenrePreset {
  id: string;
  name: string;
  description: string;
  parameters: Partial<StoryParameters>;
}

export interface MetaResponse {
  chars_per_page: number;
  languages: { code: string; label: string; native_name: string }[];
  pov_options: { id: string; label: string; prompt_desc: string }[];
  tense_options: { id: string; label: string; prompt_desc: string }[];
  ending_options: { id: string; label: string }[];
  genre_presets: GenrePreset[];
}

export interface SettingsResponse {
  planning_model: string;
  prose_model: string;
  memory_model: string;
  has_api_key: boolean;
  api_key_source: 'ui' | 'env' | 'none';
  masked_api_key: string;
}

export interface ModelOption {
  id: string;
  display_name: string;
}

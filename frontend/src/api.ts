import type {
  Chapter,
  MetaResponse,
  ModelOption,
  ProjectFull,
  ProjectSummary,
  Scene,
  SettingsResponse,
  StoryBible,
  StoryParameters,
} from './types';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(options?.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `Błąd HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getMeta: () => request<MetaResponse>('/api/meta'),
  getSettings: () => request<SettingsResponse>('/api/settings'),
  updateSettings: (data: {
    api_key?: string;
    planning_model?: string;
    prose_model?: string;
    memory_model?: string;
  }) => request<SettingsResponse>('/api/settings', { method: 'PUT', body: JSON.stringify(data) }),

  getModels: (apiKey?: string) => {
    const q = apiKey ? `?api_key=${encodeURIComponent(apiKey)}` : '';
    return request<{ models: ModelOption[] }>(`/api/models${q}`);
  },

  listProjects: () => request<{ projects: ProjectSummary[] }>('/api/projects'),
  createProject: (data: {
    title: string;
    topic: string;
    target_language: string;
    outline_in_polish: boolean;
    target_pages: number;
    parameters: StoryParameters;
  }) => request<ProjectFull>('/api/projects', { method: 'POST', body: JSON.stringify(data) }),

  importProject: (payload: unknown) =>
    request<ProjectFull>('/api/projects/import', { method: 'POST', body: JSON.stringify(payload) }),

  getProject: (id: string) => request<ProjectFull>(`/api/projects/${id}`),

  patchProject: (
    id: string,
    data: Partial<{
      title: string;
      subtitle: string;
      logline: string;
      topic: string;
      target_language: string;
      outline_in_polish: boolean;
      target_pages: number;
      parameters: StoryParameters;
      story_bible: StoryBible;
    }>
  ) => request<ProjectFull>(`/api/projects/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

  deleteProject: (id: string) => request<{ deleted: boolean }>(`/api/projects/${id}`, { method: 'DELETE' }),

  // Etap 1
  generateToc: (id: string) => request<{ started: boolean }>(`/api/projects/${id}/generate-toc`, { method: 'POST' }),
  saveChapters: (id: string, chapters: Partial<Chapter>[]) =>
    request<ProjectFull>(`/api/projects/${id}/chapters`, {
      method: 'PUT',
      body: JSON.stringify({ chapters }),
    }),
  reviseToc: (id: string, instructions: string, chapterId?: string) =>
    request<{ started: boolean }>(`/api/projects/${id}/revise-toc`, {
      method: 'POST',
      body: JSON.stringify({ instructions, chapter_id: chapterId || null }),
    }),
  approveToc: (id: string) => request<ProjectFull>(`/api/projects/${id}/approve-toc`, { method: 'POST' }),

  // Etap 2
  generateOutline: (id: string) =>
    request<{ started: boolean }>(`/api/projects/${id}/generate-outline`, { method: 'POST' }),
  saveChapterScenes: (id: string, chapterId: string, scenes: Partial<Scene>[]) =>
    request<ProjectFull>(`/api/projects/${id}/chapters/${chapterId}/scenes`, {
      method: 'PUT',
      body: JSON.stringify({ scenes }),
    }),
  reviseOutline: (id: string, instructions: string, chapterId?: string) =>
    request<{ started: boolean }>(`/api/projects/${id}/revise-outline`, {
      method: 'POST',
      body: JSON.stringify({ instructions, chapter_id: chapterId || null }),
    }),
  approveOutline: (id: string) => request<ProjectFull>(`/api/projects/${id}/approve-outline`, { method: 'POST' }),

  // Etap 3
  startAutopilot: (id: string, chapterId?: string) => {
    const q = chapterId ? `?chapter_id=${encodeURIComponent(chapterId)}` : '';
    return request<{ started: boolean }>(`/api/projects/${id}/autopilot/start${q}`, { method: 'POST' });
  },
  pauseAutopilot: (id: string) =>
    request<{ pausing: boolean }>(`/api/projects/${id}/autopilot/pause`, { method: 'POST' }),
  saveSceneContent: (id: string, sceneId: string, content: string) =>
    request<ProjectFull>(`/api/projects/${id}/scenes/${sceneId}/content`, {
      method: 'PUT',
      body: JSON.stringify({ content }),
    }),
  writeSingleScene: (id: string, sceneId: string, instructions: string = '') =>
    request<{ started: boolean }>(`/api/projects/${id}/scenes/${sceneId}/write`, {
      method: 'POST',
      body: JSON.stringify({ instructions }),
    }),
  polishChapter: (id: string, chapterId: string) =>
    request<{ started: boolean }>(`/api/projects/${id}/chapters/${chapterId}/polish`, { method: 'POST' }),

  getExportUrl: (id: string, fmt: 'docx' | 'epub' | 'pdf' | 'md' | 'md_outline' | 'txt' | 'json') =>
    `/api/projects/${id}/export/${fmt}`,
};

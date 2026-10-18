import axios from 'axios';

const BASE = 'http://localhost:8000';

export const api = axios.create({
  baseURL: BASE,
  timeout: 120000,
});

// ─── Types ───────────────────────────────────────────────────────────────────

export interface SourceResume {
  id: number;
  version: number;
  filename: string;
  created_at: string;
  ats_format_warnings: string[];
  preamble?: string;
  body?: string;
}

export interface UploadResponse extends SourceResume {
  pdf_base64: string;
  pages: number;
}

export interface ResumeVersion {
  id: number;
  version: number;
  filename: string;
  is_active: boolean;
  created_at: string;
}

export interface SessionSummary {
  id: number;
  name: string;
  status: 'running' | 'ready' | 'failed';
  ats_before: number | null;
  ats_after: number | null;
  created_at: string;
  updated_at: string;
}

export interface ChangeSummary {
  id: number;
  section: string;
  before_text: string;
  after_text: string;
  reason: string;
  keyword: string | null;
}

export interface GuardrailFlag {
  id: number;
  type: string;
  value: string;
  note: string;
}

export interface IrrelevantPoint {
  id: string;
  section: string;
  point_text: string;
  reason: string;
}

export interface JudgeAnalysis {
  irrelevant_points: IrrelevantPoint[];
  overall_critique: string;
}

export interface SessionDetail extends SessionSummary {
  jd_text: string;
  jd_analysis: JDAnalysis | null;
  output_latex: string | null;
  llm_output_latex: string | null;
  pdf_path?: string | null;
  ats_matched_keywords: string[];
  ats_missing_keywords: string[];
  ats_format_warnings: string[];
  compile_attempts: number;
  error_log: string | null;
  changes: ChangeSummary[];
  guardrail_flags: GuardrailFlag[];
  gaps: string[];
  judge_analysis?: JudgeAnalysis | null;
  prompt_version_ids: string | null;
}

export interface JDAnalysis {
  role_title: string;
  seniority: string;
  domain: string;
  must_have_skills: string[];
  nice_to_have_skills: string[];
  keywords: string[];
  responsibilities: string[];
  synonyms: Record<string, string[]>;
}

export interface PromptVersion {
  id: number;
  version: number;
  is_active: boolean;
  created_at: string;
  content_preview: string;
}

export interface PromptDetail {
  kind: string;
  active: { id: number; version: number; content: string; created_at: string } | null;
  versions: PromptVersion[];
}

export interface Settings {
  filename_prefix: string;
  gemini_api_key: string;
  gemini_model_pass1: string;
  gemini_model_pass2: string;
  gemini_model_repair: string;
}

// ─── Resume API ───────────────────────────────────────────────────────────────

export const resumeApi = {
  upload: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.post<UploadResponse>('/resume', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    });
  },
  get: () => api.get<SourceResume>('/resume'),
  versions: () => api.get<ResumeVersion[]>('/resume/versions'),
  previewUrl: () => `${BASE}/resume/preview`,
};

// ─── Sessions API ─────────────────────────────────────────────────────────────

export const sessionsApi = {
  create: (jd_text: string, name?: string) =>
    api.post<{ id: number; name: string; status: string }>('/sessions', { jd_text, name }),
  list: () => api.get<SessionSummary[]>('/sessions'),
  get: (id: number) => api.get<SessionDetail>(`/sessions/${id}`),
  patch: (id: number, data: { name?: string; output_latex?: string }) =>
    api.patch(`/sessions/${id}`, data),
  compile: (id: number) =>
    api.post<{ success: boolean; error_log?: string; pdf_base64?: string; pages?: number }>(
      `/sessions/${id}/compile`
    ),
  revert: (id: number) => api.post(`/sessions/${id}/revert`),
  delete: (id: number) => api.delete(`/sessions/${id}`),
  downloadUrl: (id: number, format: 'pdf' | 'docx') =>
    `${BASE}/sessions/${id}/download?format=${format}`,
  previewUrl: (id: number) => `${BASE}/sessions/${id}/preview`,
  eventsUrl: (id: number) => `${BASE}/sessions/${id}/events`,
  addGap: (id: number, skill: string) =>
    api.post<{ success: boolean; message: string; section?: string; ats_after?: number }>(
      `/sessions/${id}/add-gap`,
      { skill }
    ),
  runJudge: (id: number) =>
    api.post<JudgeAnalysis>(`/sessions/${id}/judge`),
  removePoint: (id: number, point_text: string, point_id?: string, reason?: string) =>
    api.post<{ success: boolean; message: string; ats_after?: number }>(
      `/sessions/${id}/remove-point`,
      { point_text, point_id, reason }
    ),
};

// ─── Prompts API ──────────────────────────────────────────────────────────────

export const promptsApi = {
  get: (kind: string) => api.get<PromptDetail>(`/prompts/${kind}`),
  save: (kind: string, content: string) => api.post(`/prompts/${kind}`, { content }),
  restore: (kind: string, version: number) =>
    api.post(`/prompts/${kind}/restore/${version}`),
};

// ─── Settings API ─────────────────────────────────────────────────────────────

export const settingsApi = {
  getAll: () => api.get<Settings>('/settings'),
  update: (key: string, value: string) => api.put(`/settings/${key}`, { value }),
  checkApiKey: () => api.get<{ has_key: boolean }>('/settings/check/api-key'),
};

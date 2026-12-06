import type {
  ApprovalSheetConfig,
  BoqItemInput,
  BoqMatchSummary,
  CoverPageConfig,
  DraftStatus,
  ExtChaptersConfig,
  LlmDraftConstructionResponse,
  LlmPolishOverviewResponse,
  PlanApprovalSyncResponse,
  PlanDraftRead,
  PlanExportResponse,
  PlanRenderPayload,
  ProjectControlRegistersResponse,
  ProjectOverview,
  ProjectType,
  QaPreviewResponse,
  ReviewCommentItem,
  RuleEngineInput,
  RuleEvaluationResult,
  SpecCategory,
  StandardsSummary,
  StaffRoleDuty,
  StdConstructionSpec,
  StdMaterialSpec,
  StdMepTestSpec,
  UserRole,
} from "../types/plan";
import {
  approveDraftOffline,
  createDraftOffline,
  downloadExportOffline,
  draftConstructionOffline,
  evaluateRulesOffline,
  exportDraftOffline,
  getStandardsSummaryOffline,
  listDraftsOffline,
  matchBoqOffline,
  polishOverviewOffline,
  runQaOffline,
  updateReviewCommentsOffline,
} from "./offlineEngine";

const API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const BASE = `${API_ORIGIN}/api/plan-generator`;
const HEALTH_URL = `${API_ORIGIN}/health`;

export type ApiMode = "detecting" | "live" | "offline";

let detectedMode: ApiMode = "detecting";
let probePromise: Promise<"live" | "offline"> | null = null;
let cachedRuleInputForOffline: RuleEngineInput | null = null;
let cachedOverviewForOffline: ProjectOverview | null = null;

async function ensureMode(): Promise<"live" | "offline"> {
  if (detectedMode !== "detecting") return detectedMode;
  if (!probePromise) {
    probePromise = (async () => {
      try {
        const controller = new AbortController();
        const timer = window.setTimeout(() => controller.abort(), 15000);
        const resp = await fetch(HEALTH_URL, { signal: controller.signal });
        window.clearTimeout(timer);
        if (resp.ok) {
          const json = await resp.json();
          if (json && json.status === "ok") {
            detectedMode = "live";
            return "live";
          }
        }
      } catch {
        // Backend unreachable -> gracefully switch to Netlify offline engine
      }
      detectedMode = "offline";
      return "offline";
    })();
  }
  return probePromise;
}

async function apiFetch<T>(
  path: string,
  role: UserRole,
  options: RequestInit = {}
): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-User-Role": role,
      ...(options.headers || {}),
    },
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = await resp.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return (await resp.json()) as T;
}

export const planApi = {
  detectBackendMode(): Promise<"live" | "offline"> {
    return ensureMode();
  },

  async getStandardsSummary(role: UserRole): Promise<StandardsSummary> {
    if ((await ensureMode()) === "offline") {
      return getStandardsSummaryOffline(role);
    }
    return apiFetch<StandardsSummary>("/standards/summary", role);
  },

  async seedStandards(role: UserRole, clearExisting = false): Promise<Record<string, number>> {
    if ((await ensureMode()) === "offline") {
      const s = getStandardsSummaryOffline(role);
      return {
        material_specs: s.material_specs,
        construction_specs: s.construction_specs,
        mep_test_specs: s.mep_test_specs,
      };
    }
    return apiFetch<Record<string, number>>(
      `/standards/seed?clear_existing=${clearExisting}`,
      role,
      { method: "POST" }
    );
  },

  async evaluateRules(role: UserRole, input: RuleEngineInput): Promise<RuleEvaluationResult> {
    cachedRuleInputForOffline = input;
    if ((await ensureMode()) === "offline") {
      return evaluateRulesOffline(role, input);
    }
    return apiFetch<RuleEvaluationResult>("/rules/evaluate", role, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async createConfig(
    role: UserRole,
    payload: {
      project_id: number;
      budget_amount: string;
      project_type: ProjectType;
      has_pcm: boolean;
      has_mep_equipment: boolean;
      include_audit_chapter: boolean | null;
      include_ext_chapters: ExtChaptersConfig;
      overview: ProjectOverview;
    }
  ): Promise<{ id: number }> {
    cachedRuleInputForOffline = {
      budget_amount: payload.budget_amount,
      project_type: payload.project_type,
      has_pcm: payload.has_pcm,
      has_mep_equipment: payload.has_mep_equipment,
      include_audit_chapter: payload.include_audit_chapter,
      include_ext_chapters: payload.include_ext_chapters,
    };
    cachedOverviewForOffline = payload.overview;
    if ((await ensureMode()) === "offline") {
      return { id: 1 };
    }
    return apiFetch<{ id: number }>("/configs", role, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async matchBoq(role: UserRole, items: BoqItemInput[]): Promise<BoqMatchSummary> {
    if ((await ensureMode()) === "offline") {
      return matchBoqOffline(role, items);
    }
    return apiFetch<BoqMatchSummary>("/boq/match", role, {
      method: "POST",
      body: JSON.stringify(items),
    });
  },

  async previewQa(
    role: UserRole,
    rule_input: RuleEngineInput,
    render_payload: PlanRenderPayload,
    known_other_project_tokens: string[]
  ): Promise<QaPreviewResponse> {
    if ((await ensureMode()) === "offline") {
      return runQaOffline(role, rule_input, render_payload, known_other_project_tokens);
    }
    return apiFetch<QaPreviewResponse>("/qa/validate-preview", role, {
      method: "POST",
      body: JSON.stringify({
        rule_input,
        render_payload,
        known_other_project_tokens,
      }),
    });
  },

  async polishOverview(
    role: UserRole,
    overview: ProjectOverview,
    raw_site_notes: string,
    known_other_project_tokens: string[]
  ): Promise<LlmPolishOverviewResponse> {
    if ((await ensureMode()) === "offline") {
      return polishOverviewOffline(role);
    }
    return apiFetch<LlmPolishOverviewResponse>("/ai/polish-overview", role, {
      method: "POST",
      body: JSON.stringify({
        overview,
        raw_site_notes,
        known_other_project_tokens,
      }),
    });
  },

  async draftSpecialConstructionSpecs(
    role: UserRole,
    payload: {
      item_no: string;
      pcces_code: string;
      work_item_name: string;
      description: string;
      category: SpecCategory;
      is_concealed_or_critical: boolean;
      project_context: string;
    }
  ): Promise<LlmDraftConstructionResponse> {
    if ((await ensureMode()) === "offline") {
      return draftConstructionOffline(role);
    }
    return apiFetch<LlmDraftConstructionResponse>("/ai/draft-construction-specs", role, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async createDraft(
    role: UserRole,
    payload: {
      config_id: number;
      version_no: number;
      submission_date: string;
      cover_config?: CoverPageConfig;
      approval_sheet?: ApprovalSheetConfig;
      boq_items: BoqItemInput[];
      staff_duties: StaffRoleDuty[];
      review_comments: ReviewCommentItem[];
      material_specs: StdMaterialSpec[];
      construction_specs: StdConstructionSpec[];
      mep_test_specs: StdMepTestSpec[];
      created_by: string;
    }
  ): Promise<PlanDraftRead> {
    if ((await ensureMode()) === "offline") {
      if (!cachedRuleInputForOffline || !cachedOverviewForOffline) {
        throw new Error("請先於步驟 1 完成設定。");
      }
      return createDraftOffline(role, cachedRuleInputForOffline, {
        version_no: payload.version_no,
        status: "草稿",
        submission_date: payload.submission_date,
        overview: cachedOverviewForOffline,
        cover_config: payload.cover_config,
        approval_sheet: payload.approval_sheet,
        boq_items: payload.boq_items,
        staff_duties: payload.staff_duties,
        review_comments: payload.review_comments,
        material_specs: payload.material_specs,
        construction_specs: payload.construction_specs,
        mep_test_specs: payload.mep_test_specs,
      });
    }
    return apiFetch<PlanDraftRead>("/drafts", role, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async listDrafts(role: UserRole, projectId?: number): Promise<PlanDraftRead[]> {
    if ((await ensureMode()) === "offline") {
      return listDraftsOffline(role);
    }
    const q = projectId !== undefined ? `?project_id=${projectId}` : "";
    return apiFetch<PlanDraftRead[]>(`/drafts${q}`, role);
  },

  async runDraftQa(
    role: UserRole,
    draftId: number,
    knownTokens: string[]
  ): Promise<{ id: number; error_count: number; warning_count: number }> {
    if ((await ensureMode()) === "offline") {
      const d = listDraftsOffline(role).find((x) => x.id === draftId);
      const rp = d?.snapshot_json.render_payload;
      if (!rp || !cachedRuleInputForOffline) {
        return { id: draftId, error_count: 0, warning_count: 0 };
      }
      const qa = runQaOffline(role, cachedRuleInputForOffline, rp, knownTokens);
      return { id: draftId, error_count: qa.error_count, warning_count: qa.warning_count };
    }
    return apiFetch<{ id: number; error_count: number; warning_count: number }>(
      `/drafts/${draftId}/qa`,
      role,
      {
        method: "POST",
        body: JSON.stringify({ known_other_project_tokens: knownTokens }),
      }
    );
  },

  async updateReviewComments(
    role: UserRole,
    draftId: number,
    review_comments: ReviewCommentItem[],
    status?: DraftStatus
  ): Promise<PlanDraftRead> {
    if ((await ensureMode()) === "offline") {
      return updateReviewCommentsOffline(role, draftId, review_comments, status);
    }
    return apiFetch<PlanDraftRead>(`/drafts/${draftId}/review-comments`, role, {
      method: "PATCH",
      body: JSON.stringify({ review_comments, status }),
    });
  },

  async exportDraft(role: UserRole, draftId: number): Promise<PlanExportResponse> {
    if ((await ensureMode()) === "offline") {
      return exportDraftOffline(role, draftId);
    }
    return apiFetch<PlanExportResponse>(`/drafts/${draftId}/export`, role, {
      method: "POST",
    });
  },

  async approveDraft(
    role: UserRole,
    draftId: number,
    approved_by: string,
    known_other_project_tokens: string[]
  ): Promise<PlanApprovalSyncResponse> {
    if ((await ensureMode()) === "offline") {
      return approveDraftOffline(role, draftId, approved_by, known_other_project_tokens);
    }
    return apiFetch<PlanApprovalSyncResponse>(`/drafts/${draftId}/approve`, role, {
      method: "POST",
      body: JSON.stringify({ approved_by, known_other_project_tokens }),
    });
  },

  async getControlRegisters(
    role: UserRole,
    projectId: number
  ): Promise<ProjectControlRegistersResponse> {
    return apiFetch<ProjectControlRegistersResponse>(
      `/projects/${projectId}/control-registers`,
      role
    );
  },

  async downloadExportFile(
    role: UserRole,
    draftId: number,
    fmt: "docx" | "odt" | "pdf"
  ): Promise<void> {
    if ((await ensureMode()) === "offline") {
      downloadExportOffline(role, draftId, fmt);
      return;
    }
    const resp = await fetch(`${BASE}/drafts/${draftId}/download/${fmt}`, {
      headers: { "X-User-Role": role },
    });
    if (!resp.ok) {
      throw new Error(`下載 ${fmt.toUpperCase()} 失敗（HTTP ${resp.status}）`);
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `supervision_plan_draft${draftId}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpenCheck,
  ChevronLeft,
  ChevronRight,
  Database,
  RotateCcw,
  Shield,
} from "lucide-react";
import { planApi } from "./api/planApi";
import { Step1Config } from "./components/Step1Config";
import { Step2CoverApproval } from "./components/Step2CoverApproval";
import { Step2BoqMatch } from "./components/Step2BoqMatch";
import { Step3Standards } from "./components/Step3Standards";
import { Step4QaCheck } from "./components/Step4QaCheck";
import { Step5ExportRevision } from "./components/Step5ExportRevision";
import {
  DEFAULT_APPROVAL_SHEET,
  DEFAULT_COVER_CONFIG,
  DEFAULT_REVIEW_COMMENTS,
  DEFAULT_STAFF_DUTIES,
  SAMPLE_BOQ_ITEMS,
  SAMPLE_OVERVIEW,
  SAMPLE_RULE_INPUT,
} from "./data/sampleProject";
import type {
  ApprovalSheetConfig,
  BoqItemInput,
  BoqMatchSummary,
  CoverPageConfig,
  DraftStatus,
  PlanDraftRead,
  PlanExportResponse,
  PlanRenderPayload,
  ProjectControlRegistersResponse,
  ProjectOverview,
  QaPreviewResponse,
  ReviewCommentItem,
  RuleEngineInput,
  RuleEvaluationResult,
  StaffRoleDuty,
  StandardsSummary,
  StdConstructionSpec,
  StdMaterialSpec,
  StdMepTestSpec,
  UserRole,
} from "./types/plan";

const STEPS = [
  { id: 1, title: "基本設定與法規", subtitle: "四維規則・第1章概要" },
  { id: 2, title: "封面與核章表", subtitle: "標楷體封面・送審核章表" },
  { id: 3, title: "PCCES 工項比對", subtitle: "雙重比對・機電偵測" },
  { id: 4, title: "標準與停留點微調", subtitle: "表7.2/7.3 同源編輯" },
  { id: 5, title: "QA 防呆檢核", subtitle: "紅黃燈五大禁忌掃描" },
  { id: 6, title: "修訂匯出與核定", subtitle: "標楷體三格式・回寫總表" },
];

const ROLE_OPTIONS: { value: UserRole; label: string }[] = [
  { value: "supervision_manager", label: "監造主管（可編修／核定）" },
  { value: "site_supervisor", label: "現場監造（可編修／匯出）" },
  { value: "owner", label: "業主（唯讀檢視／核定）" },
  { value: "admin", label: "系統管理員（全權限）" },
  { value: "contractor", label: "承商（無權存取測試）" },
];

export default function App() {
  const [role, setRole] = useState<UserRole>("supervision_manager");
  const [step, setStep] = useState<number>(1);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [standardsSummary, setStandardsSummary] = useState<StandardsSummary | null>(null);

  // Core Wizard State
  const [ruleInput, setRuleInput] = useState<RuleEngineInput>(SAMPLE_RULE_INPUT);
  const [overview, setOverview] = useState<ProjectOverview>(SAMPLE_OVERVIEW);
  const [coverConfig, setCoverConfig] = useState<CoverPageConfig>(DEFAULT_COVER_CONFIG);
  const [approvalSheet, setApprovalSheet] =
    useState<ApprovalSheetConfig>(DEFAULT_APPROVAL_SHEET);
  const [ruleResult, setRuleResult] = useState<RuleEvaluationResult | null>(null);
  const [ruleLoading, setRuleLoading] = useState(false);

  const [boqItems, setBoqItems] = useState<BoqItemInput[]>(SAMPLE_BOQ_ITEMS);
  const [matchSummary, setMatchSummary] = useState<BoqMatchSummary | null>(null);
  const [matching, setMatching] = useState(false);

  const [materialSpecs, setMaterialSpecs] = useState<StdMaterialSpec[]>([]);
  const [constructionSpecs, setConstructionSpecs] = useState<StdConstructionSpec[]>([]);
  const [mepTestSpecs, setMepTestSpecs] = useState<StdMepTestSpec[]>([]);
  const [staffDuties, setStaffDuties] = useState<StaffRoleDuty[]>(DEFAULT_STAFF_DUTIES);

  const [knownOtherTokensText, setKnownOtherTokensText] = useState("");
  const [qaResult, setQaResult] = useState<QaPreviewResponse | null>(null);
  const [qaLoading, setQaLoading] = useState(false);

  const [versionNo, setVersionNo] = useState<number>(1);
  const [submissionDate, setSubmissionDate] = useState<string>(
    new Date().toISOString().slice(0, 10)
  );
  const [reviewComments, setReviewComments] =
    useState<ReviewCommentItem[]>(DEFAULT_REVIEW_COMMENTS);
  const [savedDrafts, setSavedDrafts] = useState<PlanDraftRead[]>([]);
  const [activeDraft, setActiveDraft] = useState<PlanDraftRead | null>(null);
  const [exportResult, setExportResult] = useState<PlanExportResponse | null>(null);
  const [exporting, setExporting] = useState(false);
  const [approving, setApproving] = useState(false);
  const [syncedRegisters, setSyncedRegisters] =
    useState<ProjectControlRegistersResponse | null>(null);
  const [apiMode, setApiMode] = useState<"detecting" | "live" | "offline">("detecting");

  const canEdit =
    role === "admin" || role === "supervision_manager" || role === "site_supervisor";
  const canApprove =
    role === "admin" || role === "supervision_manager" || role === "owner";
  const canView = canEdit || role === "owner";

  // Ensure standard library is seeded and fetch summary + saved drafts
  const initBackendData = useCallback(async () => {
    const mode = await planApi.detectBackendMode();
    setApiMode(mode);
    if (!canView) {
      setBannerError("承商角色無權存取監造計畫書編撰模組（RBAC HTTP 403）。");
      return;
    }
    setBannerError(null);
    try {
      let summary = await planApi.getStandardsSummary(role);
      if (summary.construction_work_items === 0 && canEdit) {
        await planApi.seedStandards(role, false);
        summary = await planApi.getStandardsSummary(role);
      }
      setStandardsSummary(summary);
      const drafts = await planApi.listDrafts(role, 101);
      setSavedDrafts(drafts);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "無法連線後端 API");
    }
  }, [role, canEdit, canView]);

  useEffect(() => {
    void initBackendData();
  }, [initBackendData]);

  // Live 4D Rule Engine Evaluation whenever ruleInput changes
  useEffect(() => {
    if (!canView) return;
    let cancelled = false;
    setRuleLoading(true);
    planApi
      .evaluateRules(role, ruleInput)
      .then((res) => {
        if (!cancelled) {
          setRuleResult(res);
          setBannerError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setBannerError(err instanceof Error ? err.message : "規則評估失敗");
        }
      })
      .finally(() => {
        if (!cancelled) setRuleLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [role, ruleInput, canView]);

  const handleRunMatch = async () => {
    setMatching(true);
    setBannerError(null);
    try {
      const res = await planApi.matchBoq(role, boqItems);
      setMatchSummary(res);
      setMaterialSpecs(res.material_specs);
      setConstructionSpecs(res.construction_specs);
      setMepTestSpecs(res.mep_test_specs);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "PCCES 工項比對失敗");
    } finally {
      setMatching(false);
    }
  };

  const buildRenderPayload = (): PlanRenderPayload => ({
    version_no: versionNo,
    status: "草稿",
    submission_date: submissionDate,
    overview,
    cover_config: coverConfig,
    approval_sheet: approvalSheet,
    boq_items: boqItems,
    staff_duties: staffDuties,
    review_comments: reviewComments,
    material_specs: materialSpecs,
    construction_specs: constructionSpecs,
    mep_test_specs: mepTestSpecs,
  });

  const parseKnownTokens = () =>
    knownOtherTokensText
      .split(/[,，\n]/)
      .map((t) => t.trim())
      .filter(Boolean);

  const handleRunQa = async () => {
    setQaLoading(true);
    setBannerError(null);
    try {
      const res = await planApi.previewQa(
        role,
        ruleInput,
        buildRenderPayload(),
        parseKnownTokens()
      );
      setQaResult(res);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "QA 防呆檢核失敗");
    } finally {
      setQaLoading(false);
    }
  };

  const handleSaveAndExport = async () => {
    setExporting(true);
    setBannerError(null);
    try {
      const cfg = await planApi.createConfig(role, {
        project_id: 101,
        budget_amount: ruleInput.budget_amount,
        project_type: ruleInput.project_type,
        has_pcm: ruleInput.has_pcm,
        has_mep_equipment: ruleInput.has_mep_equipment,
        include_audit_chapter: ruleInput.include_audit_chapter,
        include_ext_chapters: ruleInput.include_ext_chapters,
        overview,
      });
      const draft = await planApi.createDraft(role, {
        config_id: cfg.id,
        version_no: versionNo,
        submission_date: submissionDate,
        cover_config: coverConfig,
        approval_sheet: approvalSheet,
        boq_items: boqItems,
        staff_duties: staffDuties,
        review_comments: reviewComments,
        material_specs: materialSpecs,
        construction_specs: constructionSpecs,
        mep_test_specs: mepTestSpecs,
        created_by: role,
      });
      const qaReport = await planApi.runDraftQa(role, draft.id, parseKnownTokens());
      const exp = await planApi.exportDraft(role, draft.id);

      setActiveDraft(draft);
      setExportResult(exp);
      setQaResult((prev) =>
        prev
          ? {
              ...prev,
              error_count: qaReport.error_count,
              warning_count: qaReport.warning_count,
              passed: qaReport.error_count === 0,
            }
          : null
      );
      const updatedList = await planApi.listDrafts(role, 101);
      setSavedDrafts(updatedList);
      setVersionNo((v) => v + 1);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "匯出失敗");
    } finally {
      setExporting(false);
    }
  };

  const handleUpdateDraftComments = async (draftId: number, status: DraftStatus) => {
    setBannerError(null);
    try {
      const updated = await planApi.updateReviewComments(role, draftId, reviewComments, status);
      setActiveDraft(updated);
      const list = await planApi.listDrafts(role, 101);
      setSavedDrafts(list);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "更新版次狀態失敗");
    }
  };

  const handleApproveDraft = async (draftId: number) => {
    setApproving(true);
    setBannerError(null);
    try {
      const res = await planApi.approveDraft(role, draftId, role, parseKnownTokens());
      setSyncedRegisters(res.registers);
      const list = await planApi.listDrafts(role, 101);
      setSavedDrafts(list);
      const approved = list.find((d) => d.id === draftId) || null;
      if (approved) setActiveDraft(approved);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : "核定定版失敗");
    } finally {
      setApproving(false);
    }
  };

  const resetToSample = () => {
    setRuleInput(SAMPLE_RULE_INPUT);
    setOverview(SAMPLE_OVERVIEW);
    setCoverConfig(DEFAULT_COVER_CONFIG);
    setApprovalSheet(DEFAULT_APPROVAL_SHEET);
    setBoqItems(SAMPLE_BOQ_ITEMS);
    setStaffDuties(DEFAULT_STAFF_DUTIES);
    setReviewComments(DEFAULT_REVIEW_COMMENTS);
    setMatchSummary(null);
    setQaResult(null);
    setStep(1);
  };

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header Bar */}
      <header className="bg-[#143656] text-white sticky top-0 z-30 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <BookOpenCheck className="w-6 h-6 text-sky-300 shrink-0" />
            <div>
              <h1 className="text-base sm:text-lg font-bold tracking-tight leading-tight">
                公共工程監造計畫書生成系統
              </h1>
              <p className="text-[11px] text-sky-200">
                PCC 101.12 ODF 綱要・四維法規規則引擎・表 7.2／7.3 單一資料源
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            {apiMode !== "detecting" && (
              <span
                className={`inline-flex items-center gap-1 px-2 py-1 rounded text-[11px] font-semibold ${
                  apiMode === "live"
                    ? "bg-emerald-500/20 text-emerald-100 border border-emerald-400/30"
                    : "bg-amber-500/20 text-amber-100 border border-amber-300/40"
                }`}
              >
                {apiMode === "live"
                  ? "● FastAPI 後端已連線"
                  : "● 離線示範模式（32工項內建）"}
              </span>
            )}
            {standardsSummary && (
              <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white/10 text-sky-100">
                <Database className="w-3.5 h-3.5" />
                標準庫：{standardsSummary.construction_work_items} 工項／
                {standardsSummary.material_specs} 材料／{standardsSummary.mep_test_specs} 機電
              </span>
            )}
            <div className="flex items-center gap-1.5 bg-white/10 px-2.5 py-1 rounded">
              <Shield className="w-3.5 h-3.5 text-amber-300" />
              <select
                id="rbac-role-select"
                aria-label="切換 RBAC 使用者角色"
                value={role}
                onChange={(e) => setRole(e.target.value as UserRole)}
                className="bg-transparent text-white text-xs font-medium focus:outline-none cursor-pointer"
              >
                {ROLE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value} className="text-slate-900">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={resetToSample}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-white/15 hover:bg-white/25 text-white text-xs cursor-pointer transition"
              title="重設並載入種豬舍二期示範標案"
            >
              <RotateCcw className="w-3.5 h-3.5" /> 載入示範案
            </button>
          </div>
        </div>
      </header>

      {/* 6-Step Wizard Stepper */}
      <nav
        aria-label="監造計畫書六步驟編撰流程"
        className="bg-white border-b border-slate-200"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3">
          <ol className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
            {STEPS.map((s) => {
              const active = step === s.id;
              const completed = step > s.id;
              return (
                <li key={s.id}>
                  <button
                    id={`wizard-step-${s.id}`}
                    type="button"
                    onClick={() => setStep(s.id)}
                    className={`w-full text-left px-3 py-2 rounded-lg border transition cursor-pointer ${
                      active
                        ? "bg-[#EEF4FA] border-[#143656] text-[#143656]"
                        : completed
                        ? "bg-white border-emerald-200 text-slate-700 hover:bg-slate-50"
                        : "bg-white border-slate-200 text-slate-500 hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`w-5 h-5 rounded-full text-[11px] font-bold inline-flex items-center justify-center shrink-0 ${
                          active
                            ? "bg-[#143656] text-white"
                            : completed
                            ? "bg-emerald-600 text-white"
                            : "bg-slate-200 text-slate-600"
                        }`}
                      >
                        {s.id}
                      </span>
                      <span className="text-xs font-bold truncate">{s.title}</span>
                    </div>
                    <div className="text-[11px] text-slate-500 mt-0.5 pl-6 truncate">
                      {s.subtitle}
                    </div>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      </nav>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-4">
        {bannerError && (
          <div className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-800 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{bannerError}</span>
          </div>
        )}

        {!canView ? (
          <div className="eng-card p-10 text-center space-y-2">
            <h2 className="text-base font-bold text-slate-800">權限不足（RBAC 控管）</h2>
            <p className="text-xs text-slate-500">
              目前角色為「承商」，依系統權限規範無法檢視或編修監造計畫書。請於右上角切換為監造主管、現場監造或業主角色。
            </p>
          </div>
        ) : (
          <>
            {step === 1 && (
              <Step1Config
                role={role}
                canEdit={canEdit}
                ruleInput={ruleInput}
                overview={overview}
                ruleResult={ruleResult}
                ruleLoading={ruleLoading}
                onChangeRuleInput={setRuleInput}
                onChangeOverview={setOverview}
              />
            )}

            {step === 2 && (
              <Step2CoverApproval
                canEdit={canEdit}
                overview={overview}
                versionNo={versionNo}
                submissionDate={submissionDate}
                coverConfig={coverConfig}
                approvalSheet={approvalSheet}
                onChangeOverview={setOverview}
                onChangeCoverConfig={setCoverConfig}
                onChangeApprovalSheet={setApprovalSheet}
              />
            )}

            {step === 3 && (
              <Step2BoqMatch
                role={role}
                canEdit={canEdit}
                boqItems={boqItems}
                matchSummary={matchSummary}
                matching={matching}
                hasMepEnabled={ruleInput.has_mep_equipment}
                projectName={overview.project_name}
                onChangeBoqItems={setBoqItems}
                onRunMatch={handleRunMatch}
                onEnableMepFlag={() =>
                  setRuleInput((prev) => ({ ...prev, has_mep_equipment: true }))
                }
                onAdoptAiConstructionSpecs={(newSpecs) =>
                  setConstructionSpecs((prev) => [...prev, ...newSpecs])
                }
              />
            )}

            {step === 4 && (
              <Step3Standards
                canEdit={canEdit}
                enableChapter6={Boolean(ruleResult?.enable_chapter_6)}
                constructionSpecs={constructionSpecs}
                materialSpecs={materialSpecs}
                mepTestSpecs={mepTestSpecs}
                staffDuties={staffDuties}
                onChangeConstructionSpecs={setConstructionSpecs}
                onChangeMaterialSpecs={setMaterialSpecs}
                onChangeStaffDuties={setStaffDuties}
              />
            )}

            {step === 5 && (
              <Step4QaCheck
                canEdit={canEdit}
                qaResult={qaResult}
                qaLoading={qaLoading}
                knownOtherTokensText={knownOtherTokensText}
                onChangeKnownOtherTokensText={setKnownOtherTokensText}
                onRunQa={handleRunQa}
                onJumpToStep={setStep}
              />
            )}

            {step === 6 && (
              <Step5ExportRevision
                role={role}
                canEdit={canEdit}
                canApprove={canApprove}
                versionNo={versionNo}
                submissionDate={submissionDate}
                reviewComments={reviewComments}
                savedDrafts={savedDrafts}
                activeDraft={activeDraft}
                exportResult={exportResult}
                exporting={exporting}
                approving={approving}
                syncedRegisters={syncedRegisters}
                qaErrorCount={qaResult ? qaResult.error_count : null}
                onChangeVersionNo={setVersionNo}
                onChangeSubmissionDate={setSubmissionDate}
                onChangeReviewComments={setReviewComments}
                onSaveAndExport={handleSaveAndExport}
                onUpdateDraftComments={handleUpdateDraftComments}
                onApproveDraft={handleApproveDraft}
              />
            )}
          </>
        )}
      </main>

      {/* Bottom Wizard Navigation Footer */}
      <footer className="bg-white border-t border-slate-200 py-3">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between">
          <button
            type="button"
            disabled={step === 1}
            onClick={() => setStep((s) => Math.max(1, s - 1))}
            className="eng-btn-secondary"
          >
            <ChevronLeft className="w-4 h-4" /> 上一步
          </button>
          <span className="text-xs text-slate-500">
            步驟 {step} ／ {STEPS.length} — {STEPS[step - 1].title}
          </span>
          <button
            type="button"
            disabled={step === STEPS.length}
            onClick={() => setStep((s) => Math.min(STEPS.length, s + 1))}
            className="eng-btn-primary"
          >
            下一步 <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </footer>
    </div>
  );
}

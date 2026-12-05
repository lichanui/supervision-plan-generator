import { useMemo, useState } from "react";
import {
  CheckCircle2,
  Download,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  GitCompare,
  Lock,
  Plus,
  Stamp,
  Trash2,
} from "lucide-react";
import { planApi } from "../api/planApi";
import type {
  DraftStatus,
  PlanDraftRead,
  PlanExportResponse,
  ProjectControlRegistersResponse,
  ReviewCommentItem,
  UserRole,
} from "../types/plan";

interface Step5ExportRevisionProps {
  role: UserRole;
  canEdit: boolean;
  canApprove: boolean;
  versionNo: number;
  submissionDate: string;
  reviewComments: ReviewCommentItem[];
  savedDrafts: PlanDraftRead[];
  activeDraft: PlanDraftRead | null;
  exportResult: PlanExportResponse | null;
  exporting: boolean;
  approving: boolean;
  syncedRegisters: ProjectControlRegistersResponse | null;
  qaErrorCount: number | null;
  onChangeVersionNo: (v: number) => void;
  onChangeSubmissionDate: (d: string) => void;
  onChangeReviewComments: (next: ReviewCommentItem[]) => void;
  onSaveAndExport: () => Promise<void>;
  onUpdateDraftComments: (draftId: number, status: DraftStatus) => Promise<void>;
  onApproveDraft: (draftId: number) => Promise<void>;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function Step5ExportRevision({
  role,
  canEdit,
  canApprove,
  versionNo,
  submissionDate,
  reviewComments,
  savedDrafts,
  activeDraft,
  exportResult,
  exporting,
  approving,
  syncedRegisters,
  qaErrorCount,
  onChangeVersionNo,
  onChangeSubmissionDate,
  onChangeReviewComments,
  onSaveAndExport,
  onUpdateDraftComments,
  onApproveDraft,
}: Step5ExportRevisionProps) {
  const [dlError, setDlError] = useState<string | null>(null);
  const [diffBaseId, setDiffBaseId] = useState<number | "">("");
  const [diffTargetId, setDiffTargetId] = useState<number | "">("");
  const [regTab, setRegTab] = useState<"plan" | "material" | "test" | "hp" | "tpl">("plan");

  const addCommentRow = () => {
    onChangeReviewComments([
      ...reviewComments,
      {
        seq: String(reviewComments.length + 1),
        location: "第 7 章表 7.2",
        comment: "",
        response: "",
        note: `第 ${versionNo} 版修訂`,
      },
    ]);
  };

  const handleDownload = async (fmt: "docx" | "odt" | "pdf") => {
    if (!activeDraft) return;
    setDlError(null);
    try {
      await planApi.downloadExportFile(role, activeDraft.id, fmt);
    } catch (err) {
      setDlError(err instanceof Error ? err.message : "檔案下載失敗");
    }
  };

  const diffSummary = useMemo(() => {
    if (savedDrafts.length < 2) return null;
    const target =
      savedDrafts.find((d) => d.id === diffTargetId) || savedDrafts[0];
    const base =
      savedDrafts.find((d) => d.id === diffBaseId) ||
      savedDrafts.find((d) => d.id !== target.id);
    if (!base || !target) return null;

    const baseRp = base.snapshot_json?.render_payload;
    const targetRp = target.snapshot_json?.render_payload;
    const baseCh = base.snapshot_json?.rule_evaluation?.enabled_chapter_nos || [];
    const targetCh = target.snapshot_json?.rule_evaluation?.enabled_chapter_nos || [];

    const baseWorks = new Set((baseRp?.construction_specs || []).map((s) => s.work_item_name));
    const targetWorks = new Set((targetRp?.construction_specs || []).map((s) => s.work_item_name));
    const addedWorks = [...targetWorks].filter((w) => !baseWorks.has(w));
    const removedWorks = [...baseWorks].filter((w) => !targetWorks.has(w));

    const baseHps = (baseRp?.construction_specs || []).filter((s) => s.is_hold_point).length;
    const targetHps = (targetRp?.construction_specs || []).filter((s) => s.is_hold_point).length;

    return {
      base,
      target,
      addedChapters: targetCh.filter((c) => !baseCh.includes(c)),
      removedChapters: baseCh.filter((c) => !targetCh.includes(c)),
      addedWorks,
      removedWorks,
      baseHps,
      targetHps,
      baseComments: base.review_comments_json?.length || 0,
      targetComments: target.review_comments_json?.length || 0,
    };
  }, [savedDrafts, diffBaseId, diffTargetId]);

  return (
    <div className="space-y-5">
      {/* Export Control & Tri-format Download */}
      <section className="eng-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <FileCheck2 className="w-5 h-5 text-[#143656]" />
            <div>
              <h2 className="text-base font-bold text-[#143656]">
                版次快照保存與 .docx／.odt／.pdf 三格式一次匯出
              </h2>
              <p className="text-xs text-slate-500">
                自動以 docxtpl＋python-docx 渲染直橫混排母版與 300 DPI 圖表，並透過 LibreOffice 無頭模式同步轉出政府 ODF 及 PDF
              </p>
            </div>
          </div>

          <button
            id="btn-save-and-export"
            type="button"
            disabled={!canEdit || exporting}
            onClick={onSaveAndExport}
            className="eng-btn-primary"
          >
            <Download className="w-4 h-4" />
            {exporting ? "渲染直橫混排並轉檔三格式中..." : `產出第 ${versionNo} 版三格式計畫書`}
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label htmlFor="draft-version-no" className="block text-xs font-semibold text-slate-700 mb-1">
              提報版次（第 N 版）
            </label>
            <input
              id="draft-version-no"
              type="number"
              min={1}
              disabled={!canEdit}
              className="eng-input font-mono"
              value={versionNo}
              onChange={(e) => onChangeVersionNo(Math.max(1, Number(e.target.value) || 1))}
            />
          </div>
          <div>
            <label htmlFor="draft-sub-date" className="block text-xs font-semibold text-slate-700 mb-1">
              提報日期
            </label>
            <input
              id="draft-sub-date"
              type="date"
              disabled={!canEdit}
              className="eng-input font-mono"
              value={submissionDate}
              onChange={(e) => onChangeSubmissionDate(e.target.value)}
            />
          </div>
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
            <div className="text-slate-500">最近一次 QA 檢核狀態</div>
            <div className="font-bold mt-1">
              {qaErrorCount === null ? (
                <span className="text-slate-600">匯出時將自動同步執行並留存報告</span>
              ) : qaErrorCount === 0 ? (
                <span className="text-emerald-700">0 Error（符合送審標準）</span>
              ) : (
                <span className="text-red-700">{qaErrorCount} 件 Error（可匯出草稿但不可核定）</span>
              )}
            </div>
          </div>
        </div>

        {/* Download Cards */}
        {exportResult && activeDraft && (
          <div className="p-4 rounded-lg bg-[#EEF4FA] border border-[#C9DCEF] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-sm font-bold text-[#143656]">
                第 {exportResult.version_no} 版匯出完成（草稿 #{exportResult.draft_id}・共{" "}
                {exportResult.pdf_page_count ?? "—"} 頁直橫混排）
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={!canEdit}
                  onClick={() => onUpdateDraftComments(activeDraft.id, "送審中")}
                  className="eng-btn-secondary text-xs py-1 px-2.5"
                >
                  標記為「送審中」
                </button>
                <button
                  type="button"
                  disabled={!canEdit}
                  onClick={() => onUpdateDraftComments(activeDraft.id, "修訂中")}
                  className="eng-btn-secondary text-xs py-1 px-2.5"
                >
                  標記為「修訂中」
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <button
                id="btn-download-docx"
                type="button"
                onClick={() => handleDownload("docx")}
                className="flex items-center justify-between p-3 bg-white rounded-lg border border-slate-200 hover:border-[#143656] cursor-pointer text-left transition"
              >
                <div className="flex items-center gap-2.5">
                  <FileText className="w-5 h-5 text-blue-700" />
                  <div>
                    <div className="text-xs font-bold text-slate-800">Word 編輯檔 (.docx)</div>
                    <div className="text-[11px] text-slate-500">
                      {formatBytes(exportResult.docx_size)}
                    </div>
                  </div>
                </div>
                <Download className="w-4 h-4 text-slate-500" />
              </button>

              <button
                id="btn-download-odt"
                type="button"
                onClick={() => handleDownload("odt")}
                className="flex items-center justify-between p-3 bg-white rounded-lg border border-slate-200 hover:border-[#143656] cursor-pointer text-left transition"
              >
                <div className="flex items-center gap-2.5">
                  <FileSpreadsheet className="w-5 h-5 text-emerald-700" />
                  <div>
                    <div className="text-xs font-bold text-slate-800">政府 ODF 格式 (.odt)</div>
                    <div className="text-[11px] text-slate-500">
                      {formatBytes(exportResult.odt_size)}
                    </div>
                  </div>
                </div>
                <Download className="w-4 h-4 text-slate-500" />
              </button>

              <button
                id="btn-download-pdf"
                type="button"
                onClick={() => handleDownload("pdf")}
                className="flex items-center justify-between p-3 bg-white rounded-lg border border-slate-200 hover:border-[#143656] cursor-pointer text-left transition"
              >
                <div className="flex items-center gap-2.5">
                  <FileCheck2 className="w-5 h-5 text-red-700" />
                  <div>
                    <div className="text-xs font-bold text-slate-800">送審定稿 PDF (.pdf)</div>
                    <div className="text-[11px] text-slate-500">
                      {formatBytes(exportResult.pdf_size)}・{exportResult.pdf_page_count ?? "—"} 頁
                    </div>
                  </div>
                </div>
                <Download className="w-4 h-4 text-slate-500" />
              </button>
            </div>
            {dlError && <p className="text-xs text-red-700">{dlError}</p>}
          </div>
        )}
      </section>

      {/* Table 0.2 Review Comments Editor */}
      <section className="eng-card p-5 space-y-3">
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <div>
            <h3 className="text-sm font-bold text-[#143656]">
              表 0.2 審查意見回覆與修訂紀錄對照表
            </h3>
            <p className="text-xs text-slate-500">
              將自動渲染於監造計畫書前言核章頁後方，供主辦機關或 PCM 複審逐項核對
            </p>
          </div>
          <button
            type="button"
            disabled={!canEdit}
            onClick={addCommentRow}
            className="eng-btn-secondary text-xs py-1 px-2.5"
          >
            <Plus className="w-3.5 h-3.5" /> 新增審查意見列
          </button>
        </div>

        <div className="overflow-x-auto border border-slate-200 rounded-lg">
          <table className="w-full text-xs">
            <thead className="bg-[#143656] text-white">
              <tr>
                <th className="px-2 py-2 w-14 text-center">序號</th>
                <th className="px-2 py-2 w-36 text-left">章節／圖表位置</th>
                <th className="px-2 py-2 text-left">機關／PCM 審查意見</th>
                <th className="px-2 py-2 text-left">監造單位回覆修正情形</th>
                <th className="px-2 py-2 w-28 text-left">備註</th>
                <th className="px-2 py-2 w-10 text-center">刪</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {reviewComments.map((c, idx) => (
                <tr key={idx}>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-center font-mono text-xs"
                      value={c.seq}
                      onChange={(e) =>
                        onChangeReviewComments(
                          reviewComments.map((x, i) =>
                            i === idx ? { ...x, seq: e.target.value } : x
                          )
                        )
                      }
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-xs"
                      value={c.location}
                      onChange={(e) =>
                        onChangeReviewComments(
                          reviewComments.map((x, i) =>
                            i === idx ? { ...x, location: e.target.value } : x
                          )
                        )
                      }
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-xs"
                      value={c.comment}
                      onChange={(e) =>
                        onChangeReviewComments(
                          reviewComments.map((x, i) =>
                            i === idx ? { ...x, comment: e.target.value } : x
                          )
                        )
                      }
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-xs"
                      value={c.response}
                      onChange={(e) =>
                        onChangeReviewComments(
                          reviewComments.map((x, i) =>
                            i === idx ? { ...x, response: e.target.value } : x
                          )
                        )
                      }
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-xs"
                      value={c.note}
                      onChange={(e) =>
                        onChangeReviewComments(
                          reviewComments.map((x, i) =>
                            i === idx ? { ...x, note: e.target.value } : x
                          )
                        )
                      }
                    />
                  </td>
                  <td className="p-1.5 text-center">
                    <button
                      type="button"
                      disabled={!canEdit}
                      onClick={() =>
                        onChangeReviewComments(reviewComments.filter((_, i) => i !== idx))
                      }
                      className="text-slate-400 hover:text-red-600 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Version History & Diff Comparison */}
      <section className="eng-card p-5 space-y-3">
        <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
          <GitCompare className="w-4 h-4 text-[#143656]" />
          <h3 className="text-sm font-bold text-[#143656]">
            歷史版次快照與差異對照（目前共 {savedDrafts.length} 版）
          </h3>
        </div>

        {savedDrafts.length === 0 ? (
          <p className="text-xs text-slate-500">
            尚無已儲存之計畫書版次，點選上方「產出三格式計畫書」即可保存第 1 版快照並啟用版次差異比較。
          </p>
        ) : (
          <div className="space-y-3">
            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              <table className="w-full text-xs">
                <thead className="bg-slate-100 text-slate-700 border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2 text-center">草稿 ID</th>
                    <th className="px-3 py-2 text-center">版次</th>
                    <th className="px-3 py-2 text-center">狀態</th>
                    <th className="px-3 py-2 text-center">啟用章節數</th>
                    <th className="px-3 py-2 text-center">抽查標準筆數</th>
                    <th className="px-3 py-2 text-left">建立時間</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {savedDrafts.map((d) => (
                    <tr key={d.id}>
                      <td className="px-3 py-2 text-center font-mono">#{d.id}</td>
                      <td className="px-3 py-2 text-center font-bold text-[#143656]">
                        第 {d.version_no} 版
                      </td>
                      <td className="px-3 py-2 text-center">
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                          {d.status}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-center">
                        {d.snapshot_json?.rule_evaluation?.enabled_chapter_nos?.length ?? "—"} 章
                      </td>
                      <td className="px-3 py-2 text-center">
                        {d.snapshot_json?.render_payload?.construction_specs?.length ?? 0} 筆
                      </td>
                      <td className="px-3 py-2 text-slate-500 font-mono">
                        {new Date(d.created_at).toLocaleString("zh-TW")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {diffSummary && (
              <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-2 text-xs">
                <div className="flex flex-wrap items-center gap-3">
                  <strong className="text-[#143656]">版次差異比對：</strong>
                  <select
                    className="eng-input w-auto py-1 text-xs"
                    value={diffSummary.base.id}
                    onChange={(e) => setDiffBaseId(Number(e.target.value))}
                  >
                    {savedDrafts.map((d) => (
                      <option key={d.id} value={d.id}>
                        基準：第 {d.version_no} 版 (#{d.id})
                      </option>
                    ))}
                  </select>
                  <span>→</span>
                  <select
                    className="eng-input w-auto py-1 text-xs"
                    value={diffSummary.target.id}
                    onChange={(e) => setDiffTargetId(Number(e.target.value))}
                  >
                    {savedDrafts.map((d) => (
                      <option key={d.id} value={d.id}>
                        對照：第 {d.version_no} 版 (#{d.id})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1">
                  <div className="bg-white p-2 rounded border border-slate-200">
                    <span className="text-slate-500">章節異動：</span>
                    <strong>
                      +{diffSummary.addedChapters.length} / -{diffSummary.removedChapters.length}
                    </strong>
                  </div>
                  <div className="bg-white p-2 rounded border border-slate-200">
                    <span className="text-slate-500">檢驗停留點數量：</span>
                    <strong>
                      {diffSummary.baseHps} → {diffSummary.targetHps}
                    </strong>
                  </div>
                  <div className="bg-white p-2 rounded border border-slate-200">
                    <span className="text-slate-500">審查意見回覆列數：</span>
                    <strong>
                      {diffSummary.baseComments} → {diffSummary.targetComments}
                    </strong>
                  </div>
                </div>
                {(diffSummary.addedWorks.length > 0 || diffSummary.removedWorks.length > 0) && (
                  <div className="text-slate-700">
                    新增分項：{diffSummary.addedWorks.join("、") || "無"} ｜ 移除分項：
                    {diffSummary.removedWorks.join("、") || "無"}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </section>

      {/* M6: Final Approval & Three Control Registers Sync */}
      <section className="eng-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <Stamp className="w-5 h-5 text-[#143656]" />
            <div>
              <h3 className="text-base font-bold text-[#143656]">
                核定定版並一鍵回寫三大管制總表（M6）
              </h3>
              <p className="text-xs text-slate-500">
                限監造主管、業主或系統管理員操作，且 QA Error 必須為 0；核定後自動寫入計畫書送審、材料送審、抽檢試驗三大管制總表、檢驗停留點及現場抽查範本
              </p>
            </div>
          </div>

          {!canApprove ? (
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-800 bg-amber-50 border border-amber-200 px-3 py-1.5 rounded-lg">
              <Lock className="w-3.5 h-3.5" /> 目前角色無核定權限（請切換監造主管或業主）
            </span>
          ) : (
            <button
              id="btn-approve-and-sync"
              type="button"
              disabled={
                !activeDraft ||
                activeDraft.status === "已核定" ||
                approving ||
                (qaErrorCount !== null && qaErrorCount > 0)
              }
              onClick={() => activeDraft && onApproveDraft(activeDraft.id)}
              className="inline-flex items-center gap-1.5 bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white font-semibold text-xs px-4 py-2 rounded-lg cursor-pointer transition"
            >
              <CheckCircle2 className="w-4 h-4" />
              {activeDraft?.status === "已核定"
                ? `草稿 #${activeDraft.id} 已核定定版`
                : approving
                ? "核定並回寫三大管制總表中..."
                : activeDraft
                ? `核定第 ${activeDraft.version_no} 版並回寫三大總表`
                : "請先產出至少一版草稿"}
            </button>
          )}
        </div>

        {syncedRegisters && (
          <div className="space-y-3">
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex flex-wrap items-center justify-between gap-2">
              <span>
                <strong>核定計畫書 #{syncedRegisters.supervision_plan.id}</strong>（第{" "}
                {syncedRegisters.supervision_plan.version_no} 版・核定人：
                {syncedRegisters.supervision_plan.approved_by}）已成功回寫三大管制總表與現場範本！
              </span>
              <span className="font-mono">
                {new Date(syncedRegisters.supervision_plan.approved_at).toLocaleString("zh-TW")}
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {[
                { id: "plan" as const, label: `計畫書送審總表（${syncedRegisters.plan_submissions.length}）` },
                { id: "material" as const, label: `材料送審總表（${syncedRegisters.material_submissions.length}）` },
                { id: "test" as const, label: `抽檢試驗總表（${syncedRegisters.inspection_tests.length}）` },
                { id: "hp" as const, label: `檢驗停留點（${syncedRegisters.hold_points.length}）` },
                { id: "tpl" as const, label: `表 7.3 數位範本（${syncedRegisters.checklist_templates.length}）` },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setRegTab(t.id)}
                  className={`px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                    regTab === t.id
                      ? "bg-[#143656] text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              {regTab === "plan" && (
                <table className="w-full text-xs">
                  <thead className="bg-[#143656] text-white">
                    <tr>
                      <th className="px-3 py-2 text-left">類別</th>
                      <th className="px-3 py-2 text-left">應提送計畫名稱</th>
                      <th className="px-3 py-2 text-left">提送時機</th>
                      <th className="px-3 py-2 text-left">審查依據</th>
                      <th className="px-3 py-2 text-center">狀態</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {syncedRegisters.plan_submissions.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 font-medium">{r.plan_category}</td>
                        <td className="px-3 py-2">{r.plan_name}</td>
                        <td className="px-3 py-2 text-slate-600">{r.due_timing}</td>
                        <td className="px-3 py-2 text-slate-600">{r.review_basis}</td>
                        <td className="px-3 py-2 text-center">{r.status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              {regTab === "material" && (
                <table className="w-full text-xs">
                  <thead className="bg-[#143656] text-white">
                    <tr>
                      <th className="px-3 py-2 text-center">PCCES</th>
                      <th className="px-3 py-2 text-left">材料／設備名稱</th>
                      <th className="px-3 py-2 text-left">規範標準</th>
                      <th className="px-3 py-2 text-center">取樣／廠驗</th>
                      <th className="px-3 py-2 text-center">狀態</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {syncedRegisters.material_submissions.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 text-center font-mono">{r.pcces_code_prefix}</td>
                        <td className="px-3 py-2 font-medium">{r.material_name}</td>
                        <td className="px-3 py-2 text-slate-600">{r.spec_standard}</td>
                        <td className="px-3 py-2 text-center">
                          {r.need_sampling ? "取樣" : "免取樣"} ／ {r.need_factory_inspect ? "廠驗" : "免廠驗"}
                        </td>
                        <td className="px-3 py-2 text-center">{r.status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              {regTab === "test" && (
                <table className="w-full text-xs">
                  <thead className="bg-[#143656] text-white">
                    <tr>
                      <th className="px-3 py-2 text-center">管制類型</th>
                      <th className="px-3 py-2 text-left">抽驗／試運轉項目</th>
                      <th className="px-3 py-2 text-left">時機</th>
                      <th className="px-3 py-2 text-left">頻率</th>
                      <th className="px-3 py-2 text-center">狀態</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {syncedRegisters.inspection_tests.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 text-center font-medium">{r.register_type}</td>
                        <td className="px-3 py-2">{r.item_name}</td>
                        <td className="px-3 py-2 text-slate-600">{r.test_timing}</td>
                        <td className="px-3 py-2 text-slate-600">{r.test_frequency}</td>
                        <td className="px-3 py-2 text-center">{r.status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              {regTab === "hp" && (
                <table className="w-full text-xs">
                  <thead className="bg-[#143656] text-white">
                    <tr>
                      <th className="px-3 py-2 text-left">分項工程</th>
                      <th className="px-3 py-2 text-center">階段</th>
                      <th className="px-3 py-2 text-left">檢驗停留點（＊）</th>
                      <th className="px-3 py-2 text-left">查驗時機</th>
                      <th className="px-3 py-2 text-left">量化標準</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {syncedRegisters.hold_points.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 font-medium">{r.work_item_name}</td>
                        <td className="px-3 py-2 text-center">{r.phase}</td>
                        <td className="px-3 py-2 font-semibold text-amber-900">＊{r.check_item}</td>
                        <td className="px-3 py-2 text-slate-600">{r.check_timing}</td>
                        <td className="px-3 py-2 text-slate-600">{r.standard_quantitative}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              {regTab === "tpl" && (
                <table className="w-full text-xs">
                  <thead className="bg-[#143656] text-white">
                    <tr>
                      <th className="px-3 py-2 text-left">分項施工抽查範本名稱</th>
                      <th className="px-3 py-2 text-center">版次</th>
                      <th className="px-3 py-2 text-center">同源查核項目數</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {syncedRegisters.checklist_templates.map((r) => (
                      <tr key={r.id}>
                        <td className="px-3 py-2 font-medium">{r.work_item_name} — 現場施工抽查紀錄範本</td>
                        <td className="px-3 py-2 text-center">第 {r.version_no} 版</td>
                        <td className="px-3 py-2 text-center font-mono">{r.items_json.length} 項</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

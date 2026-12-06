import { useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  ShieldCheck,
} from "lucide-react";
import type { QaFinding, QaPreviewResponse } from "../types/plan";

interface Step4QaCheckProps {
  canEdit: boolean;
  qaResult: QaPreviewResponse | null;
  qaLoading: boolean;
  knownOtherTokensText: string;
  onChangeKnownOtherTokensText: (v: string) => void;
  onRunQa: () => Promise<void>;
  onJumpToStep: (step: number) => void;
}

function targetStepForFinding(f: QaFinding): number {
  if (f.field_path.startsWith("overview.") || f.field_path.startsWith("config.")) {
    return 1;
  }
  if (f.field_path.startsWith("cover_config.") || f.field_path.startsWith("approval_sheet.")) {
    return 2;
  }
  if (f.field_path.startsWith("boq_items")) {
    return 3;
  }
  if (
    f.field_path.startsWith("construction_specs") ||
    f.field_path.startsWith("material_specs") ||
    f.field_path.startsWith("mep_test_specs") ||
    f.field_path.startsWith("staff_duties")
  ) {
    return 4;
  }
  if (f.field_path.startsWith("review_comments")) {
    return 6;
  }
  return 4;
}

export function Step4QaCheck({
  canEdit,
  qaResult,
  qaLoading,
  knownOtherTokensText,
  onChangeKnownOtherTokensText,
  onRunQa,
  onJumpToStep,
}: Step4QaCheckProps) {
  const [filter, setFilter] = useState<"all" | "error" | "warning">("all");

  const filteredFindings = (qaResult?.findings || []).filter((f) =>
    filter === "all" ? true : f.severity === filter
  );

  return (
    <div className="space-y-5">
      {/* QA Control Bar */}
      <section className="eng-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-[#143656]" />
            <div>
              <h2 className="text-base font-bold text-[#143656]">
                綱要撰寫說明與五大禁忌自動化 QA 防呆檢核
              </h2>
              <p className="text-xs text-slate-500">
                紅燈（Error）將阻擋後續定版與回寫三大管制總表；黃燈（Warning）供監造主管覆核確認
              </p>
            </div>
          </div>

          <button
            id="btn-run-qa-check"
            type="button"
            disabled={!canEdit || qaLoading}
            onClick={onRunQa}
            className="eng-btn-primary"
          >
            <ShieldCheck className="w-4 h-4" />
            {qaLoading ? "全面掃描檢核中..." : "立即執行 QA 防呆檢核"}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-8">
            <label
              htmlFor="known-other-tokens"
              className="block text-xs font-semibold text-slate-700 mb-1"
            >
              選填：前案標案名稱／機關／路名（以逗號分隔，加強他案殘留比對）
            </label>
            <input
              id="known-other-tokens"
              disabled={!canEdit}
              className="eng-input text-xs"
              value={knownOtherTokensText}
              onChange={(e) => onChangeKnownOtherTokensText(e.target.value)}
              placeholder="例如：第一期種豬舍工程, 十章建築師事務所, 中正路"
            />
          </div>
          <div className="md:col-span-4 text-xs text-slate-500">
            檢核項目：第 2 章職稱禁令、第 7 章五大禁忌、隱蔽工項停留點、他案殘留與佔位符、跨章一致性。
          </div>
        </div>
      </section>

      {/* Traffic-Light Status Summary */}
      {qaResult && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div
              className={`eng-card p-4 border-l-4 ${
                qaResult.passed ? "border-l-emerald-600" : "border-l-red-600"
              }`}
            >
              <div className="flex items-center gap-2">
                {qaResult.passed ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                ) : (
                  <AlertOctagon className="w-5 h-5 text-red-600" />
                )}
                <span className="text-xs font-semibold text-slate-600">定版放行狀態</span>
              </div>
              <div
                className={`text-lg font-bold mt-1 ${
                  qaResult.passed ? "text-emerald-700" : "text-red-700"
                }`}
              >
                {qaResult.passed ? "綠燈 PASS（可匯出與定版）" : "紅燈阻擋（請先修正 Error）"}
              </div>
            </div>

            <button
              type="button"
              onClick={() => setFilter(filter === "error" ? "all" : "error")}
              className={`eng-card p-4 text-left border-l-4 border-l-red-600 cursor-pointer transition ${
                filter === "error" ? "ring-2 ring-red-200" : ""
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-600">
                <AlertOctagon className="w-4 h-4 text-red-600" /> 紅燈錯誤（Error・阻擋定版）
              </div>
              <div className="text-2xl font-bold text-red-700 mt-1">
                {qaResult.error_count} 件
              </div>
            </button>

            <button
              type="button"
              onClick={() => setFilter(filter === "warning" ? "all" : "warning")}
              className={`eng-card p-4 text-left border-l-4 border-l-amber-500 cursor-pointer transition ${
                filter === "warning" ? "ring-2 ring-amber-200" : ""
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-600">
                <AlertTriangle className="w-4 h-4 text-amber-600" /> 黃燈提醒（Warning）
              </div>
              <div className="text-2xl font-bold text-amber-700 mt-1">
                {qaResult.warning_count} 件
              </div>
            </button>
          </div>

          {/* Findings List */}
          <section className="eng-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-[#143656]">
                檢核明細定位清單（顯示 {filteredFindings.length} / {qaResult.findings.length} 件）
              </h3>
              <div className="flex gap-1.5 text-xs">
                {(["all", "error", "warning"] as const).map((k) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setFilter(k)}
                    className={`px-2.5 py-1 rounded cursor-pointer font-medium ${
                      filter === k
                        ? "bg-[#143656] text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    }`}
                  >
                    {k === "all" ? "全部" : k === "error" ? "僅紅燈" : "僅黃燈"}
                  </button>
                ))}
              </div>
            </div>

            {filteredFindings.length === 0 ? (
              <div className="p-6 text-center rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium">
                恭喜！目前篩選範圍內無任何防呆違規項目，可直接進入步驟 6 匯出標楷體三格式文件。
              </div>
            ) : (
              <div className="divide-y divide-slate-200 border border-slate-200 rounded-lg overflow-hidden">
                {filteredFindings.map((f, idx) => (
                  <div
                    key={idx}
                    className="p-3.5 bg-white hover:bg-slate-50 flex flex-wrap items-start justify-between gap-3"
                  >
                    <div className="space-y-1 flex-1 min-w-[260px]">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <span
                          className={`px-2 py-0.5 rounded font-bold ${
                            f.severity === "error"
                              ? "bg-red-100 text-red-800"
                              : "bg-amber-100 text-amber-800"
                          }`}
                        >
                          {f.severity === "error" ? "紅燈 ERROR" : "黃燈 WARNING"}
                        </span>
                        <span className="font-mono text-[11px] text-slate-600 bg-slate-100 px-1.5 py-0.5 rounded">
                          {f.rule_code}
                        </span>
                        <span className="font-semibold text-[#143656]">{f.chapter}</span>
                        <span className="font-mono text-[11px] text-slate-500">
                          {f.field_path}
                        </span>
                      </div>
                      <p className="text-xs text-slate-800 font-medium">{f.message}</p>
                      {f.suggestion && (
                        <p className="text-xs text-slate-500">建議處置：{f.suggestion}</p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => onJumpToStep(targetStepForFinding(f))}
                      className="eng-btn-secondary text-xs py-1 px-2.5 shrink-0"
                    >
                      前往步驟 {targetStepForFinding(f)} 修正
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

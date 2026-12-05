import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Scale,
  Sparkles,
  SlidersHorizontal,
} from "lucide-react";
import { planApi } from "../api/planApi";
import type {
  LlmPolishOverviewResponse,
  ProjectOverview,
  RuleEngineInput,
  RuleEvaluationResult,
  UserRole,
} from "../types/plan";

interface Step1ConfigProps {
  role: UserRole;
  canEdit: boolean;
  ruleInput: RuleEngineInput;
  overview: ProjectOverview;
  ruleResult: RuleEvaluationResult | null;
  ruleLoading: boolean;
  onChangeRuleInput: (next: RuleEngineInput) => void;
  onChangeOverview: (next: ProjectOverview) => void;
}

const ORIENT_LABEL: Record<string, { text: string; cls: string }> = {
  portrait: { text: "A4 直向", cls: "bg-slate-100 text-slate-700" },
  landscape: { text: "A4 橫向", cls: "bg-sky-100 text-sky-800" },
  mixed_landscape_portrait: { text: "橫向＋直向", cls: "bg-amber-100 text-amber-800" },
};

export function Step1Config({
  role,
  canEdit,
  ruleInput,
  overview,
  ruleResult,
  ruleLoading,
  onChangeRuleInput,
  onChangeOverview,
}: Step1ConfigProps) {
  const [polishing, setPolishing] = useState(false);
  const [polishPreview, setPolishPreview] = useState<LlmPolishOverviewResponse | null>(null);
  const [polishError, setPolishError] = useState<string | null>(null);

  const handleBudgetChange = (raw: string) => {
    const cleaned = raw.replace(/[^\d]/g, "") || "0";
    onChangeRuleInput({ ...ruleInput, budget_amount: cleaned });
    onChangeOverview({ ...overview, contract_amount: cleaned });
  };

  const handleAiPolish = async () => {
    if (!overview.site_environment_summary.trim()) {
      setPolishError("請先於下方輸入至少 5 字工址客觀環境筆記再執行 AI 潤飾。");
      return;
    }
    setPolishing(true);
    setPolishError(null);
    setPolishPreview(null);
    try {
      const res = await planApi.polishOverview(
        role,
        overview,
        overview.site_environment_summary,
        []
      );
      setPolishPreview(res);
    } catch (err) {
      setPolishError(err instanceof Error ? err.message : "AI 潤飾呼叫失敗");
    } finally {
      setPolishing(false);
    }
  };

  const budgetNum = Number(ruleInput.budget_amount || "0");
  const isMiddleTier = budgetNum >= 10_000_000 && budgetNum < 50_000_000;

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
      {/* Left: 4D Rule Switches + Ch.1 8 Core Overview Fields */}
      <div className="xl:col-span-7 space-y-5">
        <section className="eng-card p-5">
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3 mb-4">
            <SlidersHorizontal className="w-4 h-4 text-[#143656]" />
            <h2 className="text-base font-bold text-[#143656]">
              四維法規規則與擴充章節設定
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label
                htmlFor="budget-amount"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                工程預算／契約金額（新台幣元整，Decimal 精確比對）
              </label>
              <input
                id="budget-amount"
                type="text"
                inputMode="numeric"
                disabled={!canEdit}
                className="eng-input font-mono"
                value={ruleInput.budget_amount}
                onChange={(e) => handleBudgetChange(e.target.value)}
                placeholder="例如：68500000"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                新台幣 {budgetNum.toLocaleString("zh-TW")} 元整
              </p>
            </div>

            <div>
              <label
                htmlFor="project-type"
                className="block text-xs font-semibold text-slate-700 mb-1"
              >
                工程屬性（決定 4 選 1 權責分工表）
              </label>
              <select
                id="project-type"
                disabled={!canEdit}
                className="eng-input"
                value={ruleInput.project_type}
                onChange={(e) =>
                  onChangeRuleInput({
                    ...ruleInput,
                    project_type: e.target.value as RuleEngineInput["project_type"],
                  })
                }
              >
                <option value="public_building">公有建築物（併附表 2.4 建築物監造報告表）</option>
                <option value="general_public_works">一般公共工程（土木／道路／水利等）</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4 pt-4 border-t border-slate-100">
            <label className="flex items-start gap-2.5 p-2.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer">
              <input
                id="toggle-pcm"
                type="checkbox"
                disabled={!canEdit}
                checked={ruleInput.has_pcm}
                onChange={(e) =>
                  onChangeRuleInput({ ...ruleInput, has_pcm: e.target.checked })
                }
                className="mt-0.5 accent-[#143656]"
              />
              <span className="text-xs leading-relaxed">
                <strong className="block text-slate-800">委託專案管理廠商（PCM）</strong>
                <span className="text-slate-500">切換有／無 PCM 權責表與組織圖層級</span>
              </span>
            </label>

            <label className="flex items-start gap-2.5 p-2.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer">
              <input
                id="toggle-mep"
                type="checkbox"
                disabled={!canEdit}
                checked={ruleInput.has_mep_equipment}
                onChange={(e) =>
                  onChangeRuleInput({ ...ruleInput, has_mep_equipment: e.target.checked })
                }
                className="mt-0.5 accent-[#143656]"
              />
              <span className="text-xs leading-relaxed">
                <strong className="block text-slate-800">含運轉類機電設備</strong>
                <span className="text-slate-500">同步啟用第 6 章（表 6.1）與表 3.1 第 5-5 條</span>
              </span>
            </label>

            <label className="flex items-start gap-2.5 p-2.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer">
              <input
                id="toggle-ch10"
                type="checkbox"
                disabled={!canEdit}
                checked={ruleInput.include_ext_chapters.ch10_osh_env}
                onChange={(e) =>
                  onChangeRuleInput({
                    ...ruleInput,
                    include_ext_chapters: {
                      ...ruleInput.include_ext_chapters,
                      ch10_osh_env: e.target.checked,
                    },
                  })
                }
                className="mt-0.5 accent-[#143656]"
              />
              <span className="text-xs leading-relaxed">
                <strong className="block text-slate-800">擴充第 10 章：職業安全衛生及環境保護</strong>
                <span className="text-slate-500">對齊核定實務範本（自動檢查與職安稽查表）</span>
              </span>
            </label>

            <label className="flex items-start gap-2.5 p-2.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer">
              <input
                id="toggle-ch11"
                type="checkbox"
                disabled={!canEdit}
                checked={ruleInput.include_ext_chapters.ch11_flood_prevention}
                onChange={(e) =>
                  onChangeRuleInput({
                    ...ruleInput,
                    include_ext_chapters: {
                      ...ruleInput.include_ext_chapters,
                      ch11_flood_prevention: e.target.checked,
                    },
                  })
                }
                className="mt-0.5 accent-[#143656]"
              />
              <span className="text-xs leading-relaxed">
                <strong className="block text-slate-800">擴充第 11 章：汛期工程防災減災計畫</strong>
                <span className="text-slate-500">納入表 11.1–11.7 汛期防災抽驗總表</span>
              </span>
            </label>
          </div>

          {isMiddleTier && (
            <div className="mt-3 p-3 rounded-lg bg-amber-50 border border-amber-200">
              <label className="flex items-center gap-2 text-xs text-amber-900 cursor-pointer">
                <input
                  id="toggle-audit-optional"
                  type="checkbox"
                  disabled={!canEdit}
                  checked={Boolean(ruleInput.include_audit_chapter)}
                  onChange={(e) =>
                    onChangeRuleInput({
                      ...ruleInput,
                      include_audit_chapter: e.target.checked,
                    })
                  }
                  className="accent-[#143656]"
                />
                <span>
                  <strong>中級距（1,000萬～未達5,000萬）選配：</strong>
                  額外納入第 8 章「品質稽核」（未勾選則依規定省略）
                </span>
              </label>
            </div>
          )}
        </section>

        {/* Chapter 1 Overview 8 Fields */}
        <section className="eng-card p-5">
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3 mb-4">
            <FileText className="w-4 h-4 text-[#143656]" />
            <h2 className="text-base font-bold text-[#143656]">
              第一章 工程概要（8 大必備欄位）
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
            <div className="md:col-span-2">
              <label htmlFor="ov-project-name" className="block text-xs font-semibold text-slate-700 mb-1">
                1. 工程名稱
              </label>
              <input
                id="ov-project-name"
                disabled={!canEdit}
                className="eng-input"
                value={overview.project_name}
                onChange={(e) => onChangeOverview({ ...overview, project_name: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ov-owner" className="block text-xs font-semibold text-slate-700 mb-1">
                2. 工程主辦（代辦）機關
              </label>
              <input
                id="ov-owner"
                disabled={!canEdit}
                className="eng-input"
                value={overview.owner_agency}
                onChange={(e) => onChangeOverview({ ...overview, owner_agency: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ov-contract-no" className="block text-xs font-semibold text-slate-700 mb-1">
                契約／標案電腦編號
              </label>
              <input
                id="ov-contract-no"
                disabled={!canEdit}
                className="eng-input font-mono"
                value={overview.contract_no}
                onChange={(e) => onChangeOverview({ ...overview, contract_no: e.target.value })}
              />
            </div>
            <div className="md:col-span-2">
              <label htmlFor="ov-location" className="block text-xs font-semibold text-slate-700 mb-1">
                3. 工程地點（QA 他案殘留掃描基準）
              </label>
              <input
                id="ov-location"
                disabled={!canEdit}
                className="eng-input"
                value={overview.project_location}
                onChange={(e) => onChangeOverview({ ...overview, project_location: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ov-duration" className="block text-xs font-semibold text-slate-700 mb-1">
                5. 工程期限
              </label>
              <input
                id="ov-duration"
                disabled={!canEdit}
                className="eng-input"
                value={overview.contract_duration}
                onChange={(e) => onChangeOverview({ ...overview, contract_duration: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ov-design" className="block text-xs font-semibold text-slate-700 mb-1">
                6. 設計單位
              </label>
              <input
                id="ov-design"
                disabled={!canEdit}
                className="eng-input"
                value={overview.design_unit}
                onChange={(e) => onChangeOverview({ ...overview, design_unit: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ov-supervision" className="block text-xs font-semibold text-slate-700 mb-1">
                7. 監造單位
              </label>
              <input
                id="ov-supervision"
                disabled={!canEdit}
                className="eng-input"
                value={overview.supervision_unit}
                onChange={(e) => onChangeOverview({ ...overview, supervision_unit: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="ov-contractor" className="block text-xs font-semibold text-slate-700 mb-1">
                8. 承攬廠商
              </label>
              <input
                id="ov-contractor"
                disabled={!canEdit}
                className="eng-input"
                value={overview.contractor_name}
                onChange={(e) => onChangeOverview({ ...overview, contractor_name: e.target.value })}
              />
            </div>

            <div className="md:col-span-2 pt-2">
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="ov-env-summary" className="text-xs font-semibold text-slate-700">
                  1.2 工址客觀環境與工程規模概述
                </label>
                <button
                  id="btn-ai-polish-overview"
                  type="button"
                  disabled={!canEdit || polishing}
                  onClick={handleAiPolish}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#143656] hover:text-blue-700 disabled:opacity-40 cursor-pointer"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {polishing ? "AI 受約束潤飾中..." : "AI 潤飾環境說明（須人工確認）"}
                </button>
              </div>
              <textarea
                id="ov-env-summary"
                rows={3}
                disabled={!canEdit}
                className="eng-input leading-relaxed"
                value={overview.site_environment_summary}
                onChange={(e) =>
                  onChangeOverview({ ...overview, site_environment_summary: e.target.value })
                }
              />

              {polishError && (
                <p className="text-xs text-red-700 mt-1.5">{polishError}</p>
              )}

              {polishPreview && (
                <div className="mt-2.5 p-3 rounded-lg border border-slate-200 bg-slate-50 text-xs space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-800">
                      {polishPreview.status === "success"
                        ? `AI 潤飾預覽（通過 Pydantic＋QA 檢核，第 ${polishPreview.attempts} 次成功）`
                        : "AI 退回人工填寫（未設定金鑰或未通過防呆）"}
                    </span>
                    <button
                      type="button"
                      className="text-slate-500 hover:text-slate-700"
                      onClick={() => setPolishPreview(null)}
                    >
                      關閉
                    </button>
                  </div>
                  <p className="text-slate-600">{polishPreview.guidance_message}</p>
                  {polishPreview.validation_errors.length > 0 && (
                    <ul className="list-disc pl-4 text-amber-800 space-y-0.5">
                      {polishPreview.validation_errors.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  )}
                  {polishPreview.polished_summary && (
                    <>
                      <div className="p-2.5 bg-white border border-slate-200 rounded text-slate-800 leading-relaxed">
                        {polishPreview.polished_summary}
                      </div>
                      <button
                        type="button"
                        className="eng-btn-primary text-xs py-1.5 px-3"
                        onClick={() => {
                          onChangeOverview({
                            ...overview,
                            site_environment_summary: polishPreview.polished_summary || "",
                          });
                          setPolishPreview(null);
                        }}
                      >
                        人工確認並套用潤飾結果
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        </section>
      </div>

      {/* Right: Live 4D Rule Engine Evaluation Panel */}
      <div className="xl:col-span-5">
        <aside className="eng-card p-5 sticky top-20 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-200 pb-3">
            <div className="flex items-center gap-2">
              <Scale className="w-4 h-4 text-[#143656]" />
              <h2 className="text-base font-bold text-[#143656]">即時法規規則判定預覽</h2>
            </div>
            {ruleLoading && (
              <span className="text-xs text-slate-500">計算中...</span>
            )}
          </div>

          {ruleResult ? (
            <>
              <div className="p-3 rounded-lg bg-[#EEF4FA] border border-[#C9DCEF] space-y-1.5">
                <div className="text-xs text-slate-600">判定預算級距</div>
                <div className="text-sm font-bold text-[#143656]">
                  {ruleResult.budget_tier_label}
                </div>
                <div className="text-xs text-slate-700 pt-1">
                  <strong>權責分工表（4選1）：</strong>
                  {ruleResult.responsibility_matrix.title}
                </div>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {ruleResult.responsibility_matrix.parties.map((p) => (
                    <span
                      key={p}
                      className="text-[11px] px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-700"
                    >
                      {p}
                    </span>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">表 4.1 星號過濾</div>
                  <div className="font-bold text-slate-800 mt-0.5">
                    {ruleResult.filter_table_4_1_asterisks
                      ? `已濾除 ${ruleResult.table_4_1_filtered_out_items.length} 項＊`
                      : `完整保留（${ruleResult.table_4_1_included_items.length} 項）`}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">表 3.1 第 5-5 條（機電）</div>
                  <div className="font-bold text-slate-800 mt-0.5">
                    {ruleResult.enable_chapter_6 ? "已啟用（含第 6 章）" : "未啟用（省略）"}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">分項施工計畫（表 4.2）</div>
                  <div className="font-bold text-slate-800 mt-0.5">
                    {ruleResult.merge_sub_construction_plan
                      ? "併入整體檢討（省略表4.2）"
                      : "獨立審查（保留表 4.2）"}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="text-slate-500">啟用總章節數</div>
                  <div className="font-bold text-[#143656] mt-0.5">
                    共 {ruleResult.enabled_chapter_nos.length} 章
                  </div>
                </div>
              </div>

              {ruleResult.warnings.length > 0 && (
                <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                  {ruleResult.warnings.map((w, i) => (
                    <div key={i} className="flex items-start gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-amber-600" />
                      <span>{w}</span>
                    </div>
                  ))}
                </div>
              )}

              <div>
                <h3 className="text-xs font-semibold text-slate-600 mb-2">
                  章節開關與直橫頁面配置清單
                </h3>
                <div className="divide-y divide-slate-100 border border-slate-200 rounded-lg overflow-hidden max-h-[340px] overflow-y-auto">
                  {ruleResult.chapters.map((ch) => {
                    const orient = ORIENT_LABEL[ch.orientation] || ORIENT_LABEL.portrait;
                    return (
                      <div
                        key={ch.chapter_no}
                        className={`px-3 py-2 flex items-center justify-between gap-2 text-xs ${
                          ch.enabled ? "bg-white" : "bg-slate-50 opacity-55"
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <CheckCircle2
                            className={`w-3.5 h-3.5 shrink-0 ${
                              ch.enabled ? "text-emerald-600" : "text-slate-300"
                            }`}
                          />
                          <span className="truncate font-medium text-slate-800">
                            {ch.title}
                          </span>
                          {ch.is_extended && (
                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 shrink-0">
                              擴充
                            </span>
                          )}
                        </div>
                        <span
                          className={`text-[10px] px-1.5 py-0.5 rounded font-medium shrink-0 ${orient.cls}`}
                        >
                          {ch.enabled ? orient.text : "省略"}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-500">等待後端四維規則引擎回應...</p>
          )}
        </aside>
      </div>
    </div>
  );
}

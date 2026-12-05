import { useState } from "react";
import {
  Cpu,
  Database,
  Plus,
  SearchCheck,
  Sparkles,
  Trash2,
  Zap,
} from "lucide-react";
import { planApi } from "../api/planApi";
import type {
  BoqItemInput,
  BoqMatchSummary,
  LlmDraftConstructionResponse,
  StdConstructionSpec,
  UserRole,
} from "../types/plan";

interface Step2BoqMatchProps {
  role: UserRole;
  canEdit: boolean;
  boqItems: BoqItemInput[];
  matchSummary: BoqMatchSummary | null;
  matching: boolean;
  hasMepEnabled: boolean;
  projectName: string;
  onChangeBoqItems: (items: BoqItemInput[]) => void;
  onRunMatch: () => Promise<void>;
  onEnableMepFlag: () => void;
  onAdoptAiConstructionSpecs: (specs: StdConstructionSpec[]) => void;
}

export function Step2BoqMatch({
  role,
  canEdit,
  boqItems,
  matchSummary,
  matching,
  hasMepEnabled,
  projectName,
  onChangeBoqItems,
  onRunMatch,
  onEnableMepFlag,
  onAdoptAiConstructionSpecs,
}: Step2BoqMatchProps) {
  const [draftingKey, setDraftingKey] = useState<string | null>(null);
  const [aiDraftResult, setAiDraftResult] = useState<{
    item: BoqItemInput;
    res: LlmDraftConstructionResponse;
  } | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);

  const addEmptyRow = () => {
    onChangeBoqItems([
      ...boqItems,
      {
        item_no: `增.${boqItems.length + 1}`,
        pcces_code: "",
        description: "",
        unit: "式",
        quantity: "1",
        unit_price: "0",
        amount: "0",
        is_major_item: true,
      },
    ]);
  };

  const updateRow = (idx: number, patch: Partial<BoqItemInput>) => {
    const next = boqItems.map((row, i) => (i === idx ? { ...row, ...patch } : row));
    onChangeBoqItems(next);
  };

  const removeRow = (idx: number) => {
    onChangeBoqItems(boqItems.filter((_, i) => i !== idx));
  };

  const handleAiDraftSpecial = async (item: BoqItemInput) => {
    setDraftingKey(item.item_no);
    setAiError(null);
    setAiDraftResult(null);
    try {
      const res = await planApi.draftSpecialConstructionSpecs(role, {
        item_no: item.item_no,
        pcces_code: item.pcces_code || "09999",
        work_item_name: item.description.slice(0, 24) || "特殊工程項目",
        description: item.description,
        category: "architecture",
        is_concealed_or_critical: true,
        project_context: projectName,
      });
      setAiDraftResult({ item, res });
    } catch (err) {
      setAiError(err instanceof Error ? err.message : "AI 草擬失敗");
    } finally {
      setDraftingKey(null);
    }
  };

  return (
    <div className="space-y-5">
      {/* BOQ Input Table */}
      <section className="eng-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 mb-4">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-[#143656]" />
            <div>
              <h2 className="text-base font-bold text-[#143656]">
                第一章 表 1.1 PCCES 主要施工項目及數量（全書母源）
              </h2>
              <p className="text-xs text-slate-500">
                支援編碼前綴＋中文關鍵字雙重比對，自動連動第 4 章分項清單、第 5 章材料總表、第 6 章機電測試與第 7 章抽查標準
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              id="btn-add-boq-row"
              type="button"
              disabled={!canEdit}
              onClick={addEmptyRow}
              className="eng-btn-secondary text-xs"
            >
              <Plus className="w-3.5 h-3.5" /> 新增工項
            </button>
            <button
              id="btn-run-boq-match"
              type="button"
              disabled={!canEdit || matching || boqItems.length === 0}
              onClick={onRunMatch}
              className="eng-btn-primary text-xs"
            >
              <SearchCheck className="w-4 h-4" />
              {matching ? "雙重比對中..." : "執行 PCCES 雙重比對與標準展開"}
            </button>
          </div>
        </div>

        <div className="overflow-x-auto border border-slate-200 rounded-lg">
          <table className="w-full text-xs">
            <thead className="bg-[#143656] text-white">
              <tr>
                <th className="px-2.5 py-2 text-center w-20">項次</th>
                <th className="px-2.5 py-2 text-center w-28">PCCES 編碼</th>
                <th className="px-2.5 py-2 text-left">工項說明</th>
                <th className="px-2.5 py-2 text-center w-16">單位</th>
                <th className="px-2.5 py-2 text-right w-24">數量</th>
                <th className="px-2.5 py-2 text-center w-16">重點項</th>
                <th className="px-2.5 py-2 text-center w-12">刪</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {boqItems.map((row, idx) => (
                <tr key={idx} className="hover:bg-slate-50">
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-center font-mono text-xs"
                      value={row.item_no}
                      onChange={(e) => updateRow(idx, { item_no: e.target.value })}
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-center font-mono text-xs"
                      value={row.pcces_code}
                      onChange={(e) => updateRow(idx, { pcces_code: e.target.value })}
                      placeholder="如 03310"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-xs"
                      value={row.description}
                      onChange={(e) => updateRow(idx, { description: e.target.value })}
                      placeholder="輸入工程項目名稱與規格"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-center text-xs"
                      value={row.unit}
                      onChange={(e) => updateRow(idx, { unit: e.target.value })}
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      disabled={!canEdit}
                      className="eng-input py-1 text-right font-mono text-xs"
                      value={row.quantity}
                      onChange={(e) => updateRow(idx, { quantity: e.target.value })}
                    />
                  </td>
                  <td className="p-1.5 text-center">
                    <input
                      type="checkbox"
                      disabled={!canEdit}
                      checked={row.is_major_item}
                      onChange={(e) => updateRow(idx, { is_major_item: e.target.checked })}
                      className="accent-[#143656]"
                    />
                  </td>
                  <td className="p-1.5 text-center">
                    <button
                      type="button"
                      disabled={!canEdit}
                      onClick={() => removeRow(idx)}
                      className="text-slate-400 hover:text-red-600 disabled:opacity-30 cursor-pointer"
                      aria-label={`刪除項次 ${row.item_no}`}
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

      {/* Match Result Summary */}
      {matchSummary && (
        <section className="eng-card p-5 space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">已命中標準庫工項</div>
              <div className="text-xl font-bold text-emerald-700 mt-0.5">
                {matchSummary.matched_count} / {matchSummary.total_items}
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">自動展開材料標準（表5.1/5.2）</div>
              <div className="text-xl font-bold text-[#143656] mt-0.5">
                {matchSummary.material_specs.length} 項
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">自動展開抽查標準（表7.2/7.3）</div>
              <div className="text-xl font-bold text-[#143656] mt-0.5">
                {matchSummary.construction_specs.length} 筆
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">機電三階段測試（表6.1）</div>
              <div className="text-xl font-bold text-sky-700 mt-0.5">
                {matchSummary.mep_test_specs.length} 筆
              </div>
            </div>
          </div>

          {/* MEP Auto-Detection Alert */}
          {matchSummary.detected_mep_equipment && (
            <div className="p-3.5 rounded-lg bg-sky-50 border border-sky-200 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-start gap-2 text-xs text-sky-900">
                <Cpu className="w-4 h-4 shrink-0 mt-0.5 text-sky-700" />
                <div>
                  <strong>自動偵測到運轉類機電設備：</strong>
                  {matchSummary.mep_trigger_items.join("、")}
                </div>
              </div>
              {!hasMepEnabled ? (
                <button
                  type="button"
                  disabled={!canEdit}
                  onClick={onEnableMepFlag}
                  className="eng-btn-primary text-xs py-1.5 px-3"
                >
                  <Zap className="w-3.5 h-3.5" /> 同步啟用第 6 章與表 3.1 第 5-5 條
                </button>
              ) : (
                <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded">
                  第 6 章已同步啟用
                </span>
              )}
            </div>
          )}

          {/* Matched Hits Table */}
          {matchSummary.hits.length > 0 && (
            <div className="overflow-x-auto border border-slate-200 rounded-lg">
              <table className="w-full text-xs">
                <thead className="bg-slate-100 text-slate-700 border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2 text-left">項次／工項</th>
                    <th className="px-3 py-2 text-center w-28">比對方式</th>
                    <th className="px-3 py-2 text-left">對映施工分項（表 7.2/7.3）</th>
                    <th className="px-3 py-2 text-left">對映材料／機電分類</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {matchSummary.hits.map((h) => (
                    <tr key={h.item_no}>
                      <td className="px-3 py-2 font-medium text-slate-800">
                        <span className="font-mono text-slate-500 mr-1.5">{h.item_no}</span>
                        {h.description}
                      </td>
                      <td className="px-3 py-2 text-center">
                        <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                          {h.match_method === "both"
                            ? "前綴＋關鍵字"
                            : h.match_method === "pcces_prefix"
                            ? "PCCES 前綴"
                            : "關鍵字"}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-slate-700">
                        {h.matched_work_item_names.join("、") || "—"}
                      </td>
                      <td className="px-3 py-2 text-slate-600">
                        {[...h.matched_material_names, ...h.matched_mep_categories].join("、") || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Unmatched Special Work Items -> Constrained M4 AI Drafting */}
          {matchSummary.unmatched_items.length > 0 && (
            <div className="p-4 rounded-lg bg-amber-50 border border-amber-200 space-y-3">
              <div className="text-xs font-bold text-amber-900">
                發現 {matchSummary.unmatched_items.length} 項標準庫未收錄之特殊工項（可透過 M4 受約束 AI 草擬或於步驟 3 手動新增）
              </div>
              <div className="space-y-2">
                {matchSummary.unmatched_items.map((u) => (
                  <div
                    key={u.item_no}
                    className="flex flex-wrap items-center justify-between gap-2 bg-white p-2.5 rounded border border-amber-200 text-xs"
                  >
                    <div>
                      <span className="font-mono text-slate-500 mr-2">{u.item_no}</span>
                      <strong className="text-slate-800">{u.description}</strong>
                    </div>
                    <button
                      type="button"
                      disabled={!canEdit || draftingKey === u.item_no}
                      onClick={() => handleAiDraftSpecial(u)}
                      className="eng-btn-secondary text-xs py-1 px-2.5"
                    >
                      <Sparkles className="w-3.5 h-3.5 text-[#143656]" />
                      {draftingKey === u.item_no ? "AI 草擬檢核中..." : "AI 受約束草擬抽查標準"}
                    </button>
                  </div>
                ))}
              </div>
              {aiError && <p className="text-xs text-red-700">{aiError}</p>}
              {aiDraftResult && (
                <div className="p-3 bg-white rounded border border-slate-200 text-xs space-y-2">
                  <div className="font-semibold text-slate-800">
                    {aiDraftResult.item.description} —{" "}
                    {aiDraftResult.res.status === "success"
                      ? `AI 草擬成功（已通過 Pydantic＋五大禁忌檢核，共 ${aiDraftResult.res.specs.length} 筆）`
                      : "已退回人工填寫（未設定 LLM 金鑰或未通過防呆）"}
                  </div>
                  <p className="text-slate-600">{aiDraftResult.res.guidance_message}</p>
                  {aiDraftResult.res.validation_errors.length > 0 && (
                    <ul className="list-disc pl-4 text-amber-800">
                      {aiDraftResult.res.validation_errors.map((e, i) => (
                        <li key={i}>{e}</li>
                      ))}
                    </ul>
                  )}
                  {aiDraftResult.res.specs.length > 0 && (
                    <button
                      type="button"
                      className="eng-btn-primary text-xs py-1.5 px-3"
                      onClick={() => {
                        onAdoptAiConstructionSpecs(aiDraftResult.res.specs);
                        setAiDraftResult(null);
                      }}
                    >
                      人工審核確認並納入表 7.2／表 7.3
                    </button>
                  )}
                </div>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}

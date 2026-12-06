import { useState } from "react";
import {
  CheckSquare,
  Eye,
  Layers,
  Plus,
  ShieldAlert,
  Trash2,
  Users,
  Wrench,
} from "lucide-react";
import type {
  ConstructionPhase,
  StaffRoleDuty,
  StdConstructionSpec,
  StdMaterialSpec,
  StdMepTestSpec,
} from "../types/plan";

interface Step3StandardsProps {
  canEdit: boolean;
  enableChapter6: boolean;
  constructionSpecs: StdConstructionSpec[];
  materialSpecs: StdMaterialSpec[];
  mepTestSpecs: StdMepTestSpec[];
  staffDuties: StaffRoleDuty[];
  onChangeConstructionSpecs: (next: StdConstructionSpec[]) => void;
  onChangeMaterialSpecs: (next: StdMaterialSpec[]) => void;
  onChangeStaffDuties: (next: StaffRoleDuty[]) => void;
}

type SubTab = "construction" | "ssot_preview" | "materials" | "mep" | "staff";

export function Step3Standards({
  canEdit,
  enableChapter6,
  constructionSpecs,
  materialSpecs,
  mepTestSpecs,
  staffDuties,
  onChangeConstructionSpecs,
  onChangeMaterialSpecs,
  onChangeStaffDuties,
}: Step3StandardsProps) {
  const [subTab, setSubTab] = useState<SubTab>("construction");

  const updateConstruction = (idx: number, patch: Partial<StdConstructionSpec>) => {
    onChangeConstructionSpecs(
      constructionSpecs.map((s, i) => (i === idx ? { ...s, ...patch } : s))
    );
  };

  const addConstructionRow = () => {
    onChangeConstructionSpecs([
      ...constructionSpecs,
      {
        pcces_code_prefix: "09999",
        work_item_name: "自訂分項工程",
        category: "architecture",
        keywords_json: [],
        is_concealed_or_critical: true,
        phase: "施工中",
        sub_stage: "現場施作查驗",
        check_item: "安裝定位尺寸與垂直度",
        standard_quantitative: "水平及垂直誤差≦±3mm（CNS規範）",
        tolerance: "±3mm",
        check_timing: "安裝固定完成封閉前",
        is_hold_point: true,
        check_method: "雷射水平儀與鋼捲尺丈量",
        check_frequency: "每區抽查20%且不少於3處",
        nonconformity_action: "拆除偏位構件重新校準固定，經監造複查合格後方可續作",
        record_doc: "施工抽查紀錄表、現場量測照片",
      },
    ]);
  };

  const holdPointCount = constructionSpecs.filter((s) => s.is_hold_point).length;

  return (
    <div className="space-y-4">
      {/* Sub-navigation tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2 bg-white p-2 rounded-lg border border-slate-200">
        <div className="flex flex-wrap gap-1.5">
          {[
            {
              id: "construction" as SubTab,
              label: `表 7.2／7.3 同源編輯（${constructionSpecs.length} 筆・停留點 ${holdPointCount}）`,
              icon: CheckSquare,
            },
            {
              id: "ssot_preview" as SubTab,
              label: "表 7.2（橫）／表 7.3（直）同源即時對照",
              icon: Eye,
            },
            {
              id: "materials" as SubTab,
              label: `表 5.1／5.2 材料標準（${materialSpecs.length}）`,
              icon: Layers,
            },
            ...(enableChapter6
              ? [
                  {
                    id: "mep" as SubTab,
                    label: `表 6.1 機電三階段測試（${mepTestSpecs.length}）`,
                    icon: Wrench,
                  },
                ]
              : []),
            {
              id: "staff" as SubTab,
              label: `表 2.1 職掌設定（僅職稱）`,
              icon: Users,
            },
          ].map((t) => {
            const Icon = t.icon;
            const active = subTab === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setSubTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer transition ${
                  active
                    ? "bg-[#143656] text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
        {subTab === "construction" && (
          <button
            type="button"
            disabled={!canEdit}
            onClick={addConstructionRow}
            className="eng-btn-secondary text-xs py-1 px-2.5"
          >
            <Plus className="w-3.5 h-3.5" /> 手動新增抽查標準
          </button>
        )}
      </div>

      {/* SubTab 1: SSOT Table 7.2/7.3 Editor */}
      {subTab === "construction" && (
        <section className="eng-card p-4 space-y-3">
          <div className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded p-2.5">
            <strong>單一資料源鐵律（SSOT）：</strong>
            修改下方任一欄位或勾選「檢驗停留點（＊）」時，系統將自動同步更新表 7.1、橫向表 7.2 與直向表 7.3，徹底消除標準數值前後矛盾。
          </div>

          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs">
              <thead className="bg-[#143656] text-white">
                <tr>
                  <th className="px-2 py-2 text-center w-14">停留點＊</th>
                  <th className="px-2 py-2 text-left w-28">分項工程</th>
                  <th className="px-2 py-2 text-center w-20">階段</th>
                  <th className="px-2 py-2 text-left w-36">具體管理項目</th>
                  <th className="px-2 py-2 text-left w-52">量化管理標準</th>
                  <th className="px-2 py-2 text-left w-28">容許誤差</th>
                  <th className="px-2 py-2 text-left w-32">抽查時機</th>
                  <th className="px-2 py-2 text-left w-36">量化抽查頻率</th>
                  <th className="px-2 py-2 text-left w-44">具體不符合處置</th>
                  <th className="px-2 py-2 text-left w-36">佐證紀錄文件</th>
                  <th className="px-2 py-2 text-center w-10">刪</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {constructionSpecs.map((spec, idx) => (
                  <tr
                    key={idx}
                    className={spec.is_hold_point ? "bg-amber-50/40" : "hover:bg-slate-50"}
                  >
                    <td className="p-1.5 text-center">
                      <input
                        type="checkbox"
                        disabled={!canEdit}
                        checked={spec.is_hold_point}
                        onChange={(e) =>
                          updateConstruction(idx, { is_hold_point: e.target.checked })
                        }
                        className="accent-amber-600 w-4 h-4 cursor-pointer"
                        title="勾選為檢驗停留點（輸出自動加註＊號）"
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs font-medium"
                        value={spec.work_item_name}
                        onChange={(e) =>
                          updateConstruction(idx, { work_item_name: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <select
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.phase}
                        onChange={(e) =>
                          updateConstruction(idx, {
                            phase: e.target.value as ConstructionPhase,
                          })
                        }
                      >
                        <option value="施工前">施工前</option>
                        <option value="施工中">施工中</option>
                        <option value="施工後">施工後</option>
                      </select>
                    </td>
                    <td className="p-1.5">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.check_item}
                        onChange={(e) =>
                          updateConstruction(idx, { check_item: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <textarea
                        rows={2}
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.standard_quantitative}
                        onChange={(e) =>
                          updateConstruction(idx, { standard_quantitative: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.tolerance}
                        onChange={(e) =>
                          updateConstruction(idx, { tolerance: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.check_timing}
                        onChange={(e) =>
                          updateConstruction(idx, { check_timing: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.check_frequency}
                        onChange={(e) =>
                          updateConstruction(idx, { check_frequency: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <textarea
                        rows={2}
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.nonconformity_action}
                        onChange={(e) =>
                          updateConstruction(idx, { nonconformity_action: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={spec.record_doc}
                        onChange={(e) =>
                          updateConstruction(idx, { record_doc: e.target.value })
                        }
                      />
                    </td>
                    <td className="p-1.5 text-center">
                      <button
                        type="button"
                        disabled={!canEdit}
                        onClick={() =>
                          onChangeConstructionSpecs(
                            constructionSpecs.filter((_, i) => i !== idx)
                          )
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
      )}

      {/* SubTab 2: Live Side-by-Side SSOT Preview of Table 7.2 (Landscape) & Table 7.3 (Portrait) */}
      {subTab === "ssot_preview" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <section className="eng-card p-4 space-y-2">
            <h3 className="text-sm font-bold text-[#143656]">
              表 7.2 施工抽查標準表（A4 橫向輸出預覽）
            </h3>
            <div className="overflow-x-auto border border-slate-200 rounded">
              <table className="w-full text-[11px]">
                <thead className="bg-[#143656] text-white">
                  <tr>
                    <th className="px-2 py-1.5">階段</th>
                    <th className="px-2 py-1.5 text-left">管理項目（＊停留點）</th>
                    <th className="px-2 py-1.5 text-left">量化管理標準與容許誤差</th>
                    <th className="px-2 py-1.5 text-left">抽查頻率</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {constructionSpecs.slice(0, 12).map((s, i) => (
                    <tr key={i}>
                      <td className="px-2 py-1.5 text-center whitespace-nowrap">{s.phase}</td>
                      <td className="px-2 py-1.5 font-medium">
                        {s.is_hold_point ? `＊${s.check_item}` : s.check_item}
                      </td>
                      <td className="px-2 py-1.5">
                        {s.standard_quantitative}（容許誤差：{s.tolerance}）
                      </td>
                      <td className="px-2 py-1.5">{s.check_frequency}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="eng-card p-4 space-y-2">
            <h3 className="text-sm font-bold text-[#143656]">
              表 7.3 施工抽查紀錄表（A4 直向同源同步預覽）
            </h3>
            <div className="overflow-x-auto border border-slate-200 rounded">
              <table className="w-full text-[11px]">
                <thead className="bg-[#143656] text-white">
                  <tr>
                    <th className="px-2 py-1.5">階段</th>
                    <th className="px-2 py-1.5 text-left">抽查項目（＊停留點）</th>
                    <th className="px-2 py-1.5 text-left">抽查標準（與表 7.2 同源）</th>
                    <th className="px-2 py-1.5 text-center">結果</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {constructionSpecs.slice(0, 12).map((s, i) => (
                    <tr key={i}>
                      <td className="px-2 py-1.5 text-center whitespace-nowrap">{s.phase}</td>
                      <td className="px-2 py-1.5 font-medium">
                        {s.is_hold_point ? `＊${s.check_item}` : s.check_item}
                      </td>
                      <td className="px-2 py-1.5">
                        {s.standard_quantitative}（容許誤差：{s.tolerance}）
                      </td>
                      <td className="px-2 py-1.5 text-center whitespace-nowrap">
                        □合格 □不合格
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* SubTab 3: Table 5.1/5.2 Materials */}
      {subTab === "materials" && (
        <section className="eng-card p-4">
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs">
              <thead className="bg-[#143656] text-white">
                <tr>
                  <th className="px-2.5 py-2 text-center w-20">PCCES</th>
                  <th className="px-2.5 py-2 text-left w-40">材料／設備名稱</th>
                  <th className="px-2.5 py-2 text-left">契約與 CNS 規範</th>
                  <th className="px-2.5 py-2 text-center w-16">取樣</th>
                  <th className="px-2.5 py-2 text-center w-16">廠驗</th>
                  <th className="px-2.5 py-2 text-left w-48">規定抽（取）樣頻率</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {materialSpecs.map((m, idx) => (
                  <tr key={idx}>
                    <td className="px-2.5 py-2 text-center font-mono text-slate-600">
                      {m.pcces_code_prefix}
                    </td>
                    <td className="px-2.5 py-2 font-medium text-slate-800">{m.material_name}</td>
                    <td className="px-2.5 py-2 text-slate-700">{m.spec_standard}</td>
                    <td className="px-2.5 py-2 text-center">
                      <input
                        type="checkbox"
                        disabled={!canEdit}
                        checked={m.need_sampling}
                        onChange={(e) =>
                          onChangeMaterialSpecs(
                            materialSpecs.map((x, i) =>
                              i === idx ? { ...x, need_sampling: e.target.checked } : x
                            )
                          )
                        }
                        className="accent-[#143656]"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-center">
                      <input
                        type="checkbox"
                        disabled={!canEdit}
                        checked={m.need_factory_inspect}
                        onChange={(e) =>
                          onChangeMaterialSpecs(
                            materialSpecs.map((x, i) =>
                              i === idx ? { ...x, need_factory_inspect: e.target.checked } : x
                            )
                          )
                        }
                        className="accent-[#143656]"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-slate-700">{m.sampling_frequency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* SubTab 4: Table 6.1 MEP 3-Stage Testing */}
      {subTab === "mep" && enableChapter6 && (
        <section className="eng-card p-4">
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs">
              <thead className="bg-[#143656] text-white">
                <tr>
                  <th className="px-2.5 py-2 text-left">設備分類</th>
                  <th className="px-2.5 py-2 text-center w-28">測試階段</th>
                  <th className="px-2.5 py-2 text-left">管理項目</th>
                  <th className="px-2.5 py-2 text-left">量化標準</th>
                  <th className="px-2.5 py-2 text-center w-24">A–E 報告</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {mepTestSpecs.map((t, idx) => (
                  <tr key={idx}>
                    <td className="px-2.5 py-2 font-medium text-slate-800">{t.equipment_category}</td>
                    <td className="px-2.5 py-2 text-center">
                      <span className="px-2 py-0.5 rounded bg-sky-50 text-sky-800 border border-sky-200">
                        {t.test_stage}
                      </span>
                    </td>
                    <td className="px-2.5 py-2 text-slate-700">{t.check_item}</td>
                    <td className="px-2.5 py-2 text-slate-700">{t.standard_quantitative}</td>
                    <td className="px-2.5 py-2 text-center font-mono">
                      {t.required_report_codes_json.join(" / ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* SubTab 5: Chapter 2 Staff Duties (Job Titles ONLY) */}
      {subTab === "staff" && (
        <section className="eng-card p-4 space-y-3">
          <div className="flex items-center justify-between gap-2 bg-amber-50 border border-amber-200 rounded p-2.5 text-xs text-amber-900">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0 text-amber-700" />
              <span>
                <strong>第 2 章職掌禁令：</strong>
                本表僅允許填寫「職稱」（如監造主任、現場監造人員），若誤填個人姓名將於步驟 5 觸發紅燈 Error 阻擋定版。
              </span>
            </div>
            <button
              type="button"
              disabled={!canEdit}
              onClick={() =>
                onChangeStaffDuties([
                  ...staffDuties,
                  {
                    job_title: "職業安全衛生督導人員",
                    headcount: "1",
                    responsibilities: "督導工區職安衛自動檢查、協議組織及汛期防災整備查核。",
                  },
                ])
              }
              className="eng-btn-secondary text-xs py-1 px-2.5 shrink-0"
            >
              <Plus className="w-3.5 h-3.5" /> 新增職稱
            </button>
          </div>

          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs">
              <thead className="bg-[#143656] text-white">
                <tr>
                  <th className="px-3 py-2 text-left w-56">職稱（禁止人名）</th>
                  <th className="px-3 py-2 text-center w-20">人數</th>
                  <th className="px-3 py-2 text-left">職掌及工作項目劃分</th>
                  <th className="px-3 py-2 text-center w-12">刪</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {staffDuties.map((d, idx) => (
                  <tr key={idx}>
                    <td className="p-2">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs font-medium"
                        value={d.job_title}
                        onChange={(e) =>
                          onChangeStaffDuties(
                            staffDuties.map((x, i) =>
                              i === idx ? { ...x, job_title: e.target.value } : x
                            )
                          )
                        }
                      />
                    </td>
                    <td className="p-2">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-center text-xs font-mono"
                        value={d.headcount}
                        onChange={(e) =>
                          onChangeStaffDuties(
                            staffDuties.map((x, i) =>
                              i === idx ? { ...x, headcount: e.target.value } : x
                            )
                          )
                        }
                      />
                    </td>
                    <td className="p-2">
                      <input
                        disabled={!canEdit}
                        className="eng-input py-1 text-xs"
                        value={d.responsibilities}
                        onChange={(e) =>
                          onChangeStaffDuties(
                            staffDuties.map((x, i) =>
                              i === idx ? { ...x, responsibilities: e.target.value } : x
                            )
                          )
                        }
                      />
                    </td>
                    <td className="p-2 text-center">
                      <button
                        type="button"
                        disabled={!canEdit}
                        onClick={() =>
                          onChangeStaffDuties(staffDuties.filter((_, i) => i !== idx))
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
      )}
    </div>
  );
}

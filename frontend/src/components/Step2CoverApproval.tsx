import { useState } from "react";
import {
  BookMarked,
  CalendarClock,
  FileCheck2,
  Printer,
  Stamp,
  Type,
} from "lucide-react";
import {
  formatRocCompactDate,
  formatRocYearMonth,
} from "../data/sampleProject";
import type {
  ApprovalSheetConfig,
  CoverPageConfig,
  ProjectOverview,
} from "../types/plan";

interface Step2CoverApprovalProps {
  canEdit: boolean;
  overview: ProjectOverview;
  versionNo: number;
  submissionDate: string;
  coverConfig: CoverPageConfig;
  approvalSheet: ApprovalSheetConfig;
  onChangeOverview: (next: ProjectOverview) => void;
  onChangeCoverConfig: (next: CoverPageConfig) => void;
  onChangeApprovalSheet: (next: ApprovalSheetConfig) => void;
}

const KAI_FONT_STACK =
  '"DFKai-SB", "BiauKai", "標楷體", "TW-Kai", "AR PL UKai TW", serif';

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function Step2CoverApproval({
  canEdit,
  overview,
  versionNo,
  submissionDate,
  coverConfig,
  approvalSheet,
  onChangeOverview,
  onChangeCoverConfig,
  onChangeApprovalSheet,
}: Step2CoverApprovalProps) {
  const [previewTab, setPreviewTab] = useState<"cover" | "approval">("cover");

  const resolvedRocMonth =
    coverConfig.roc_date_text.trim() || formatRocYearMonth(submissionDate);
  const resolvedSubmissionCount = approvalSheet.submission_count ?? versionNo;
  const resolvedSubmissionDateRoc =
    approvalSheet.submission_date_roc.trim() ||
    formatRocCompactDate(submissionDate);
  const resolvedApprovalAgency =
    approvalSheet.approval_agency.trim() || overview.owner_agency;

  const combinedUnitName =
    overview.design_unit.trim() === overview.supervision_unit.trim()
      ? overview.supervision_unit
      : `${overview.design_unit} ／ ${overview.supervision_unit}`;

  const ownerLine = `${coverConfig.owner_agency_label}：${overview.owner_agency}`;
  const unitLine1 =
    coverConfig.unit_display_mode === "separate"
      ? `設計單位：${overview.design_unit}`
      : `${coverConfig.design_supervision_label}：${combinedUnitName}`;
  const unitLine2 =
    coverConfig.unit_display_mode === "separate"
      ? `監造單位：${overview.supervision_unit}`
      : "";

  const resubmitBox = approvalSheet.review_result === "resubmit" ? "☑" : "□";
  const approvedBox = approvalSheet.review_result === "approved" ? "☑" : "□";

  const handlePrintCoverAndApproval = () => {
    const html = `<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(overview.project_name)} — 封面與${escapeHtml(approvalSheet.sheet_title)}</title>
  <style>
    @page { size: A4 portrait; margin: 2cm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ${KAI_FONT_STACK};
      color: #000;
      background: #fff;
    }
    .page {
      width: 17cm;
      min-height: 25.5cm;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
    }
    .page-break { page-break-after: always; }
    .cover {
      text-align: center;
      justify-content: space-between;
      padding: 0.8cm 0 0.4cm;
    }
    .cover-proj { font-size: 30pt; font-weight: 700; line-height: 1.3; margin: 0; }
    .cover-title { font-size: 48pt; font-weight: 700; letter-spacing: 0.12em; margin: 0; }
    .cover-sub { font-size: 16pt; font-weight: 700; margin-top: 12pt; }
    .cover-meta { font-size: 16pt; line-height: 2.0; }
    .cover-date { font-size: 18pt; letter-spacing: 0.18em; }
    .sheet-title { text-align: center; font-size: 16pt; font-weight: 700; margin: 0 0 8pt; }
    .sheet-proj { font-size: 12pt; margin: 0 0 6pt; }
    table.approval {
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
      border: 1.5pt solid #000;
    }
    table.approval td {
      border: 0.75pt solid #000;
      padding: 6pt 8pt;
      font-size: 11.5pt;
      line-height: 1.55;
      vertical-align: middle;
    }
    .vert {
      writing-mode: vertical-rl;
      text-orientation: upright;
      text-align: center;
      vertical-align: middle !important;
      letter-spacing: 0.15em;
      font-size: 12pt !important;
      padding: 6pt 2pt !important;
    }
    .center { text-align: center; }
    .bold { font-weight: 700; }
    .top { vertical-align: top !important; }
    .bottom { vertical-align: bottom !important; }
    .hint { font-size: 9.5pt !important; }
    .note { font-size: 10.5pt; margin-top: 8pt; }
  </style>
</head>
<body>
  <section class="page cover page-break">
    <h1 class="cover-proj">${escapeHtml(overview.project_name)}</h1>
    <div>
      <div class="cover-title">${escapeHtml(coverConfig.document_title)}</div>
      ${coverConfig.subtitle.trim() ? `<div class="cover-sub">${escapeHtml(coverConfig.subtitle.trim())}</div>` : ""}
    </div>
    <div class="cover-meta">
      <div>${escapeHtml(ownerLine)}</div>
      <div>${escapeHtml(unitLine1)}</div>
      ${unitLine2 ? `<div>${escapeHtml(unitLine2)}</div>` : ""}
    </div>
    <div class="cover-date">${escapeHtml(resolvedRocMonth)}</div>
  </section>

  <section class="page">
    <h2 class="sheet-title">${escapeHtml(approvalSheet.sheet_title)}</h2>
    <p class="sheet-proj">工程名稱：${escapeHtml(overview.project_name)}</p>
    <table class="approval">
      <colgroup>
        <col style="width: 8%" />
        <col style="width: 8.5%" />
        <col style="width: 61%" />
        <col style="width: 22.5%" />
      </colgroup>
      <tbody>
        <tr style="height: 1.6cm;">
          <td rowspan="2" class="vert bold">監造單位</td>
          <td rowspan="2" class="vert">${escapeHtml(overview.supervision_unit)}</td>
          <td>提報次數：第 ${resolvedSubmissionCount} 次<br/>提報日期：${escapeHtml(resolvedSubmissionDateRoc)}</td>
          <td class="center bold">簽章欄</td>
        </tr>
        <tr style="height: 5.8cm;">
          <td class="center bottom">${escapeHtml(approvalSheet.company_stamp_hint)}</td>
          <td class="top hint">${escapeHtml(approvalSheet.supervisor_sign_hint)}</td>
        </tr>
        <tr style="height: 1.0cm;">
          <td rowspan="4" class="vert bold">核定機關</td>
          <td rowspan="4" class="vert">${escapeHtml(resolvedApprovalAgency)}</td>
          <td class="center bold">審查意見</td>
          <td class="center bold">簽章欄</td>
        </tr>
        <tr style="height: 4.8cm;">
          <td class="top" style="white-space: pre-wrap;">${escapeHtml(approvalSheet.review_opinion)}</td>
          <td rowspan="3" class="top hint">${escapeHtml(approvalSheet.agency_sign_hint)}</td>
        </tr>
        <tr style="height: 1.0cm;">
          <td class="center bold">審查結果</td>
        </tr>
        <tr style="height: 4.2cm;">
          <td>
            ${resubmitBox}依修正意見重新提報<br/>
            （限定提報日期：${escapeHtml(approvalSheet.resubmit_deadline || "　　　　　")}）<br/>
            ${approvedBox}同意核定<br/>
            核定日期：${escapeHtml(approvalSheet.approval_date)}<br/>
            核定文號：${escapeHtml(approvalSheet.approval_doc_no)}
          </td>
        </tr>
      </tbody>
    </table>
    <p class="note">${escapeHtml(approvalSheet.footer_note)}</p>
  </section>
</body>
</html>`;
    const win = window.open("", "_blank");
    if (win) {
      win.document.write(html);
      win.document.close();
      win.focus();
      setTimeout(() => win.print(), 300);
    }
  };

  return (
    <div className="space-y-5">
      {/* Top Info Banner: Font Standard & Reference Alignment */}
      <div className="eng-card p-4 bg-[#EEF4FA] border-[#C9DCEF] flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <Type className="w-5 h-5 text-[#143656] shrink-0 mt-0.5" />
          <div>
            <h2 className="text-sm font-bold text-[#143656]">
              封面與監造計畫送審核章表編修（全計畫書統一套用「標楷體」）
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              參照公共工程公文封面與監造計畫送審核章表（直書合併欄＋蓋公司章＋技師／機關核章欄）編製；匯出之 Word（.docx）、ODF（.odt）與 PDF 全文均強制設定為標楷體。
            </p>
          </div>
        </div>
        <button
          id="btn-print-cover-approval"
          type="button"
          onClick={handlePrintCoverAndApproval}
          className="eng-btn-secondary text-xs"
        >
          <Printer className="w-4 h-4" /> 獨立列印封面與核章表
        </button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Left Column: Structured Form Controls */}
        <div className="xl:col-span-6 space-y-5">
          {/* Card 1: Cover Page Config */}
          <section className="eng-card p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-2.5">
              <div className="flex items-center gap-2">
                <BookMarked className="w-4 h-4 text-[#143656]" />
                <h3 className="text-sm font-bold text-[#143656]">一、封面頁設定</h3>
              </div>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">
                全書字型：標楷體
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  工程名稱（與步驟 1 雙向同步）
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={overview.project_name}
                  onChange={(e) =>
                    onChangeOverview({ ...overview, project_name: e.target.value })
                  }
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  封面主標題
                </label>
                <div className="flex gap-1.5">
                  <input
                    disabled={!canEdit}
                    className="eng-input text-xs"
                    value={coverConfig.document_title}
                    onChange={(e) =>
                      onChangeCoverConfig({
                        ...coverConfig,
                        document_title: e.target.value,
                      })
                    }
                    placeholder="監造計畫"
                  />
                  <button
                    type="button"
                    disabled={!canEdit}
                    onClick={() =>
                      onChangeCoverConfig({
                        ...coverConfig,
                        document_title:
                          coverConfig.document_title === "監造計畫"
                            ? "監造計畫書"
                            : "監造計畫",
                      })
                    }
                    className="px-2.5 py-1.5 rounded border border-slate-300 bg-slate-50 hover:bg-slate-100 text-[11px] text-slate-700 shrink-0 cursor-pointer"
                    title="快速切換「監造計畫」／「監造計畫書」"
                  >
                    切換標題
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  選填副標題／版次標註（留空為標準簡潔封面）
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={coverConfig.subtitle}
                  onChange={(e) =>
                    onChangeCoverConfig({ ...coverConfig, subtitle: e.target.value })
                  }
                  placeholder="例：第 1 版（選填）"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  主辦機關欄位名稱
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={coverConfig.owner_agency_label}
                  onChange={(e) =>
                    onChangeCoverConfig({
                      ...coverConfig,
                      owner_agency_label: e.target.value,
                    })
                  }
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  設計／監造單位排版模式
                </label>
                <select
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={coverConfig.unit_display_mode}
                  onChange={(e) =>
                    onChangeCoverConfig({
                      ...coverConfig,
                      unit_display_mode: e.target.value as "combined" | "separate",
                    })
                  }
                >
                  <option value="combined">合併列（設計/監造單位：...）</option>
                  <option value="separate">分兩列（設計單位／監造單位分列）</option>
                </select>
              </div>

              {coverConfig.unit_display_mode === "combined" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    合併顯示標籤
                  </label>
                  <input
                    disabled={!canEdit}
                    className="eng-input text-xs"
                    value={coverConfig.design_supervision_label}
                    onChange={(e) =>
                      onChangeCoverConfig({
                        ...coverConfig,
                        design_supervision_label: e.target.value,
                      })
                    }
                  />
                </div>
              )}

              <div className={coverConfig.unit_display_mode === "combined" ? "" : "md:col-span-2"}>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  封面底部民國年月（留空自動換算）
                </label>
                <div className="flex gap-1.5">
                  <input
                    disabled={!canEdit}
                    className="eng-input text-xs"
                    value={coverConfig.roc_date_text}
                    onChange={(e) =>
                      onChangeCoverConfig({
                        ...coverConfig,
                        roc_date_text: e.target.value,
                      })
                    }
                    placeholder={formatRocYearMonth(submissionDate)}
                  />
                  <button
                    type="button"
                    disabled={!canEdit}
                    onClick={() =>
                      onChangeCoverConfig({
                        ...coverConfig,
                        roc_date_text: formatRocYearMonth(submissionDate),
                      })
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded border border-slate-300 bg-slate-50 hover:bg-slate-100 text-[11px] text-slate-700 shrink-0 cursor-pointer"
                  >
                    <CalendarClock className="w-3.5 h-3.5" /> 換算民國
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* Card 2: Approval Sign-off Sheet Config */}
          <section className="eng-card p-5 space-y-4">
            <div className="flex items-center gap-2 border-b border-slate-200 pb-2.5">
              <Stamp className="w-4 h-4 text-[#143656]" />
              <h3 className="text-sm font-bold text-[#143656]">
                二、監造計畫送審核章表設定
              </h3>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  核章表標題
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.sheet_title}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      sheet_title: e.target.value,
                    })
                  }
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  提報次數（第 N 次）
                </label>
                <input
                  type="number"
                  min={1}
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.submission_count ?? versionNo}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      submission_count: Math.max(1, Number(e.target.value) || 1),
                    })
                  }
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  提報日期（民國格式，如 1150721）
                </label>
                <div className="flex gap-1.5">
                  <input
                    disabled={!canEdit}
                    className="eng-input text-xs"
                    value={approvalSheet.submission_date_roc}
                    onChange={(e) =>
                      onChangeApprovalSheet({
                        ...approvalSheet,
                        submission_date_roc: e.target.value,
                      })
                    }
                    placeholder={formatRocCompactDate(submissionDate)}
                  />
                  <button
                    type="button"
                    disabled={!canEdit}
                    onClick={() =>
                      onChangeApprovalSheet({
                        ...approvalSheet,
                        submission_date_roc: formatRocCompactDate(submissionDate),
                      })
                    }
                    className="px-2.5 py-1.5 rounded border border-slate-300 bg-slate-50 hover:bg-slate-100 text-[11px] text-slate-700 shrink-0 cursor-pointer"
                  >
                    帶入今日
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  監造單位用印提示
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.company_stamp_hint}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      company_stamp_hint: e.target.value,
                    })
                  }
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  監造簽章欄提示
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.supervisor_sign_hint}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      supervisor_sign_hint: e.target.value,
                    })
                  }
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  核定機關（留空自動帶入主辦機關）
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.approval_agency}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      approval_agency: e.target.value,
                    })
                  }
                  placeholder={overview.owner_agency}
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  核定機關簽章欄提示
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.agency_sign_hint}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      agency_sign_hint: e.target.value,
                    })
                  }
                />
              </div>

              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  審查意見（預設留白供核定機關填寫）
                </label>
                <textarea
                  rows={2}
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.review_opinion}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      review_opinion: e.target.value,
                    })
                  }
                  placeholder="留白供主辦機關審查時手寫或填註意見"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  審查結果勾選狀態
                </label>
                <select
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.review_result}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      review_result: e.target.value as
                        | "pending"
                        | "resubmit"
                        | "approved",
                    })
                  }
                >
                  <option value="pending">尚未審查（兩項皆為 □ 空白待勾選）</option>
                  <option value="resubmit">☑ 依修正意見重新提報</option>
                  <option value="approved">☑ 同意核定</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  限定提報日期（選填）
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.resubmit_deadline}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      resubmit_deadline: e.target.value,
                    })
                  }
                  placeholder="例：115年08月05日"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  核定日期（選填）
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.approval_date}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      approval_date: e.target.value,
                    })
                  }
                  placeholder="例：115年08月12日"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  核定文號（選填）
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.approval_doc_no}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      approval_doc_no: e.target.value,
                    })
                  }
                  placeholder="例：○○字第1150001234號"
                />
              </div>

              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  核章表底部附註
                </label>
                <input
                  disabled={!canEdit}
                  className="eng-input text-xs"
                  value={approvalSheet.footer_note}
                  onChange={(e) =>
                    onChangeApprovalSheet({
                      ...approvalSheet,
                      footer_note: e.target.value,
                    })
                  }
                />
              </div>
            </div>
          </section>
        </div>

        {/* Right Column: Live A4 Print-Fidelity 標楷體 Preview */}
        <div className="xl:col-span-6 space-y-3 xl:sticky xl:top-20">
          <div className="flex items-center justify-between gap-2 bg-white border border-slate-200 rounded-lg p-1.5">
            <div className="flex gap-1.5">
              <button
                id="preview-tab-cover"
                type="button"
                onClick={() => setPreviewTab("cover")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-bold transition cursor-pointer ${
                  previewTab === "cover"
                    ? "bg-[#143656] text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <BookMarked className="w-3.5 h-3.5" /> 封面即時預覽（A4）
              </button>
              <button
                id="preview-tab-approval"
                type="button"
                onClick={() => setPreviewTab("approval")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-bold transition cursor-pointer ${
                  previewTab === "approval"
                    ? "bg-[#143656] text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <FileCheck2 className="w-3.5 h-3.5" /> 監造計畫核章表預覽（A4）
              </button>
            </div>
            <span className="text-[11px] text-slate-500 pr-2 hidden sm:inline">
              標楷體排版模擬
            </span>
          </div>

          <div className="bg-slate-200/80 rounded-xl p-4 sm:p-6 border border-slate-300 flex justify-center">
            {previewTab === "cover" ? (
              /* A4 Cover Page Sheet */
              <div
                className="bg-white shadow-md border border-slate-300 w-full max-w-[540px] aspect-[210/297] p-8 sm:p-10 flex flex-col justify-between text-center text-black"
                style={{ fontFamily: KAI_FONT_STACK }}
              >
                <div className="pt-4">
                  <h2 className="text-2xl sm:text-[26px] font-bold leading-snug tracking-wide">
                    {overview.project_name || "（請輸入工程名稱）"}
                  </h2>
                </div>

                <div className="py-6">
                  <div className="text-4xl sm:text-5xl font-bold tracking-[0.15em]">
                    {coverConfig.document_title || "監造計畫"}
                  </div>
                  {coverConfig.subtitle.trim() && (
                    <div className="text-base sm:text-lg font-bold mt-4 text-slate-800">
                      {coverConfig.subtitle}
                    </div>
                  )}
                </div>

                <div className="space-y-2.5 text-sm sm:text-base leading-relaxed">
                  <div>{ownerLine}</div>
                  <div>{unitLine1}</div>
                  {unitLine2 && <div>{unitLine2}</div>}
                </div>

                <div className="pb-2 text-base sm:text-lg tracking-[0.2em]">
                  {resolvedRocMonth}
                </div>
              </div>
            ) : (
              /* A4 Approval Sign-off Sheet */
              <div
                className="bg-white shadow-md border border-slate-300 w-full max-w-[540px] aspect-[210/297] p-6 sm:p-8 flex flex-col text-black"
                style={{ fontFamily: KAI_FONT_STACK }}
              >
                <div className="text-center text-lg sm:text-xl font-bold tracking-wider mb-2">
                  {approvalSheet.sheet_title || "監造計畫送審核章表"}
                </div>
                <div className="text-xs sm:text-sm mb-2">
                  工程名稱：{overview.project_name || "（請輸入工程名稱）"}
                </div>

                <table className="w-full flex-1 border-collapse border-2 border-black table-fixed text-xs">
                  <colgroup>
                    <col className="w-[8.5%]" />
                    <col className="w-[9.5%]" />
                    <col className="w-[58%]" />
                    <col className="w-[24%]" />
                  </colgroup>
                  <tbody>
                    <tr className="h-[9%]">
                      <td
                        rowSpan={2}
                        className="border border-black text-center font-bold align-middle px-0.5"
                      >
                        <div
                          className="mx-auto inline-block tracking-widest"
                          style={{
                            writingMode: "vertical-rl",
                            textOrientation: "upright",
                          }}
                        >
                          監造單位
                        </div>
                      </td>
                      <td
                        rowSpan={2}
                        className="border border-black text-center align-middle px-0.5"
                      >
                        <div
                          className="mx-auto inline-block tracking-wider leading-tight"
                          style={{
                            writingMode: "vertical-rl",
                            textOrientation: "upright",
                          }}
                        >
                          {overview.supervision_unit}
                        </div>
                      </td>
                      <td className="border border-black px-2 py-1 align-middle leading-snug">
                        <div>提報次數：第 {resolvedSubmissionCount} 次</div>
                        <div>提報日期：{resolvedSubmissionDateRoc}</div>
                      </td>
                      <td className="border border-black text-center font-bold align-middle">
                        簽章欄
                      </td>
                    </tr>
                    <tr className="h-[29%]">
                      <td className="border border-black px-2 py-2 text-center align-bottom text-[11px]">
                        {approvalSheet.company_stamp_hint}
                      </td>
                      <td className="border border-black px-1.5 py-1.5 align-top text-[10px] leading-snug">
                        {approvalSheet.supervisor_sign_hint}
                      </td>
                    </tr>
                    <tr className="h-[6%]">
                      <td
                        rowSpan={4}
                        className="border border-black text-center font-bold align-middle px-0.5"
                      >
                        <div
                          className="mx-auto inline-block tracking-widest"
                          style={{
                            writingMode: "vertical-rl",
                            textOrientation: "upright",
                          }}
                        >
                          核定機關
                        </div>
                      </td>
                      <td
                        rowSpan={4}
                        className="border border-black text-center align-middle px-0.5"
                      >
                        <div
                          className="mx-auto inline-block tracking-wider leading-tight"
                          style={{
                            writingMode: "vertical-rl",
                            textOrientation: "upright",
                          }}
                        >
                          {resolvedApprovalAgency}
                        </div>
                      </td>
                      <td className="border border-black text-center font-bold align-middle">
                        審查意見
                      </td>
                      <td className="border border-black text-center font-bold align-middle">
                        簽章欄
                      </td>
                    </tr>
                    <tr className="h-[25%]">
                      <td className="border border-black px-2 py-1.5 align-top whitespace-pre-wrap text-[11px]">
                        {approvalSheet.review_opinion}
                      </td>
                      <td
                        rowSpan={3}
                        className="border border-black px-1.5 py-1.5 align-top text-[10px] leading-snug"
                      >
                        {approvalSheet.agency_sign_hint}
                      </td>
                    </tr>
                    <tr className="h-[6%]">
                      <td className="border border-black text-center font-bold align-middle">
                        審查結果
                      </td>
                    </tr>
                    <tr className="h-[25%]">
                      <td className="border border-black px-2 py-1.5 align-middle leading-relaxed text-[11px]">
                        <div>{resubmitBox}依修正意見重新提報</div>
                        <div>
                          （限定提報日期：{approvalSheet.resubmit_deadline || "　　　　"}）
                        </div>
                        <div>{approvedBox}同意核定</div>
                        <div>核定日期：{approvalSheet.approval_date}</div>
                        <div>核定文號：{approvalSheet.approval_doc_no}</div>
                      </td>
                    </tr>
                  </tbody>
                </table>

                <div className="text-[10.5px] mt-2 leading-snug">
                  {approvalSheet.footer_note}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

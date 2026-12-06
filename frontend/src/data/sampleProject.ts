import type {
  ApprovalSheetConfig,
  BoqItemInput,
  CoverPageConfig,
  ProjectOverview,
  ReviewCommentItem,
  RuleEngineInput,
  StaffRoleDuty,
} from "../types/plan";

export const SAMPLE_RULE_INPUT: RuleEngineInput = {
  budget_amount: "68500000",
  project_type: "public_building",
  has_pcm: false,
  has_mep_equipment: true,
  include_audit_chapter: true,
  include_ext_chapters: {
    ch10_osh_env: true,
    ch11_flood_prevention: true,
  },
};

export const SAMPLE_OVERVIEW: ProjectOverview = {
  project_name: "新式模組化種豬舍及周邊設施二期工程",
  owner_agency: "農業部畜產試驗所",
  project_location: "臺南市新化區牧場路112號",
  contract_amount: "68500000",
  contract_duration: "365日曆天",
  design_unit: "示範建築師事務所",
  supervision_unit: "示範建築師事務所",
  contractor_name: "示範營造股份有限公司",
  contract_no: "115B007C",
  site_environment_summary:
    "本工程位於臺南市新化區牧場路112號，興建新式模組化種豬舍主體鋼構、基礎RC工程、糞尿污水處理設施、高低壓配電盤及弱電監視系統，施工期間須兼顧周邊既有牧場生物安全動線管制及汛期排水防洪整備。",
};

export const SAMPLE_BOQ_ITEMS: BoqItemInput[] = [
  {
    item_no: "壹.1",
    pcces_code: "01510",
    description: "假設工程（甲種安全圍籬、洗車台及工程告示牌）",
    unit: "式",
    quantity: "1",
    unit_price: "1200000",
    amount: "1200000",
    is_major_item: true,
  },
  {
    item_no: "壹.2",
    pcces_code: "02252",
    description: "擋土鋼板樁打設及安全支撐工程",
    unit: "m",
    quantity: "420",
    unit_price: "6500",
    amount: "2730000",
    is_major_item: true,
  },
  {
    item_no: "壹.3",
    pcces_code: "03210",
    description: "竹節鋼筋 SD420W 加工及綁紮",
    unit: "t",
    quantity: "125.5",
    unit_price: "32000",
    amount: "4016000",
    is_major_item: true,
  },
  {
    item_no: "壹.4",
    pcces_code: "03310",
    description: "預拌混凝土 280 kgf/cm² 結構澆置",
    unit: "m3",
    quantity: "980",
    unit_price: "3300",
    amount: "3234000",
    is_major_item: true,
  },
  {
    item_no: "壹.5",
    pcces_code: "05120",
    description: "主體結構用鋼材 SN490B 製作吊裝",
    unit: "t",
    quantity: "240",
    unit_price: "78000",
    amount: "18720000",
    is_major_item: true,
  },
  {
    item_no: "壹.6",
    pcces_code: "07110",
    description: "屋頂及浴廁PU防水層施作（含試水）",
    unit: "m2",
    quantity: "850",
    unit_price: "1400",
    amount: "1190000",
    is_major_item: true,
  },
  {
    item_no: "貳.1",
    pcces_code: "16401",
    description: "高低壓受配電盤設備及匯流排",
    unit: "組",
    quantity: "2",
    unit_price: "1850000",
    amount: "3700000",
    is_major_item: true,
  },
  {
    item_no: "貳.2",
    pcces_code: "16231",
    description: "緊急柴油發電機組 300kW（含ATS切換盤）",
    unit: "組",
    quantity: "1",
    unit_price: "2900000",
    amount: "2900000",
    is_major_item: true,
  },
  {
    item_no: "貳.3",
    pcces_code: "15150",
    description: "糞尿污水處理設施及管線工程",
    unit: "式",
    quantity: "1",
    unit_price: "4800000",
    amount: "4800000",
    is_major_item: true,
  },
  {
    item_no: "貳.4",
    pcces_code: "16700",
    description: "弱電及CCTV監視系統設備",
    unit: "式",
    quantity: "1",
    unit_price: "1650000",
    amount: "1650000",
    is_major_item: true,
  },
];

export const DEFAULT_STAFF_DUTIES: StaffRoleDuty[] = [
  {
    job_title: "監造單位負責人／建築師（技師）",
    headcount: "1",
    responsibilities: "綜理全案監造合約履約、核定監造計畫書及重大契約變更審查簽證。",
  },
  {
    job_title: "監造主任（品管主管）",
    headcount: "1",
    responsibilities: "督導現場監造團隊、覆核品質／施工計畫審查、主持工地協調會及執行內部品質稽核。",
  },
  {
    job_title: "現場監造人員",
    headcount: "2",
    responsibilities: "常駐工地執行日常施工抽查、檢驗停留點現場查驗、材料取樣見證及每日填報監造報表。",
  },
  {
    job_title: "機電現場監造人員",
    headcount: "1",
    responsibilities: "負責高低壓配電盤、發電機、污水設施及弱電系統之圖說審查、廠驗及三階段試運轉抽驗。",
  },
];

export const DEFAULT_REVIEW_COMMENTS: ReviewCommentItem[] = [
  {
    seq: "1",
    location: "第 1 章／第 7 章",
    comment: "初版提報審查：確認主要施工項目與表 7.2／7.3 同源一致。",
    response: "已由 PCCES 工項自動連動並通過 QA 五大禁忌防呆檢核。",
    note: "第 1 版",
  },
];

export function formatRocYearMonth(isoDate: string): string {
  const m = /^(\d{4})-(\d{1,2})/.exec((isoDate || "").trim());
  const d = m ? { y: Number(m[1]), mo: Number(m[2]) } : { y: new Date().getFullYear(), mo: new Date().getMonth() + 1 };
  return `中華民國${d.y - 1911}年${d.mo}月`;
}

export function formatRocCompactDate(isoDate: string): string {
  const m = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec((isoDate || "").trim());
  if (m) {
    const rocY = Number(m[1]) - 1911;
    return `${rocY}${String(Number(m[2])).padStart(2, "0")}${String(Number(m[3])).padStart(2, "0")}`;
  }
  const now = new Date();
  return `${now.getFullYear() - 1911}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}`;
}

export const DEFAULT_COVER_CONFIG: CoverPageConfig = {
  document_title: "監造計畫",
  subtitle: "",
  owner_agency_label: "主辦機關",
  unit_display_mode: "combined",
  design_supervision_label: "設計/監造單位",
  roc_date_text: "",
};

export const DEFAULT_APPROVAL_SHEET: ApprovalSheetConfig = {
  sheet_title: "監造計畫送審核章表",
  submission_count: null,
  submission_date_roc: "",
  company_stamp_hint: "【蓋公司章】",
  supervisor_sign_hint: "【技師、監造主管均應簽章並簽署日期】",
  approval_agency: "",
  review_opinion: "",
  agency_sign_hint: "【承辦人及課室主管均應簽章並簽署日期】",
  review_result: "pending",
  resubmit_deadline: "",
  approval_date: "",
  approval_doc_no: "",
  footer_note: "【監造計畫書經主辦機關核定後，應函覆監造單位，俾利據以辦理監造工作】",
};


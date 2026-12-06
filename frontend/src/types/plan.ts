export type UserRole =
  | "admin"
  | "supervision_manager"
  | "site_supervisor"
  | "owner"
  | "contractor";

export type ProjectType = "public_building" | "general_public_works";
export type BudgetTier = "over_50m" | "between_10m_and_50m" | "between_1_5m_and_10m";
export type SpecCategory = "architecture" | "civil" | "mep";
export type ConstructionPhase = "施工前" | "施工中" | "施工後";
export type MepTestStage = "單機測試" | "系統運轉測試" | "整體功能試運轉";
export type DraftStatus = "草稿" | "送審中" | "修訂中" | "已核定";

export interface ExtChaptersConfig {
  ch10_osh_env: boolean;
  ch11_flood_prevention: boolean;
}

export interface ProjectOverview {
  project_name: string;
  owner_agency: string;
  project_location: string;
  contract_amount: string;
  contract_duration: string;
  design_unit: string;
  supervision_unit: string;
  contractor_name: string;
  contract_no: string;
  site_environment_summary: string;
}

export interface RuleEngineInput {
  budget_amount: string;
  project_type: ProjectType;
  has_pcm: boolean;
  has_mep_equipment: boolean;
  include_audit_chapter: boolean | null;
  include_ext_chapters: ExtChaptersConfig;
}

export interface ResponsibilityMatrixInfo {
  code: string;
  title: string;
  project_type: ProjectType;
  has_pcm: boolean;
  parties: string[];
  template_key: string;
}

export interface Table31Item {
  item_code: string;
  chapter_title: string;
  review_points: string[];
  is_mep_conditional: boolean;
  enabled: boolean;
}

export interface Table41Item {
  category_no: string;
  category_title: string;
  item_no: string;
  description: string;
  is_asterisk: boolean;
  included: boolean;
}

export interface ChapterSpec {
  chapter_no: number;
  title: string;
  enabled: boolean;
  required: boolean;
  is_extended: boolean;
  orientation: "portrait" | "landscape" | "mixed_landscape_portrait";
  tables: string[];
  notes: string;
}

export interface RuleEvaluationResult {
  budget_amount: string;
  budget_tier: BudgetTier;
  budget_tier_label: string;
  project_type: ProjectType;
  has_pcm: boolean;
  has_mep_equipment: boolean;
  responsibility_matrix: ResponsibilityMatrixInfo;
  chapters: ChapterSpec[];
  enabled_chapter_nos: number[];
  enable_chapter_6: boolean;
  enable_chapter_8: boolean;
  merge_sub_construction_plan: boolean;
  include_table_4_2: boolean;
  filter_table_4_1_asterisks: boolean;
  table_3_1_items: Table31Item[];
  table_4_1_included_items: Table41Item[];
  table_4_1_filtered_out_items: Table41Item[];
  warnings: string[];
}

export interface BoqItemInput {
  item_no: string;
  pcces_code: string;
  description: string;
  unit: string;
  quantity: string;
  unit_price: string;
  amount: string;
  is_major_item: boolean;
}

export interface StdMaterialSpec {
  id?: number | null;
  pcces_code_prefix: string;
  material_name: string;
  category: SpecCategory;
  keywords_json: string[];
  spec_standard: string;
  need_sampling: boolean;
  need_factory_inspect: boolean;
  sampling_timing: string;
  sampling_frequency: string;
  required_docs_json: string[];
}

export interface StdConstructionSpec {
  id?: number | null;
  pcces_code_prefix: string;
  work_item_name: string;
  category: SpecCategory;
  keywords_json: string[];
  is_concealed_or_critical: boolean;
  phase: ConstructionPhase;
  sub_stage: string;
  check_item: string;
  standard_quantitative: string;
  tolerance: string;
  check_timing: string;
  is_hold_point: boolean;
  check_method: string;
  check_frequency: string;
  nonconformity_action: string;
  record_doc: string;
}

export interface StdMepTestSpec {
  id?: number | null;
  pcces_code_prefix: string;
  equipment_category: string;
  keywords_json: string[];
  test_stage: MepTestStage;
  check_item: string;
  standard_quantitative: string;
  check_timing: string;
  check_method: string;
  check_frequency: string;
  nonconformity_action: string;
  record_doc: string;
  required_report_codes_json: string[];
}

export interface BoqMatchHit {
  item_no: string;
  pcces_code: string;
  description: string;
  match_method: string;
  matched_material_names: string[];
  matched_work_item_names: string[];
  matched_mep_categories: string[];
  is_mep_equipment: boolean;
}

export interface BoqMatchSummary {
  total_items: number;
  matched_count: number;
  unmatched_count: number;
  detected_mep_equipment: boolean;
  mep_trigger_items: string[];
  hits: BoqMatchHit[];
  unmatched_items: BoqItemInput[];
  material_specs: StdMaterialSpec[];
  construction_specs: StdConstructionSpec[];
  mep_test_specs: StdMepTestSpec[];
}

export interface StaffRoleDuty {
  job_title: string;
  headcount: string;
  responsibilities: string;
}

export interface ReviewCommentItem {
  seq: string;
  location: string;
  comment: string;
  response: string;
  note: string;
}

export interface CoverPageConfig {
  document_title: string;
  subtitle: string;
  owner_agency_label: string;
  unit_display_mode: "combined" | "separate";
  design_supervision_label: string;
  roc_date_text: string;
}

export interface ApprovalSheetConfig {
  sheet_title: string;
  submission_count: number | null;
  submission_date_roc: string;
  company_stamp_hint: string;
  supervisor_sign_hint: string;
  approval_agency: string;
  review_opinion: string;
  agency_sign_hint: string;
  review_result: "pending" | "resubmit" | "approved";
  resubmit_deadline: string;
  approval_date: string;
  approval_doc_no: string;
  footer_note: string;
}

export interface PlanRenderPayload {
  version_no: number;
  status: DraftStatus;
  submission_date: string;
  overview: ProjectOverview;
  cover_config?: CoverPageConfig;
  approval_sheet?: ApprovalSheetConfig;
  boq_items: BoqItemInput[];
  staff_duties: StaffRoleDuty[];
  review_comments: ReviewCommentItem[];
  material_specs: StdMaterialSpec[];
  construction_specs: StdConstructionSpec[];
  mep_test_specs: StdMepTestSpec[];
}

export interface QaFinding {
  rule_code: string;
  severity: "error" | "warning";
  chapter: string;
  field_path: string;
  message: string;
  suggestion: string;
}

export interface QaPreviewResponse {
  passed: boolean;
  error_count: number;
  warning_count: number;
  findings: QaFinding[];
}

export interface PlanDraftRead {
  id: number;
  project_id: number;
  config_id: number;
  version_no: number;
  status: DraftStatus;
  snapshot_json: {
    render_payload?: PlanRenderPayload;
    rule_evaluation?: RuleEvaluationResult;
  };
  review_comments_json: ReviewCommentItem[];
  docx_path: string | null;
  odt_path: string | null;
  pdf_path: string | null;
  created_by: string | null;
  approved_by: string | null;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlanExportResponse {
  draft_id: number;
  version_no: number;
  docx_path: string;
  odt_path: string;
  pdf_path: string;
  docx_size: number;
  odt_size: number;
  pdf_size: number;
  pdf_page_count: number | null;
}

export interface LlmPolishOverviewResponse {
  status: "success" | "fallback_manual";
  requires_human_review: boolean;
  requires_manual_entry: boolean;
  attempts: number;
  polished_summary: string | null;
  key_site_constraints: string[];
  validation_errors: string[];
  guidance_message: string;
}

export interface LlmDraftConstructionResponse {
  status: "success" | "fallback_manual";
  requires_human_review: boolean;
  requires_manual_entry: boolean;
  attempts: number;
  specs: StdConstructionSpec[];
  validation_errors: string[];
  guidance_message: string;
}

export interface StandardsSummary {
  material_specs: number;
  construction_specs: number;
  construction_work_items: number;
  mep_test_specs: number;
}

export interface PlanSubmissionRegister {
  id: number;
  project_id: number;
  supervision_plan_id: number;
  plan_category: string;
  plan_name: string;
  due_timing: string;
  review_basis: string;
  status: string;
}

export interface MaterialSubmissionRegister {
  id: number;
  project_id: number;
  supervision_plan_id: number;
  pcces_code_prefix: string;
  material_name: string;
  spec_standard: string;
  need_sampling: boolean;
  need_factory_inspect: boolean;
  required_docs_json: string[];
  status: string;
}

export interface InspectionTestRegister {
  id: number;
  project_id: number;
  supervision_plan_id: number;
  register_type: string;
  pcces_code_prefix: string;
  item_name: string;
  test_timing: string;
  test_frequency: string;
  standard_summary: string;
  status: string;
}

export interface InspectionHoldPoint {
  id: number;
  project_id: number;
  supervision_plan_id: number;
  work_item_name: string;
  phase: string;
  check_item: string;
  standard_quantitative: string;
  check_timing: string;
}

export interface InspectionChecklistTemplate {
  id: number;
  project_id: number;
  supervision_plan_id: number;
  work_item_name: string;
  items_json: Record<string, unknown>[];
  version_no: number;
}

export interface ProjectControlRegistersResponse {
  supervision_plan: {
    id: number;
    project_id: number;
    plan_draft_id: number | null;
    version_no: number;
    approved_by: string;
    approved_at: string;
  };
  plan_submissions: PlanSubmissionRegister[];
  material_submissions: MaterialSubmissionRegister[];
  inspection_tests: InspectionTestRegister[];
  hold_points: InspectionHoldPoint[];
  checklist_templates: InspectionChecklistTemplate[];
}

export interface PlanApprovalSyncResponse {
  draft_id: number;
  draft_status: DraftStatus;
  supervision_plan_id: number;
  version_no: number;
  approved_by: string;
  approved_at: string;
  qa_report_id: number;
  qa_warning_count: number;
  synced_counts: Record<string, number>;
  registers: ProjectControlRegistersResponse;
}

export type SchemeLevel = 'CENTRAL' | 'STATE';
export type SchemeCategory = 
  | 'CREDIT_LOAN' 
  | 'CAPITAL_SUBSIDY' 
  | 'INTEREST_SUBVENTION' 
  | 'GRANT' 
  | 'CREDIT_GUARANTEE' 
  | 'TECHNOLOGY_UPGRADATION' 
  | 'INFRASTRUCTURE_MARKETING';

export type SchemeStatus = 'ACTIVE' | 'SUSPENDED' | 'EXPIRED' | 'DRAFT';
export type EvaluationStatus = 'ELIGIBLE' | 'INELIGIBLE' | 'NEEDS_VERIFICATION';
export type ConditionOutcome = 'PASS' | 'FAIL' | 'UNKNOWN';

export interface SchemeSource {
  id?: number;
  source_title: string;
  source_url: string;
  guideline_clause_reference?: string;
  publication_date?: string;
  verified_by?: string;
  source_notes?: string;
}

export interface SchemeDocument {
  id?: number;
  document_name: string;
  is_mandatory: boolean;
  issuing_authority?: string;
  description?: string;
}

export interface Scheme {
  id: number;
  scheme_code: string;
  official_scheme_name: string;
  short_description: string;
  ministry_department: string;
  implementing_agency: string;
  scheme_level: SchemeLevel;
  state_code: string;
  target_beneficiary: string;
  scheme_category: SchemeCategory;
  benefit_description: string;
  benefit_minimum?: number;
  benefit_maximum?: number;
  subsidy_percentage?: number;
  application_process: string;
  application_url: string;
  official_information_url: string;
  scheme_status: SchemeStatus;
  sources?: SchemeSource[];
  documents?: SchemeDocument[];
}

export interface ConditionResult {
  id: number;
  rule_code: string;
  rule_name: string;
  rule_category: string;
  is_mandatory: boolean;
  outcome: ConditionOutcome;
  actual_value: any;
  required_condition: string;
  explanation: string;
  official_source_citation: string;
  condition_group?: string;
}

export interface RecommendationCard {
  scheme_id: number;
  scheme_code: string;
  official_scheme_name: string;
  ministry_department: string;
  scheme_level: SchemeLevel | string;
  scheme_category: SchemeCategory | string;
  benefit_description: string;
  benefit_minimum?: number;
  benefit_maximum?: number;
  status: EvaluationStatus;
  statutory_eligibility?: string;
  incubator_assessment_status?: string;
  incubator_assessment_dimensions?: string[];
  summary_explanation: string;
  passed_conditions_count: number;
  failed_conditions_count: number;
  unknown_conditions_count: number;
  missing_fields: string[];
  missing_documents: string[];
  application_url: string;
  official_information_url: string;
  evaluation_id?: number;
}

export interface ApplicantData {
  id?: number;
  establishment_id?: number;
  full_name?: string;
  age?: number;
  gender?: string;
  social_category?: string;
  is_minority?: boolean;
  is_differently_abled?: boolean;
  is_ex_serviceman?: boolean;
  education_level?: string;
  caste_certificate_verified?: boolean;
  has_prior_default?: boolean;
  has_prior_govt_subsidy?: boolean;
  has_repaid_prior_tarun_loan?: boolean | null;
  prior_subsidy_details?: string;
  verification_records?: Record<string, any>;
}

export interface EnterpriseProfileKYC {
  id?: number;
  broad_sector?: string;
  ownership_form?: string;
  is_new_enterprise?: boolean | null;
  project_cost_rs?: number | null;
  term_loan_requested_rs?: number | null;
  working_capital_requested_rs?: number | null;
  plant_machinery_investment_rs?: number | null;
  sc_st_woman_shareholding_pct?: number | null;
  sc_st_woman_controlling_stake?: boolean | null;
  sc_st_shareholding_pct?: number | null;
  sc_st_controlling_stake?: boolean | null;
  sc_st_ownership_evidence_verified?: boolean | null;
  is_new_machinery_for_sclcss?: boolean | null;
  sclcss_major_activity?: string | null;
  sclcss_mixed_activity_undertaking_verified?: boolean | null;
  pmegp_activity_category?: string | null;
  pmegp_proposed_activity_detail?: string | null;
  pmegp_is_retail_outlet?: boolean | null;
  pmegp_qualifying_region_exception?: string | null;
  pmegp_sells_kvic_sfurti_products?: boolean | null;
  pmegp_backed_by_mfg_service?: boolean | null;
  pmegp_activity_evidence_verified?: boolean | null;
  dpiit_recognized?: boolean | null;
  dpiit_recognition_number?: string | null;
  legal_entity_structure?: string | null;
  incorporation_date?: string | null;
  indian_promoter_shareholding_pct?: number | null;
  prior_govt_monetary_support_rs?: number | null;
}

export interface EstablishmentProfile {
  id: number;
  establishment_key?: string;
  enterprise_name: string;
  state_code: string;
  district?: string;
  location_type: 'RURAL' | 'URBAN' | 'SEMI_URBAN';
  udyam_registered: boolean;
  udyam_registration_number?: string;
  gst_registered: boolean;
  // Applicant Demographics
  applicant_name: string;
  age?: number;
  gender: string;
  social_category: string;
  education_level: string;
  caste_certificate_verified?: boolean;
  turnover_verified?: boolean;
  statutory_enterprise_age_years?: number;
  // Financials & Sector
  broad_sector: string;
  enterprise_stage: string;
  is_new_enterprise: boolean;
  project_cost_rs?: number;
  term_loan_requested_rs?: number;
  working_capital_requested_rs?: number;
  annual_turnover_rs?: number;
  // Member 1 ASUSE CORE6
  receipts_component_sum_rs?: number;
  employment_total_headcount?: number;
  tenure_under_current_owner_at_location?: number;
  opex_total_rs?: number;
  gross_value_added_market_rs?: number;
  fixed_assets_owned_market_value_rs?: number;
  // Member 1 Categoricals (Contract v2.0.0)
  ownership_form?: string;
  nic_section?: string;
  b2i227?: string;
  b2i222?: string;
  b2i223?: string;
  // Special Sector Attributes
  is_traditional_artisan: boolean;
  trade_name?: string;
  is_food_processing: boolean;
  is_street_vendor: boolean;
  is_shg_member: boolean;
  // Cluster Context (K-Prototypes)
  cluster_id?: number;
  cluster_name?: string;
  cluster_description?: string;
  cluster_confidence?: number;
  cluster_algorithm?: string;
  cluster_model_version?: string;
}

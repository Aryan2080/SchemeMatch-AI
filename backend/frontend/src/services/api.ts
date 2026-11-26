import { Scheme, RecommendationCard, EstablishmentProfile, ConditionResult, ApplicantData, EnterpriseProfileKYC } from '../types';

const API_BASE = '/api';

export const ApiService = {
  async getSchemes(): Promise<Scheme[]> {
    try {
      const res = await fetch(`${API_BASE}/schemes/`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn('Backend unavailable, using catalog snapshot', e);
    }
    return defaultSchemes;
  },

  async getRecommendations(establishmentId: number): Promise<RecommendationCard[]> {
    try {
      const res = await fetch(`${API_BASE}/eligibility/recommendations/${establishmentId}`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn('Backend unavailable, generating local evaluation', e);
    }
    return defaultRecommendations;
  },

  async getCriterionResults(evaluationId: number): Promise<ConditionResult[]> {
    try {
      const res = await fetch(`${API_BASE}/eligibility/criterion-results/${evaluationId}`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn('Backend unavailable, returning sample results', e);
    }
    return defaultCriteria;
  },

  async getEstablishments(): Promise<EstablishmentProfile[]> {
    try {
      const res = await fetch(`${API_BASE}/profiles/`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn('Backend unavailable, returning empty establishments', e);
    }
    return [];
  },

  async getApplicant(establishmentId: number): Promise<ApplicantData | null> {
    try {
      const res = await fetch(`${API_BASE}/profiles/${establishmentId}/applicant`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn('Backend unavailable, returning null applicant', e);
    }
    return null;
  },

  async updateApplicant(establishmentId: number, data: Partial<ApplicantData>): Promise<ApplicantData | null> {
    try {
      const res = await fetch(`${API_BASE}/profiles/${establishmentId}/applicant`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(data),
      });
      if (res.ok) return await res.json();
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail ? JSON.stringify(errBody.detail) : `HTTP ${res.status}`);
    } catch (e: any) {
      console.error('Failed to update applicant KYC attributes', e);
      throw e;
    }
  },

  async getActiveProfile(establishmentId: number): Promise<EnterpriseProfileKYC | null> {
    try {
      const res = await fetch(`${API_BASE}/profiles/${establishmentId}/active-profile`);
      if (res.ok) return await res.json();
    } catch (e) {
      console.warn('Backend unavailable, returning null active profile', e);
    }
    return null;
  },

  async patchActiveProfileKYC(establishmentId: number, data: Partial<EnterpriseProfileKYC>): Promise<EnterpriseProfileKYC | null> {
    try {
      const res = await fetch(`${API_BASE}/profiles/${establishmentId}/active-profile`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(data),
      });
      if (res.ok) return await res.json();
      const errBody = await res.json().catch(() => ({}));
      throw new Error(errBody.detail ? JSON.stringify(errBody.detail) : `HTTP ${res.status}`);
    } catch (e: any) {
      console.error('Failed to update enterprise profile KYC attributes', e);
      throw e;
    }
  },

  async evaluateAll(establishmentId: number): Promise<any> {
    try {
      const res = await fetch(`${API_BASE}/eligibility/evaluate-all`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ establishment_id: establishmentId }),
      });
      if (res.ok) return await res.json();
    } catch (e) {
      console.error('Failed to trigger scheme re-evaluation', e);
    }
    return null;
  },

  async getMember1Schema(): Promise<any> {
    try {
      const res = await fetch(`${API_BASE}/integration/member1/schema`);
      if (res.ok) return await res.json();
    } catch (e) {
      // fallback
    }
    return {
      contract_version: "2.0.0",
      asuse_dataset_version: "ASUSE-2025-V1-CANONICAL",
      semantic_disclaimers: [
        "Current-owner tenure does NOT represent overall enterprise age.",
        "Total fixed asset market value does NOT substitute for eligible plant & machinery investment.",
        "Receipts component sum is NOT audited turnover.",
        "Gross value added does NOT indicate net enterprise profit or owner personal income.",
        "Ownership form does NOT conclusively establish social category.",
        "Cluster label provides peer context only; it NEVER establishes legal scheme qualification."
      ]
    };
  }
};

// Fallback high-fidelity sample data
export const defaultSchemes: Scheme[] = [
  {
    id: 1,
    scheme_code: "PMEGP",
    official_scheme_name: "Prime Minister's Employment Generation Programme (PMEGP)",
    short_description: "Credit-linked subsidy programme to generate self-employment through micro-enterprises in manufacturing and service sectors.",
    ministry_department: "Ministry of Micro, Small and Medium Enterprises",
    implementing_agency: "KVIC & State KVIB / DICs",
    scheme_level: "CENTRAL",
    state_code: "ALL",
    target_beneficiary: "Individual entrepreneurs above 18 years, SHGs, Co-operatives",
    scheme_category: "CAPITAL_SUBSIDY",
    benefit_description: "Margin money subsidy of 15% to 35% of project cost (up to Rs 50 Lakh for Mfg, Rs 20 Lakh for Services).",
    benefit_minimum: 100000,
    benefit_maximum: 5000000,
    subsidy_percentage: 35,
    application_process: "Apply online at PMEGP e-Portal with detailed project report and KYC.",
    application_url: "https://www.kviconline.gov.in/pmegpeportal/pmegphome/index.jsp",
    official_information_url: "https://msme.gov.in/schemes/prime-ministers-employment-generation-programme-pmegp",
    scheme_status: "ACTIVE"
  },
  {
    id: 2,
    scheme_code: "PMFME",
    official_scheme_name: "PM Formalisation of Micro food processing Enterprises (PMFME)",
    short_description: "Financial, technical and business support for upgrading existing micro food processing enterprises and SHGs.",
    ministry_department: "Ministry of Food Processing Industries (MoFPI)",
    implementing_agency: "State Nodal Agencies (SNA) & NIFTEM",
    scheme_level: "CENTRAL",
    state_code: "ALL",
    target_beneficiary: "Micro food processing enterprises, SHGs, Producer Co-operatives",
    scheme_category: "CAPITAL_SUBSIDY",
    benefit_description: "Credit-linked capital subsidy @ 35% of eligible project cost with a maximum ceiling of Rs 10 Lakh per unit.",
    benefit_minimum: 50000,
    benefit_maximum: 1000000,
    subsidy_percentage: 35,
    application_process: "Apply online through the PMFME portal with project report and District Resource Person facilitation.",
    application_url: "https://pmfme.mofpi.gov.in",
    official_information_url: "https://mofpi.gov.in/pmfme",
    scheme_status: "ACTIVE"
  },
  {
    id: 3,
    scheme_code: "STAND_UP_INDIA",
    official_scheme_name: "Stand-Up India Scheme for SC/ST and Women Entrepreneurs",
    short_description: "Bank loans between Rs 10 Lakh and Rs 1 Crore for greenfield enterprises in manufacturing, services or trading.",
    ministry_department: "Department of Financial Services, Ministry of Finance",
    implementing_agency: "Scheduled Commercial Banks & SIDBI",
    scheme_level: "CENTRAL",
    state_code: "ALL",
    target_beneficiary: "SC, ST and Women entrepreneurs setting up greenfield (new) ventures",
    scheme_category: "CREDIT_LOAN",
    benefit_description: "Composite loan between Rs 10 Lakh and Rs 1 Crore covering up to 85% of project cost without third-party collateral.",
    benefit_minimum: 1000000,
    benefit_maximum: 10000000,
    subsidy_percentage: 0,
    application_process: "Apply online at Stand-Up India Portal or at scheduled commercial bank branch.",
    application_url: "https://www.standupmitra.in",
    official_information_url: "https://www.standupmitra.in/Home/SUISchemes",
    scheme_status: "ACTIVE"
  },
  {
    id: 4,
    scheme_code: "PM_VISHWAKARMA",
    official_scheme_name: "PM Vishwakarma Scheme",
    short_description: "End-to-end holistic support to traditional artisans and craftspeople working across 18 approved trades.",
    ministry_department: "Ministry of MSME & Ministry of Skill Development",
    implementing_agency: "MoMSME, MoSDE, and CSC Network",
    scheme_level: "CENTRAL",
    state_code: "ALL",
    target_beneficiary: "Traditional artisans and craftspeople in 18 approved trades",
    scheme_category: "CREDIT_LOAN",
    benefit_description: "Rs 15,000 tool kit incentive, skill stipend Rs 500/day, and collateral-free enterprise loan up to Rs 3 Lakh @ 5% interest.",
    benefit_minimum: 15000,
    benefit_maximum: 300000,
    subsidy_percentage: 8,
    application_process: "Register via Common Services Centres (CSC) with biometrics followed by Gram Panchayat verification.",
    application_url: "https://pmvishwakarma.gov.in",
    official_information_url: "https://pmvishwakarma.gov.in/Home/SchemeGuidelines",
    scheme_status: "ACTIVE"
  },
  {
    id: 5,
    scheme_code: "PUNJAB_IBDP_MSME",
    official_scheme_name: "Punjab Industrial and Business Development Scheme (MSME Fiscal Incentives)",
    short_description: "State capital subsidy up to 25%, 100% electricity duty exemption and stamp duty waiver for Punjab MSMEs.",
    ministry_department: "Department of Industries and Commerce, Government of Punjab",
    implementing_agency: "Punjab Bureau of Investment Promotion (Invest Punjab) & DICs",
    scheme_level: "STATE",
    state_code: "PB",
    target_beneficiary: "Micro, Small and Medium Enterprises physically located in Punjab",
    scheme_category: "CAPITAL_SUBSIDY",
    benefit_description: "Capital subsidy of up to 25% on Fixed Capital Investment capped at Rs 25 Lakh, plus 7-year electricity duty waiver.",
    benefit_minimum: 50000,
    benefit_maximum: 2500000,
    subsidy_percentage: 25,
    application_process: "Apply online at Invest Punjab Business First Portal before commissioning.",
    application_url: "https://pbindustries.gov.in",
    official_information_url: "https://pbindustries.gov.in/static/incentives",
    scheme_status: "ACTIVE"
  }
];

export const defaultRecommendations: RecommendationCard[] = [
  {
    scheme_id: 2,
    scheme_code: "PMFME",
    official_scheme_name: "PM Formalisation of Micro food processing Enterprises (PMFME)",
    ministry_department: "Ministry of Food Processing Industries (MoFPI)",
    scheme_level: "CENTRAL",
    scheme_category: "CAPITAL_SUBSIDY",
    benefit_description: "Credit-linked capital subsidy @ 35% of eligible project cost with a maximum ceiling of Rs 10 Lakh.",
    benefit_minimum: 50000,
    benefit_maximum: 1000000,
    status: "ELIGIBLE",
    summary_explanation: "All mandatory preliminary eligibility conditions satisfied for PMFME.",
    passed_conditions_count: 2,
    failed_conditions_count: 0,
    unknown_conditions_count: 0,
    missing_fields: [],
    missing_documents: [],
    application_url: "https://pmfme.mofpi.gov.in",
    official_information_url: "https://mofpi.gov.in/pmfme",
    evaluation_id: 101
  },
  {
    scheme_id: 5,
    scheme_code: "PUNJAB_IBDP_MSME",
    official_scheme_name: "Punjab Industrial and Business Development Scheme",
    ministry_department: "Department of Industries and Commerce, Punjab",
    scheme_level: "STATE",
    scheme_category: "CAPITAL_SUBSIDY",
    benefit_description: "Capital subsidy up to 25% on Fixed Capital Investment capped at Rs 25 Lakh.",
    benefit_minimum: 50000,
    benefit_maximum: 2500000,
    status: "ELIGIBLE",
    summary_explanation: "State location Punjab (PB) and active Udyam registration confirmed.",
    passed_conditions_count: 2,
    failed_conditions_count: 0,
    unknown_conditions_count: 0,
    missing_fields: [],
    missing_documents: [],
    application_url: "https://pbindustries.gov.in",
    official_information_url: "https://pbindustries.gov.in/static/incentives",
    evaluation_id: 102
  },
  {
    scheme_id: 1,
    scheme_code: "PMEGP",
    official_scheme_name: "Prime Minister's Employment Generation Programme (PMEGP)",
    ministry_department: "Ministry of MSME",
    scheme_level: "CENTRAL",
    scheme_category: "CAPITAL_SUBSIDY",
    benefit_description: "Margin money subsidy of 15% to 35% of project cost (up to Rs 50 Lakh).",
    benefit_minimum: 100000,
    benefit_maximum: 5000000,
    status: "ELIGIBLE",
    summary_explanation: "All mandatory statutory criteria met (Manufacturing, Greenfield, < Rs 50L cost).",
    passed_conditions_count: 5,
    failed_conditions_count: 0,
    unknown_conditions_count: 0,
    missing_fields: [],
    missing_documents: [],
    application_url: "https://www.kviconline.gov.in/pmegpeportal/pmegphome/index.jsp",
    official_information_url: "https://msme.gov.in/schemes/prime-ministers-employment-generation-programme-pmegp",
    evaluation_id: 103
  },
  {
    scheme_id: 3,
    scheme_code: "STAND_UP_INDIA",
    official_scheme_name: "Stand-Up India Scheme for SC/ST and Women Entrepreneurs",
    ministry_department: "Department of Financial Services",
    scheme_level: "CENTRAL",
    scheme_category: "CREDIT_LOAN",
    benefit_description: "Bank loans between Rs 10 Lakh and Rs 1 Crore for greenfield enterprises.",
    benefit_minimum: 1000000,
    benefit_maximum: 10000000,
    status: "NEEDS_VERIFICATION",
    summary_explanation: "Beneficiary qualifies on gender (Female) and caste (SC), but CIBIL clearance undertaking requires applicant upload.",
    passed_conditions_count: 3,
    failed_conditions_count: 0,
    unknown_conditions_count: 1,
    missing_fields: ["applicant.has_prior_default"],
    missing_documents: ["Proof of No Default Undertaking"],
    application_url: "https://www.standupmitra.in",
    official_information_url: "https://www.standupmitra.in/Home/SUISchemes",
    evaluation_id: 104
  },
  {
    scheme_id: 4,
    scheme_code: "PM_VISHWAKARMA",
    official_scheme_name: "PM Vishwakarma Scheme",
    ministry_department: "Ministry of MSME & MoSDE",
    scheme_level: "CENTRAL",
    scheme_category: "CREDIT_LOAN",
    benefit_description: "Artisan toolkit, Rs 500/day training stipend, and loan up to Rs 3 Lakh.",
    benefit_minimum: 15000,
    benefit_maximum: 300000,
    status: "INELIGIBLE",
    summary_explanation: "Enterprise is an automated agro-food processor and does not engage in any of the 18 traditional manual artisan crafts.",
    passed_conditions_count: 1,
    failed_conditions_count: 1,
    unknown_conditions_count: 0,
    missing_fields: [],
    missing_documents: [],
    application_url: "https://pmvishwakarma.gov.in",
    official_information_url: "https://pmvishwakarma.gov.in/Home/SchemeGuidelines",
    evaluation_id: 105
  }
];

export const defaultCriteria: ConditionResult[] = [
  {
    id: 1,
    rule_code: "PMFME_FOOD_PROCESSING_SECTOR",
    rule_name: "Food Processing Sector Activity",
    rule_category: "INDUSTRY",
    is_mandatory: true,
    outcome: "PASS",
    actual_value: true,
    required_condition: "profile.is_food_processing EQ True",
    explanation: "Enterprise is verified as an active food processing unit.",
    official_source_citation: "MoFPI PMFME Scheme Guidelines 2024, Clause 4.1"
  },
  {
    id: 2,
    rule_code: "PMFME_PROJECT_COST_LIMIT",
    rule_name: "Eligible Micro Project Cost (Up to Rs 1 Crore)",
    rule_category: "FINANCIAL_PROJECT_COST",
    is_mandatory: true,
    outcome: "PASS",
    actual_value: 1500000.0,
    required_condition: "profile.project_cost_rs LTE 10000000.0",
    explanation: "Proposed project cost (Rs 15,00,000) is well within the Rs 1 Crore limit.",
    official_source_citation: "MoFPI PMFME Guidelines 2024, Clause 4.2"
  }
];

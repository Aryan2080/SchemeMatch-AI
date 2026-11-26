import React, { useState, useEffect } from 'react';
import { RecommendationCard, EstablishmentProfile, ApplicantData, EnterpriseProfileKYC } from '../types';
import { ApiService, defaultRecommendations } from '../services/api';
import { EligibilityBadge } from '../components/EligibilityBadge';
import { CriterionExplanationModal } from '../components/CriterionExplanationModal';
import { 
  MapPin, 
  Sparkles, 
  FileText, 
  CheckCircle2, 
  AlertTriangle, 
  XCircle, 
  RefreshCw,
  ExternalLink,
  Layers,
  Save,
  Check,
  UserCheck,
  AlertCircle,
  ClipboardList
} from 'lucide-react';

interface EligibilityPageProps {
  onNavigate: (tab: string) => void;
}

type KycTab = 'core' | 'mudra' | 'sclcss' | 'pmegp' | 'sisfs';

const triStateToStr = (val: boolean | null | undefined): string => {
  if (val === true) return 'TRUE';
  if (val === false) return 'FALSE';
  return 'UNVERIFIED';
};

const strToTriState = (s: string): boolean | null => {
  if (s === 'TRUE') return true;
  if (s === 'FALSE') return false;
  return null;
};

export const EligibilityEvaluationPage: React.FC<EligibilityPageProps> = ({ onNavigate: _onNavigate }) => {
  const [selectedEstablishmentId, setSelectedEstablishmentId] = useState<number>(1);
  const [establishmentsList, setEstablishmentsList] = useState<EstablishmentProfile[]>([]);
  const [recommendations, setRecommendations] = useState<RecommendationCard[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [activeModalCard, setActiveModalCard] = useState<RecommendationCard | null>(null);
  const [activeKycTab, setActiveKycTab] = useState<KycTab>('core');

  // Applicant KYC Form State (explicit nulls preserved)
  const [applicantKYC, setApplicantKYC] = useState<ApplicantData>({
    full_name: '',
    gender: 'FEMALE',
    social_category: 'SC',
    age: undefined,
    education_level: '',
    caste_certificate_verified: false,
    has_prior_default: false,
    has_repaid_prior_tarun_loan: null,
  });

  // Enterprise Profile Statutory KYC State (explicit nulls preserved)
  const [profileKYC, setProfileKYC] = useState<EnterpriseProfileKYC>({});

  const [savingKYC, setSavingKYC] = useState<boolean>(false);
  const [kycSuccessMessage, setKycSuccessMessage] = useState<string | null>(null);
  const [kycErrorMessage, setKycErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    ApiService.getEstablishments().then(ests => {
      if (ests && ests.length > 0) {
        setEstablishmentsList(ests);
      }
    });
  }, []);

  const loadEstablishmentData = async (estId: number) => {
    setLoading(true);
    setKycSuccessMessage(null);
    setKycErrorMessage(null);
    try {
      const [recs, app, prof] = await Promise.all([
        ApiService.getRecommendations(estId),
        ApiService.getApplicant(estId),
        ApiService.getActiveProfile(estId),
      ]);

      setRecommendations(recs && recs.length > 0 ? recs : defaultRecommendations);

      if (app) {
        setApplicantKYC({
          full_name: app.full_name ?? '',
          gender: app.gender ?? 'MALE',
          social_category: app.social_category ?? 'GENERAL',
          age: app.age,
          education_level: app.education_level ?? '',
          caste_certificate_verified: Boolean(app.caste_certificate_verified),
          has_prior_default: Boolean(app.has_prior_default),
          has_repaid_prior_tarun_loan: app.has_repaid_prior_tarun_loan ?? null,
        });
      }

      if (prof) {
        setProfileKYC({
          broad_sector: prof.broad_sector ?? '',
          ownership_form: prof.ownership_form ?? '',
          is_new_enterprise: prof.is_new_enterprise ?? null,
          project_cost_rs: prof.project_cost_rs ?? null,
          term_loan_requested_rs: prof.term_loan_requested_rs ?? null,
          plant_machinery_investment_rs: prof.plant_machinery_investment_rs ?? null,
          sc_st_shareholding_pct: prof.sc_st_shareholding_pct ?? null,
          sc_st_controlling_stake: prof.sc_st_controlling_stake ?? null,
          sc_st_ownership_evidence_verified: prof.sc_st_ownership_evidence_verified ?? null,
          is_new_machinery_for_sclcss: prof.is_new_machinery_for_sclcss ?? null,
          sclcss_major_activity: prof.sclcss_major_activity ?? null,
          sclcss_mixed_activity_undertaking_verified: prof.sclcss_mixed_activity_undertaking_verified ?? null,
          pmegp_activity_category: prof.pmegp_activity_category ?? null,
          pmegp_proposed_activity_detail: prof.pmegp_proposed_activity_detail ?? null,
          pmegp_is_retail_outlet: prof.pmegp_is_retail_outlet ?? null,
          pmegp_qualifying_region_exception: prof.pmegp_qualifying_region_exception ?? null,
          pmegp_sells_kvic_sfurti_products: prof.pmegp_sells_kvic_sfurti_products ?? null,
          pmegp_backed_by_mfg_service: prof.pmegp_backed_by_mfg_service ?? null,
          pmegp_activity_evidence_verified: prof.pmegp_activity_evidence_verified ?? null,
          dpiit_recognized: prof.dpiit_recognized ?? null,
          dpiit_recognition_number: prof.dpiit_recognition_number ?? null,
          legal_entity_structure: prof.legal_entity_structure ?? null,
          incorporation_date: prof.incorporation_date ?? null,
          indian_promoter_shareholding_pct: prof.indian_promoter_shareholding_pct ?? null,
          prior_govt_monetary_support_rs: prof.prior_govt_monetary_support_rs ?? null,
        });
      }
    } catch (e) {
      console.warn('Fallback to scenario defaults for establishment', estId, e);
      setRecommendations(defaultRecommendations);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEstablishmentData(selectedEstablishmentId);
  }, [selectedEstablishmentId]);

  const validateClientInputs = (): string | null => {
    if (applicantKYC.age !== undefined && applicantKYC.age !== null && (applicantKYC.age < 14 || applicantKYC.age > 100)) {
      return 'Applicant age must be between 14 and 100 years.';
    }
    if (profileKYC.sc_st_shareholding_pct !== null && profileKYC.sc_st_shareholding_pct !== undefined) {
      if (profileKYC.sc_st_shareholding_pct < 0 || profileKYC.sc_st_shareholding_pct > 100) {
        return 'SC/ST shareholding percentage must be between 0 and 100.';
      }
    }
    if (profileKYC.indian_promoter_shareholding_pct !== null && profileKYC.indian_promoter_shareholding_pct !== undefined) {
      if (profileKYC.indian_promoter_shareholding_pct < 0 || profileKYC.indian_promoter_shareholding_pct > 100) {
        return 'Indian promoter shareholding percentage must be between 0 and 100.';
      }
    }
    return null;
  };

  const handleSaveAndReevaluate = async () => {
    setKycSuccessMessage(null);
    setKycErrorMessage(null);

    const validationErr = validateClientInputs();
    if (validationErr) {
      setKycErrorMessage(validationErr);
      return;
    }

    setSavingKYC(true);
    try {
      // Strip verifier-controlled fields from applicant-facing payloads
      const { caste_certificate_verified: _ccv, ...applicantDeclarations } = applicantKYC;
      const {
        sc_st_ownership_evidence_verified: _soev,
        sclcss_mixed_activity_undertaking_verified: _smauv,
        pmegp_activity_evidence_verified: _paev,
        ...profileDeclarations
      } = profileKYC;

      await ApiService.updateApplicant(selectedEstablishmentId, applicantDeclarations);
      await ApiService.patchActiveProfileKYC(selectedEstablishmentId, profileDeclarations);
      const recs = await ApiService.getRecommendations(selectedEstablishmentId);
      if (recs && recs.length > 0) {
        setRecommendations(recs);
      }
      setKycSuccessMessage('Applicant & enterprise declarations saved; scheme eligibility re-evaluated.');
      setTimeout(() => setKycSuccessMessage(null), 6000);
    } catch (e: any) {
      setKycErrorMessage(`Failed to save KYC updates: ${e?.message || 'Validation or server error'}`);
    } finally {
      setSavingKYC(false);
    }
  };

  const currentEst = establishmentsList.find(e => e.id === selectedEstablishmentId);
  const displayEnterpriseName = currentEst?.enterprise_name || `Establishment #${selectedEstablishmentId}`;
  const displayStateCode = currentEst?.state_code || 'PB';
  const displayLocationType = currentEst?.location_type || 'RURAL';

  const isNonIndividual = Boolean(
    profileKYC.ownership_form &&
      !['PROPRIETARY', 'INDIVIDUAL', 'SOLE_PROPRIETORSHIP', '1', '2', ''].includes(
        String(profileKYC.ownership_form).toUpperCase()
      )
  );
  const isMixedSclcss =
    ['MIXED', 'MANUFACTURING_TRADING', 'SERVICES_TRADING'].includes(String(profileKYC.broad_sector || '').toUpperCase()) ||
    Boolean(profileKYC.sclcss_major_activity);
  const isRetailPmegp =
    profileKYC.pmegp_is_retail_outlet === true ||
    profileKYC.pmegp_activity_category === 'RETAIL_TRADING' ||
    String(profileKYC.broad_sector || '').toUpperCase() === 'TRADING';

  const filteredRecommendations = recommendations.filter(r => {
    if (statusFilter === 'ALL') return true;
    return r.status === statusFilter;
  });

  const countEligible = recommendations.filter(r => r.status === 'ELIGIBLE').length;
  const countVerification = recommendations.filter(r => r.status === 'NEEDS_VERIFICATION').length;
  const countIneligible = recommendations.filter(r => r.status === 'INELIGIBLE').length;

  return (
    <div className="space-y-8 py-4">
      {/* Top Header & Establishment Switcher */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-6 h-6 text-sky-600" />
              Preliminary Scheme Eligibility Matching & Evaluation
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              Deterministic statutory rule evaluation. Results are preliminary checks and do not represent government approval.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-500 whitespace-nowrap">Select Establishment:</span>
            <select
              value={selectedEstablishmentId}
              onChange={(e) => setSelectedEstablishmentId(Number(e.target.value))}
              className="text-xs font-medium rounded-lg border-slate-300 bg-slate-50 py-2 px-3 text-slate-800 focus:ring-sky-500 focus:border-sky-500 shadow-sm"
            >
              {establishmentsList.length > 0 ? (
                establishmentsList.map(est => (
                  <option key={est.id} value={est.id}>
                    Est #{est.id}: {est.establishment_key || ''} — {est.enterprise_name}
                  </option>
                ))
              ) : (
                <option value={1}>Est #1: Default Establishment</option>
              )}
            </select>
          </div>
        </div>

        {/* Enterprise Profile Card Summary */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 p-4 rounded-xl bg-slate-50 border border-slate-200/80 text-xs">
          <div>
            <span className="text-slate-400 font-medium block">Enterprise Name & State</span>
            <strong className="text-slate-900 block text-sm">{displayEnterpriseName}</strong>
            <span className="text-slate-600 flex items-center gap-1 mt-0.5">
              <MapPin className="w-3.5 h-3.5 text-slate-400" /> State: {displayStateCode} ({displayLocationType})
            </span>
          </div>

          <div>
            <span className="text-slate-400 font-medium block">Registered Entrepreneur</span>
            <span className="text-slate-800 font-bold block">{applicantKYC.full_name || 'Unverified'}</span>
            <span className="text-slate-500 block mt-0.5">
              {applicantKYC.gender} • {applicantKYC.social_category} • {applicantKYC.age ?? 'Age Missing'} yrs
            </span>
          </div>

          <div>
            <span className="text-slate-400 font-medium block">Declared Sector & Outlay</span>
            <span className="text-slate-900 font-bold text-sm block">
              {profileKYC.project_cost_rs ? `₹${profileKYC.project_cost_rs.toLocaleString('en-IN')}` : 'Project Cost Unset'}
            </span>
            <span className="text-slate-500">{profileKYC.broad_sector || 'Sector Unset'}</span>
          </div>

          <div className="p-2.5 rounded-lg bg-indigo-50/70 border border-indigo-200/60">
            <div className="flex items-center justify-between text-indigo-900 font-bold mb-0.5">
              <span className="flex items-center gap-1 text-[11px]"><Layers className="w-3 h-3 text-indigo-600" /> Member 1 ML Segment</span>
            </div>
            <strong className="text-indigo-950 text-xs block leading-tight">Contextual Cohort Only</strong>
            <p className="text-[10px] text-indigo-700/80 mt-1 leading-normal italic">
              Cluster membership never influences statutory eligibility.
            </p>
          </div>
        </div>

        {/* Live Scheme-Grouped Applicant & Enterprise KYC Workflow */}
        <div className="p-5 rounded-xl bg-gradient-to-r from-sky-50/50 to-indigo-50/50 border border-sky-200/70 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-sky-200/60 pb-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <UserCheck className="w-4 h-4 text-sky-600" />
                Statutory KYC & Scheme-Specific Declarations
              </h2>
              <p className="text-[11px] text-slate-600">
                Missing or unverified mandatory attributes remain explicit and trigger Needs Verification.
              </p>
            </div>
          </div>

          {/* Scheme KYC Tabs */}
          <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2 text-xs font-semibold">
            {[
              { id: 'core', label: '1. Core Applicant KYC' },
              { id: 'mudra', label: '2. MUDRA Tarun Plus' },
              { id: 'sclcss', label: '3. SCLCSS (SC/ST)' },
              { id: 'pmegp', label: '4. PMEGP Activity' },
              { id: 'sisfs', label: '5. Startup Seed (SISFS)' },
            ].map(tab => (
              <button
                key={tab.id}
                onClick={() => setActiveKycTab(tab.id as KycTab)}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  activeKycTab === tab.id
                    ? 'bg-sky-600 text-white shadow-sm'
                    : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Tab 1: Core Applicant KYC */}
          {activeKycTab === 'core' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 text-xs">
              <div>
                <label className="block text-slate-700 font-semibold mb-1">Entrepreneur Full Name *</label>
                <input
                  type="text"
                  value={applicantKYC.full_name || ''}
                  onChange={(e) => setApplicantKYC({ ...applicantKYC, full_name: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Gender *</label>
                <select
                  value={applicantKYC.gender || 'MALE'}
                  onChange={(e) => setApplicantKYC({ ...applicantKYC, gender: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="FEMALE">FEMALE</option>
                  <option value="MALE">MALE</option>
                  <option value="TRANSGENDER">TRANSGENDER</option>
                  <option value="OTHER">OTHER</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Social Category *</label>
                <select
                  value={applicantKYC.social_category || 'GENERAL'}
                  onChange={(e) => setApplicantKYC({ ...applicantKYC, social_category: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="SC">SC (Scheduled Caste)</option>
                  <option value="ST">ST (Scheduled Tribe)</option>
                  <option value="OBC">OBC (Other Backward Class)</option>
                  <option value="GENERAL">GENERAL</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Applicant Age (Years) *</label>
                <input
                  type="number"
                  min={14}
                  max={100}
                  placeholder="Unverified"
                  value={applicantKYC.age ?? ''}
                  onChange={(e) =>
                    setApplicantKYC({
                      ...applicantKYC,
                      age: e.target.value === '' ? undefined : Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Education Level (Conditional)</label>
                <select
                  value={applicantKYC.education_level || ''}
                  onChange={(e) => setApplicantKYC({ ...applicantKYC, education_level: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="">-- Unverified / Not Provided --</option>
                  <option value="PRIMARY">Below VIII Standard (Primary / Illiterate)</option>
                  <option value="8TH_PASS">VIII Standard Pass</option>
                  <option value="10TH_PASS">X Standard (Secondary)</option>
                  <option value="12TH_PASS">XII Standard (Higher Secondary)</option>
                  <option value="DIPLOMA">Diploma / ITI</option>
                  <option value="GRADUATE">Graduate</option>
                  <option value="POST_GRADUATE">Post-Graduate</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Prior Bank / FI Default Status *</label>
                <select
                  value={applicantKYC.has_prior_default ? 'TRUE' : 'FALSE'}
                  onChange={(e) => setApplicantKYC({ ...applicantKYC, has_prior_default: e.target.value === 'TRUE' })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="FALSE">No Prior Default (Clean Record)</option>
                  <option value="TRUE">Has Prior Loan Default</option>
                </select>
              </div>

              <div className="sm:col-span-2 flex items-end pb-1">
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-semibold text-slate-700">Caste Certificate Verification Status:</span>
                  {applicantKYC.caste_certificate_verified ? (
                    <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold border border-emerald-300">
                      Verified by Authority
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-bold border border-amber-300">
                      Pending Verifier Review (Read-Only)
                    </span>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Tab 2: MUDRA Tarun Plus */}
          {activeKycTab === 'mudra' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="block text-slate-700 font-semibold mb-1">
                  Previously Availed & Repaid MUDRA Tarun Loan? *
                </label>
                <select
                  value={triStateToStr(applicantKYC.has_repaid_prior_tarun_loan)}
                  onChange={(e) =>
                    setApplicantKYC({
                      ...applicantKYC,
                      has_repaid_prior_tarun_loan: strToTriState(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="UNVERIFIED">Unverified / Unknown (Triggers Needs Verification)</option>
                  <option value="TRUE">Yes — Previous Tarun Loan Successfully Repaid</option>
                  <option value="FALSE">No — First-Time Borrower / Not Repaid</option>
                </select>
                <p className="text-[10px] text-slate-500 mt-1">
                  Kept independent from general default status per PMMY Tarun Plus guidelines.
                </p>
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Requested Term Loan Amount (₹) *</label>
                <input
                  type="number"
                  min={0}
                  placeholder="Unverified"
                  value={profileKYC.term_loan_requested_rs ?? ''}
                  onChange={(e) =>
                    setProfileKYC({
                      ...profileKYC,
                      term_loan_requested_rs: e.target.value === '' ? null : Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                />
                <p className="text-[10px] text-slate-500 mt-1">
                  Tarun Plus applies to loans above ₹10,00,000 up to ₹20,00,000.
                </p>
              </div>
            </div>
          )}

          {/* Tab 3: SCLCSS (SC/ST MSE) */}
          {activeKycTab === 'sclcss' && (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Enterprise Broad Sector *</label>
                  <select
                    value={profileKYC.broad_sector || ''}
                    onChange={(e) => setProfileKYC({ ...profileKYC, broad_sector: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  >
                    <option value="">-- Unverified --</option>
                    <option value="MANUFACTURING">Manufacturing Only</option>
                    <option value="SERVICES">Services Only</option>
                    <option value="TRADING">Trading Only (Ineligible for SCLCSS)</option>
                    <option value="MIXED">Mixed (Manufacturing/Service + Trading)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Legal Ownership Form *</label>
                  <select
                    value={profileKYC.ownership_form || ''}
                    onChange={(e) => setProfileKYC({ ...profileKYC, ownership_form: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  >
                    <option value="">-- Unspecified --</option>
                    <option value="PROPRIETARY">Individual / Sole Proprietorship</option>
                    <option value="PARTNERSHIP">Partnership Firm</option>
                    <option value="LLP">Limited Liability Partnership (LLP)</option>
                    <option value="COMPANY">Private / Public Limited Company</option>
                    <option value="COOPERATIVE">Co-operative Society</option>
                  </select>
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Eligible Plant & Machinery Investment (₹) *</label>
                  <input
                    type="number"
                    min={0}
                    placeholder="Unverified (not inferred from ASUSE)"
                    value={profileKYC.plant_machinery_investment_rs ?? ''}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        plant_machinery_investment_rs: e.target.value === '' ? null : Number(e.target.value),
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Brand-New Machinery Declaration *</label>
                  <select
                    value={triStateToStr(profileKYC.is_new_machinery_for_sclcss)}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        is_new_machinery_for_sclcss: strToTriState(e.target.value),
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  >
                    <option value="UNVERIFIED">Unverified / Not Declared</option>
                    <option value="TRUE">Confirmed Brand-New Plant & Machinery</option>
                    <option value="FALSE">Second-Hand / Locally Fabricated (Ineligible)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Institutional Term Loan Amount (₹) *</label>
                  <input
                    type="number"
                    min={0}
                    placeholder="Unverified"
                    value={profileKYC.term_loan_requested_rs ?? ''}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        term_loan_requested_rs: e.target.value === '' ? null : Number(e.target.value),
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  />
                </div>
              </div>

              {/* Conditional Mixed-Activity Controls */}
              {isMixedSclcss && (
                <div className="p-3 rounded-lg bg-amber-50/70 border border-amber-200 grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-amber-950 font-semibold mb-1">
                      Major Enterprise Activity (Conditional for Mixed Units) *
                    </label>
                    <select
                      value={profileKYC.sclcss_major_activity || ''}
                      onChange={(e) =>
                        setProfileKYC({
                          ...profileKYC,
                          sclcss_major_activity: e.target.value === '' ? null : e.target.value,
                        })
                      }
                      className="w-full rounded-lg border border-amber-300 px-3 py-1.5 bg-white text-slate-900"
                    >
                      <option value="">-- Unverified --</option>
                      <option value="MANUFACTURING">Manufacturing</option>
                      <option value="SERVICES">Services</option>
                      <option value="TRADING">Trading (Ineligible)</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-amber-950 font-semibold mb-1">
                      Mixed-Activity Undertaking Status (Verifier-Controlled)
                    </label>
                    <div className="px-3 py-1.5 rounded-lg border border-amber-200 bg-white text-slate-700 font-semibold">
                      {profileKYC.sclcss_mixed_activity_undertaking_verified === true
                        ? 'Verified by Authority'
                        : profileKYC.sclcss_mixed_activity_undertaking_verified === false
                        ? 'Rejected / Not Confirmed'
                        : 'Pending Verifier Review (Read-Only)'}
                    </div>
                  </div>
                </div>
              )}

              {/* Conditional Non-Individual SC/ST Ownership Controls */}
              {isNonIndividual && (
                <div className="p-3 rounded-lg bg-indigo-50/70 border border-indigo-200 grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-indigo-950 font-semibold mb-1">
                      Dedicated SC/ST Shareholding (%) *
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      placeholder="Unverified"
                      value={profileKYC.sc_st_shareholding_pct ?? ''}
                      onChange={(e) =>
                        setProfileKYC({
                          ...profileKYC,
                          sc_st_shareholding_pct: e.target.value === '' ? null : Number(e.target.value),
                        })
                      }
                      className="w-full rounded-lg border border-indigo-300 px-3 py-1.5 bg-white text-slate-900"
                    />
                  </div>

                  <div>
                    <label className="block text-indigo-950 font-semibold mb-1">
                      SC/ST Controlling Stake? *
                    </label>
                    <select
                      value={triStateToStr(profileKYC.sc_st_controlling_stake)}
                      onChange={(e) =>
                        setProfileKYC({
                          ...profileKYC,
                          sc_st_controlling_stake: strToTriState(e.target.value),
                        })
                      }
                      className="w-full rounded-lg border border-indigo-300 px-3 py-1.5 bg-white text-slate-900"
                    >
                      <option value="UNVERIFIED">Unverified</option>
                      <option value="TRUE">Yes — SC/ST Partners/Promoters Control</option>
                      <option value="FALSE">No</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-indigo-950 font-semibold mb-1">
                      SC/ST Ownership Proof Status (Verifier-Controlled)
                    </label>
                    <div className="px-3 py-1.5 rounded-lg border border-indigo-200 bg-white text-slate-700 font-semibold">
                      {profileKYC.sc_st_ownership_evidence_verified === true
                        ? 'Verified by Authority'
                        : profileKYC.sc_st_ownership_evidence_verified === false
                        ? 'Rejected / Insufficient'
                        : 'Pending Verifier Review (Read-Only)'}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Tab 4: PMEGP Activity & Exceptions */}
          {activeKycTab === 'pmegp' && (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Structured Activity Classification *</label>
                  <select
                    value={profileKYC.pmegp_activity_category || ''}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        pmegp_activity_category: e.target.value === '' ? null : e.target.value,
                        pmegp_is_retail_outlet: e.target.value === 'RETAIL_TRADING' ? true : profileKYC.pmegp_is_retail_outlet,
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  >
                    <option value="">-- Unverified / Not Classified --</option>
                    <option value="MANUFACTURING">Manufacturing Unit</option>
                    <option value="PROCESSING">Agro / Value-Added Processing</option>
                    <option value="SERVICES">Service Enterprise</option>
                    <option value="RETAIL_TRADING">Retail / Sales Outlet (Subject to Exception)</option>
                    <option value="PROHIBITED_NEGATIVE_LIST">Prohibited Negative-List Activity (Meat/Intoxicants/Banned Plastics)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Proposed Business Activity Description</label>
                  <input
                    type="text"
                    placeholder="e.g., Cold-pressed mustard oil mill"
                    value={profileKYC.pmegp_proposed_activity_detail || ''}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        pmegp_proposed_activity_detail: e.target.value === '' ? null : e.target.value,
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  />
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Proposed Project Cost (₹) *</label>
                  <input
                    type="number"
                    min={0}
                    placeholder="Unverified"
                    value={profileKYC.project_cost_rs ?? ''}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        project_cost_rs: e.target.value === '' ? null : Number(e.target.value),
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Is Proposed Unit a Retail / Trading Outlet?</label>
                  <select
                    value={triStateToStr(profileKYC.pmegp_is_retail_outlet)}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        pmegp_is_retail_outlet: strToTriState(e.target.value),
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  >
                    <option value="UNVERIFIED">Unverified</option>
                    <option value="FALSE">No (Manufacturing / Service Unit)</option>
                    <option value="TRUE">Yes (Retail / Sales Outlet)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Activity & Negative-List Evidence Status (Verifier-Controlled)</label>
                  <div className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 font-semibold">
                    {profileKYC.pmegp_activity_evidence_verified === true
                      ? 'Verified by Authority'
                      : profileKYC.pmegp_activity_evidence_verified === false
                      ? 'Rejected / Insufficient'
                      : 'Pending Verifier Review (Read-Only)'}
                  </div>
                </div>
              </div>

              {/* Conditional Retail/Trading Exception Controls */}
              {isRetailPmegp && (
                <div className="p-3 rounded-lg bg-amber-50/70 border border-amber-200 grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-amber-950 font-semibold mb-1">Qualifying Regional Exception</label>
                    <select
                      value={profileKYC.pmegp_qualifying_region_exception || ''}
                      onChange={(e) =>
                        setProfileKYC({
                          ...profileKYC,
                          pmegp_qualifying_region_exception: e.target.value === '' ? null : e.target.value,
                        })
                      }
                      className="w-full rounded-lg border border-amber-300 px-3 py-1.5 bg-white text-slate-900"
                    >
                      <option value="">-- Unverified --</option>
                      <option value="NONE">None (Outside NER/LWE/A&N)</option>
                      <option value="NER">North Eastern Region (NER)</option>
                      <option value="LWE_DISTRICT">LWE-Affected District</option>
                      <option value="ANDAMAN_NICOBAR">Andaman & Nicobar Islands</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-amber-950 font-semibold mb-1">Sells Khadi / PMEGP / SFURTI Products?</label>
                    <select
                      value={triStateToStr(profileKYC.pmegp_sells_kvic_sfurti_products)}
                      onChange={(e) =>
                        setProfileKYC({
                          ...profileKYC,
                          pmegp_sells_kvic_sfurti_products: strToTriState(e.target.value),
                        })
                      }
                      className="w-full rounded-lg border border-amber-300 px-3 py-1.5 bg-white text-slate-900"
                    >
                      <option value="UNVERIFIED">Unverified</option>
                      <option value="TRUE">Yes</option>
                      <option value="FALSE">No</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-amber-950 font-semibold mb-1">Backed by Mfg / Processing / Service Facility?</label>
                    <select
                      value={triStateToStr(profileKYC.pmegp_backed_by_mfg_service)}
                      onChange={(e) =>
                        setProfileKYC({
                          ...profileKYC,
                          pmegp_backed_by_mfg_service: strToTriState(e.target.value),
                        })
                      }
                      className="w-full rounded-lg border border-amber-300 px-3 py-1.5 bg-white text-slate-900"
                    >
                      <option value="UNVERIFIED">Unverified</option>
                      <option value="TRUE">Yes</option>
                      <option value="FALSE">No</option>
                    </select>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Tab 5: Startup India Seed Fund (SISFS) */}
          {activeKycTab === 'sisfs' && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="block text-slate-700 font-semibold mb-1">DPIIT Startup Recognition Status *</label>
                <select
                  value={triStateToStr(profileKYC.dpiit_recognized)}
                  onChange={(e) =>
                    setProfileKYC({
                      ...profileKYC,
                      dpiit_recognized: strToTriState(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="UNVERIFIED">Unverified</option>
                  <option value="TRUE">Yes — DPIIT Recognized</option>
                  <option value="FALSE">No (Ineligible)</option>
                </select>
              </div>

              {profileKYC.dpiit_recognized === true && (
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">DPIIT Recognition Number *</label>
                  <input
                    type="text"
                    placeholder="e.g., DIPP12345"
                    value={profileKYC.dpiit_recognition_number || ''}
                    onChange={(e) =>
                      setProfileKYC({
                        ...profileKYC,
                        dpiit_recognition_number: e.target.value === '' ? null : e.target.value,
                      })
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                  />
                </div>
              )}

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Legal Entity Structure *</label>
                <select
                  value={profileKYC.legal_entity_structure || ''}
                  onChange={(e) =>
                    setProfileKYC({
                      ...profileKYC,
                      legal_entity_structure: e.target.value === '' ? null : e.target.value,
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                >
                  <option value="">-- Unverified --</option>
                  <option value="PRIVATE_LIMITED">Private Limited Company</option>
                  <option value="LLP">Limited Liability Partnership (LLP)</option>
                  <option value="REGISTERED_PARTNERSHIP">Registered Partnership Firm</option>
                  <option value="PROPRIETORSHIP">Sole Proprietorship (Ineligible for SISFS)</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Formal Incorporation Date *</label>
                <input
                  type="date"
                  value={profileKYC.incorporation_date || ''}
                  onChange={(e) =>
                    setProfileKYC({
                      ...profileKYC,
                      incorporation_date: e.target.value === '' ? null : e.target.value,
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Indian Promoter Shareholding (%) *</label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  placeholder="Unverified (Min 51%)"
                  value={profileKYC.indian_promoter_shareholding_pct ?? ''}
                  onChange={(e) =>
                    setProfileKYC({
                      ...profileKYC,
                      indian_promoter_shareholding_pct: e.target.value === '' ? null : Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                />
              </div>

              <div>
                <label className="block text-slate-700 font-semibold mb-1">Prior Govt Monetary Support Received (₹) *</label>
                <input
                  type="number"
                  min={0}
                  placeholder="Unverified (Max ₹10 Lakh)"
                  value={profileKYC.prior_govt_monetary_support_rs ?? ''}
                  onChange={(e) =>
                    setProfileKYC({
                      ...profileKYC,
                      prior_govt_monetary_support_rs: e.target.value === '' ? null : Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-slate-900"
                />
              </div>
            </div>
          )}

          {/* Submit & Feedback Bar */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2 border-t border-sky-200/60">
            <span className="text-[11px] text-slate-500">
              Only submitted KYC fields are updated; existing ASUSE & ML profile attributes are preserved.
            </span>

            <button
              onClick={handleSaveAndReevaluate}
              disabled={savingKYC}
              className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white font-bold text-xs transition-all shadow-sm disabled:opacity-50"
            >
              {savingKYC ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
              {savingKYC ? 'Re-evaluating Schemes...' : 'Save KYC & Re-evaluate Statutory Rules'}
            </button>
          </div>

          {kycErrorMessage && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-300 text-rose-900 text-xs font-medium flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
              {kycErrorMessage}
            </div>
          )}

          {kycSuccessMessage && (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-300 text-emerald-900 text-xs font-medium flex items-center gap-2">
              <Check className="w-4 h-4 text-emerald-600 shrink-0" />
              {kycSuccessMessage}
            </div>
          )}
        </div>
      </div>

      {/* Filter Tabs & Quick Tallies */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2 p-1 rounded-xl bg-slate-200/70 text-xs font-semibold">
          <button
            onClick={() => setStatusFilter('ALL')}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              statusFilter === 'ALL' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All Programmes ({recommendations.length})
          </button>
          <button
            onClick={() => setStatusFilter('ELIGIBLE')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
              statusFilter === 'ELIGIBLE' ? 'bg-white text-emerald-800 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            Eligible ({countEligible})
          </button>
          <button
            onClick={() => setStatusFilter('NEEDS_VERIFICATION')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
              statusFilter === 'NEEDS_VERIFICATION' ? 'bg-white text-amber-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            Needs Verification ({countVerification})
          </button>
          <button
            onClick={() => setStatusFilter('INELIGIBLE')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
              statusFilter === 'INELIGIBLE' ? 'bg-white text-rose-800 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <XCircle className="w-3.5 h-3.5 text-rose-600" />
            Ineligible ({countIneligible})
          </button>
        </div>

        <span className="text-xs text-slate-500 font-medium">
          Showing {filteredRecommendations.length} scheme evaluations {loading && '(Refreshing...)'}
        </span>
      </div>

      {/* Recommendation Cards List */}
      <div className="space-y-4">
        {filteredRecommendations.map((card, idx) => (
          <div 
            key={idx}
            className={`p-6 rounded-2xl bg-white border transition-all ${
              card.status === 'ELIGIBLE' 
                ? 'border-emerald-200/80 shadow-sm hover:border-emerald-300' 
                : card.status === 'NEEDS_VERIFICATION'
                ? 'border-amber-200/90 shadow-sm hover:border-amber-300'
                : 'border-slate-200 bg-slate-50/50 opacity-90'
            }`}
          >
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-2 max-w-2xl">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-800">
                    {card.scheme_code}
                  </span>
                  <EligibilityBadge status={card.status} size="sm" />
                  {card.incubator_assessment_status && (
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 border border-indigo-200">
                      Incubator Selection: {card.incubator_assessment_status}
                    </span>
                  )}
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wide">
                    {card.scheme_level} • {card.scheme_category.replace('_', ' ')}
                  </span>
                </div>

                <h3 className="text-lg font-bold text-slate-900">{card.official_scheme_name}</h3>
                <p className="text-xs text-slate-600 leading-relaxed font-normal">{card.summary_explanation}</p>
                
                <div className="flex flex-wrap gap-4 text-xs font-medium pt-1">
                  <span className="text-slate-900 font-semibold">
                    Assistance: {card.benefit_description}
                  </span>
                  {card.benefit_maximum && (
                    <span className="text-sky-700 font-bold">
                      Ceiling: ₹{card.benefit_maximum.toLocaleString('en-IN')}
                    </span>
                  )}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex flex-col sm:flex-row lg:flex-col gap-2 shrink-0 lg:w-56">
                <button
                  onClick={() => setActiveModalCard(card)}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-900 text-white font-medium text-xs hover:bg-slate-800 transition-colors shadow-sm"
                >
                  <FileText className="w-3.5 h-3.5 text-sky-400" />
                  View Rule Breakdown
                </button>

                <a
                  href={card.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-white border border-slate-300 text-slate-700 font-medium text-xs hover:bg-slate-100 transition-colors"
                >
                  Apply on Portal <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </div>

            {/* SISFS Separate Incubator Assessment Notice */}
            {card.incubator_assessment_dimensions && card.incubator_assessment_dimensions.length > 0 && (
              <div className="mt-4 pt-3 border-t border-indigo-200/70 bg-indigo-50/40 p-3 rounded-xl text-xs text-indigo-950 space-y-1.5">
                <div className="flex items-center justify-between font-bold">
                  <span className="flex items-center gap-1.5">
                    <ClipboardList className="w-4 h-4 text-indigo-600" />
                    Statutory Eligibility: {card.statutory_eligibility} | Incubator Assessment: {card.incubator_assessment_status}
                  </span>
                </div>
                <p className="text-[11px] text-indigo-800">
                  Meeting statutory checks does not grant funding approval. Incubators separately evaluate: {card.incubator_assessment_dimensions.join(' • ')}
                </p>
              </div>
            )}

            {/* If Needs Verification, display quick actionable missing items banner */}
            {card.status === 'NEEDS_VERIFICATION' && (
              <div className="mt-4 pt-3 border-t border-amber-200/60 flex items-center justify-between text-xs text-amber-900 bg-amber-50/50 p-3 rounded-xl">
                <span className="flex items-center gap-1.5 font-medium">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  {card.unknown_conditions_count || 1} statutory attribute requires verification before final qualification.
                </span>
                <button
                  onClick={() => setActiveModalCard(card)}
                  className="font-bold underline text-amber-800 hover:text-amber-950"
                >
                  Inspect Missing Items
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Criterion Explanation Deep-Dive Modal */}
      <CriterionExplanationModal
        card={activeModalCard}
        onClose={() => setActiveModalCard(null)}
      />
    </div>
  );
};

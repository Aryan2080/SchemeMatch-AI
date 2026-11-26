import React from 'react';
import { 
  Landmark, 
  Layers, 
  CheckCircle2, 
  ShieldAlert, 
  ArrowRight, 
  Sparkles, 
  FileCheck, 
  BarChart3, 
  Workflow, 
  Lock 
} from 'lucide-react';

interface LandingPageProps {
  onNavigate: (tab: string) => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onNavigate }) => {
  return (
    <div className="space-y-16 py-6">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-8 sm:p-12 lg:p-16 shadow-xl border border-slate-800">
        <div className="absolute top-0 right-0 -mr-16 -mt-16 w-96 h-96 rounded-full bg-sky-500/10 blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-0 -ml-16 -mb-16 w-96 h-96 rounded-full bg-indigo-500/10 blur-3xl pointer-events-none" />

        <div className="relative max-w-3xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-500/10 border border-sky-400/20 text-sky-300 text-xs font-semibold tracking-wide uppercase">
            <Sparkles className="w-3.5 h-3.5 text-sky-400" />
            ASUSE 2025 Enterprise Clustering & Verified Scheme Matching
          </div>
          
          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-white leading-tight">
            Bridging Marginalized Entrepreneurs with Government Financial Assistance.
          </h1>

          <p className="text-slate-300 text-base sm:text-lg leading-relaxed font-normal">
            SchemeMatch unites <strong>Unsupervised Machine Learning (Member 1)</strong> with 
            an <strong>Authoritative Scheme Intelligence & Deterministic Eligibility Engine (Member 2)</strong>. 
            Evaluate subsidies, credit assistance, and grants with complete criterion-by-criterion transparency.
          </p>

          <div className="pt-2 flex flex-wrap gap-4 items-center">
            <button
              onClick={() => onNavigate('matching')}
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-sky-500 text-white font-semibold text-sm hover:bg-sky-400 transition-all shadow-lg shadow-sky-500/25 active:scale-95"
            >
              Evaluate My Scheme Eligibility
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              onClick={() => onNavigate('discovery')}
              className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-slate-800/80 text-slate-200 font-semibold text-sm hover:bg-slate-700/80 border border-slate-700 transition-colors"
            >
              Browse 18 Verified Schemes
            </button>
          </div>

          <div className="pt-4 flex flex-wrap gap-6 text-xs text-slate-400 border-t border-slate-800/80">
            <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-emerald-400" /> 3-State Evaluation (Pass / Fail / Unknown)</span>
            <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-emerald-400" /> Traceable Official Citations</span>
            <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-emerald-400" /> No LLM Hallucinations</span>
          </div>
        </div>
      </section>

      {/* Two-Stage Architectural Workflow */}
      <section className="space-y-8">
        <div className="text-center max-w-2xl mx-auto space-y-2">
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            Two Connected Stages. One Integrated Solution.
          </h2>
          <p className="text-sm text-slate-600">
            Clear separation of responsibilities guarantees machine learning insight without compromising legal statutory compliance.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          {/* Member 1 Card */}
          <div className="p-8 rounded-2xl bg-white border border-slate-200 shadow-sm hover:shadow-md transition-shadow space-y-4">
            <div className="flex items-center justify-between">
              <span className="px-3 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
                Stage 1 — Member 1 Workstream
              </span>
              <BarChart3 className="w-6 h-6 text-indigo-600" />
            </div>
            <h3 className="text-xl font-bold text-slate-900">ASUSE 2025 Data Science & Clustering</h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              Analyzes micro-enterprise survey data from the Annual Survey of Unincorporated Sector Enterprises (ASUSE 2025)
              to segment enterprises based on business characteristics:
            </p>
            <ul className="space-y-2 text-xs text-slate-700">
              <li className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-500" />
                <strong>Numerical CORE6 Features:</strong> Receipts sum, employment headcount, owner tenure, opex, GVA, and fixed assets.
              </li>
              <li className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-500" />
                <strong>Categorical Attributes:</strong> Ownership form, NIC section, accounting, assistance status.
              </li>
              <li className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-500" />
                <strong>Unsupervised Archetypes:</strong> Rural Agro, Urban Light Engineering, Traditional Artisans, Street Vendors.
              </li>
            </ul>
            <div className="p-3 rounded-lg bg-indigo-50/60 border border-indigo-100 text-[11px] text-indigo-900 leading-relaxed">
              <strong>Non-Interference Rule:</strong> Unsupervised clusters discover enterprise cohorts but 
              <em> never determine legal scheme eligibility</em>.
            </div>
          </div>

          {/* Member 2 Card */}
          <div className="p-8 rounded-2xl bg-white border border-slate-200 shadow-sm hover:shadow-md transition-shadow space-y-4">
            <div className="flex items-center justify-between">
              <span className="px-3 py-1 rounded-full text-xs font-bold bg-sky-50 text-sky-800 border border-sky-200">
                Stage 2 — Member 2 Workstream (Active Application)
              </span>
              <Workflow className="w-6 h-6 text-sky-600" />
            </div>
            <h3 className="text-xl font-bold text-slate-900">Scheme Intelligence & Eligibility Engine</h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              Maintains an authoritative, verified knowledge base of government schemes and executes 
              deterministic rule evaluation against enterprise parameters:
            </p>
            <ul className="space-y-2 text-xs text-slate-700">
              <li className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-sky-500" />
                <strong>18 Verified Schemes:</strong> PMEGP, MUDRA (Shishu/Kishore/Tarun), Stand-Up India, PM Vishwakarma, PMFME, State incentives.
              </li>
              <li className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-sky-500" />
                <strong>Deterministic Rule Evaluator:</strong> AST comparison operators (GT, LTE, BETWEEN, IN) with zero arbitrary eval().
              </li>
              <li className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-sky-500" />
                <strong>Three-State Resolution:</strong> Distinguishes Eligible, Ineligible, and Needs Verification with actionable missing checklists.
              </li>
            </ul>
            <div className="p-3 rounded-lg bg-sky-50/60 border border-sky-100 text-[11px] text-sky-900 leading-relaxed">
              <strong>Statutory Compliance:</strong> Every active rule links to official clauses from KVIC, DFS, MoMSME, MoFPI or State DIC guidelines.
            </div>
          </div>
        </div>
      </section>

      {/* Featured Assistance Categories */}
      <section className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Assistance Programmes by Category</h2>
            <p className="text-xs text-slate-500">Discover support for manufacturing, services, traditional crafts and rural value addition</p>
          </div>
          <button 
            onClick={() => onNavigate('discovery')}
            className="text-xs font-semibold text-sky-600 hover:text-sky-700 flex items-center gap-1"
          >
            Explore all 18 programmes <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="p-5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 transition-all">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center font-bold text-sm mb-3">
              ₹
            </div>
            <h3 className="font-bold text-slate-900 text-sm mb-1">Capital Subsidies</h3>
            <p className="text-xs text-slate-500 mb-3">Up to 35% margin money subsidy on project cost for greenfield units (PMEGP, PMFME).</p>
            <span className="text-[11px] text-emerald-700 font-semibold">Up to ₹50 Lakh subsidy</span>
          </div>

          <div className="p-5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 transition-all">
            <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center font-bold text-sm mb-3">
              🛡️
            </div>
            <h3 className="font-bold text-slate-900 text-sm mb-1">Collateral-Free Credit</h3>
            <p className="text-xs text-slate-500 mb-3">MUDRA micro loans (Shishu, Kishore, Tarun) and CGTMSE guarantee cover up to ₹5 Crore.</p>
            <span className="text-[11px] text-sky-700 font-semibold">Zero mortgage loans</span>
          </div>

          <div className="p-5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 transition-all">
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center font-bold text-sm mb-3">
              🛠️
            </div>
            <h3 className="font-bold text-slate-900 text-sm mb-1">Traditional Artisans</h3>
            <p className="text-xs text-slate-500 mb-3">PM Vishwakarma toolkits, skill stipends (₹500/day) and 5% concessional credit up to ₹3 Lakh.</p>
            <span className="text-[11px] text-purple-700 font-semibold">18 designated trades</span>
          </div>

          <div className="p-5 rounded-xl bg-white border border-slate-200 hover:border-slate-300 transition-all">
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center font-bold text-sm mb-3">
              👩
            </div>
            <h3 className="font-bold text-slate-900 text-sm mb-1">Women & Affirmative Action</h3>
            <p className="text-xs text-slate-500 mb-3">Stand-Up India (Rs 10L - Rs 1Cr), DAY-NRLM SHG bank linkage, and National SC-ST Hub capital grants.</p>
            <span className="text-[11px] text-amber-700 font-semibold">Priority quotas & rates</span>
          </div>
        </div>
      </section>

      {/* Trust & Methodology Callout */}
      <section className="p-8 rounded-2xl bg-slate-100 border border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-6">
        <div className="space-y-1">
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Lock className="w-4 h-4 text-slate-700" />
            Designed Under Digital Personal Data Protection (DPDP) Rules 2025
          </h3>
          <p className="text-xs text-slate-600 max-w-2xl leading-relaxed">
            Enterprise profiles are evaluated locally using isolated deterministic rule logic. 
            No sensitive individual identity attributes are inferred or shared without applicant consent.
          </p>
        </div>
        <button
          onClick={() => onNavigate('member1')}
          className="px-4 py-2 rounded-lg bg-white border border-slate-300 text-slate-800 text-xs font-semibold hover:bg-slate-50 transition-colors shrink-0"
        >
          View Data Dictionary & Contract
        </button>
      </section>
    </div>
  );
};

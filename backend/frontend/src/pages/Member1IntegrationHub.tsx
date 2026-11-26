import React, { useState } from 'react';
import { 
  Database, 
  Layers, 
  ShieldCheck, 
  Code2, 
  CheckCircle2, 
  AlertTriangle, 
  Workflow, 
  Terminal, 
  Sparkles 
} from 'lucide-react';

export const Member1IntegrationHub: React.FC = () => {
  const [ingestSuccess, setIngestSuccess] = useState<boolean>(false);
  const [selectedClusterTab, setSelectedClusterTab] = useState<number>(3);

  const handleSimulateIngest = () => {
    setIngestSuccess(true);
    setTimeout(() => setIngestSuccess(false), 5000);
  };

  return (
    <div className="space-y-8 py-4">
      {/* Header */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
        <div className="flex items-center gap-2">
          <span className="px-2.5 py-0.5 rounded text-xs font-mono font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
            CONTRACT VERSION 2.0.0 (K-Prototypes)
          </span>
          <span className="text-xs font-semibold text-slate-500">ASUSE 2025 Enterprise Survey Canonical Format</span>
        </div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Database className="w-6 h-6 text-indigo-600" />
          Member 1 (Data Science & ML) Integration Contract
        </h1>
        <p className="text-xs text-slate-600 leading-relaxed max-w-4xl">
          Member 1 performs establishment segmentation on the ASUSE 2025 dataset using unsupervised machine learning. 
          Member 2 consumes approved feature outputs via this dedicated adapter contract to evaluate scheme eligibility deterministically.
        </p>
      </div>

      {/* Non-Interference Guarantee Banner */}
      <div className="p-5 rounded-2xl bg-indigo-950 text-white shadow-md border border-indigo-900 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="space-y-1">
          <h2 className="text-sm font-bold text-indigo-200 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            Mandatory Non-Interference Guarantee
          </h2>
          <p className="text-xs text-indigo-300 max-w-3xl leading-relaxed">
            Unsupervised cluster labels (e.g. <em>Cluster 3: Rural Agro-Processing</em>) provide contextual cohort insight only. 
            The rule engine NEVER uses a cluster label as legal proof of qualification. 
            Eligibility is evaluated solely against verified statutory conditions.
          </p>
        </div>
        <button
          onClick={handleSimulateIngest}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-500 transition-all shrink-0 active:scale-95 shadow-lg"
        >
          Simulate Contract Ingestion
        </button>
      </div>

      {ingestSuccess && (
        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs font-medium flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          Successfully verified and ingested Member 1 profile schema without modifying canonical ASUSE master datasets!
        </div>
      )}

      {/* Contract Features Matrix */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Numerical CORE6 */}
        <div className="p-6 rounded-2xl bg-white border border-slate-200 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
              <Code2 className="w-4 h-4 text-sky-600" />
              ASUSE 2025 Numerical CORE6 Feature Group
            </h3>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700">Float / Integer</span>
          </div>
          <p className="text-xs text-slate-500 leading-normal">
            Continuous enterprise attributes engineered from the official ASUSE survey schedule:
          </p>
          <div className="space-y-2 font-mono text-xs">
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="font-bold text-sky-900">receipts_component_sum_rs</span>
              <p className="text-[11px] text-slate-600 font-sans mt-0.5">Sum of gross receipts from enterprise operations (INR).</p>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="font-bold text-sky-900">employment_total_headcount</span>
              <p className="text-[11px] text-slate-600 font-sans mt-0.5">Total working headcount (hired, full-time, and household workers).</p>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="font-bold text-sky-900">tenure_under_current_owner_at_location</span>
              <p className="text-[11px] text-slate-600 font-sans mt-0.5">Operating tenure under current entrepreneur (Years). <em>Not total enterprise age</em>.</p>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="font-bold text-sky-900">opex_total_rs</span>
              <p className="text-[11px] text-slate-600 font-sans mt-0.5">Total operating expenditure across raw materials, rent, and wages.</p>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="font-bold text-sky-900">gross_value_added_market_rs</span>
              <p className="text-[11px] text-slate-600 font-sans mt-0.5">Gross Value Added at market prices. <em>Not net profit or owner income</em>.</p>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <span className="font-bold text-sky-900">fixed_assets_owned_market_value_rs</span>
              <p className="text-[11px] text-slate-600 font-sans mt-0.5">Market value of physical fixed assets. <em>Not eligible plant & machinery investment</em>.</p>
            </div>
          </div>
        </div>

        {/* Categorical Features & Cluster Metadata */}
        <div className="space-y-6">
          <div className="p-6 rounded-2xl bg-white border border-slate-200 space-y-4">
            <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
              <Layers className="w-4 h-4 text-indigo-600" />
              Categorical Survey Classification Codes
            </h3>
            <div className="space-y-2 text-xs">
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
                <span className="font-mono font-bold text-slate-800">ownership_form</span>
                <span className="text-slate-500">Gender-Neutral: PROPRIETARY, PARTNERSHIP, SHG</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
                <span className="font-mono font-bold text-slate-800">nic_section</span>
                <span className="text-slate-500">1-Letter Section: C (Mfg), G (Trade), I (Service)</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
                <span className="font-mono font-bold text-slate-800">b2i227</span>
                <span className="text-slate-500">Registered under any Act/Authority (1=Yes, 2=No)</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
                <span className="font-mono font-bold text-slate-800">b2i222</span>
                <span className="text-slate-500">Used Computer in last 365 days (1=Yes, 2=No)</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
                <span className="font-mono font-bold text-slate-800">b2i223</span>
                <span className="text-slate-500">Used Internet in last 365 days (1=Yes, 2=No)</span>
              </div>
            </div>
          </div>

          {/* Semantic Disclaimers */}
          <div className="p-6 rounded-2xl bg-amber-50/70 border border-amber-200 space-y-3 text-xs">
            <h4 className="font-bold text-amber-900 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-amber-600" />
              Member 2 Semantic Safety Disclaimers
            </h4>
            <ul className="space-y-1.5 text-amber-950/90 list-disc pl-4">
              <li>Current-owner tenure does <strong>not</strong> represent overall enterprise age.</li>
              <li>Fixed asset market value does <strong>not</strong> represent eligible machinery investment.</li>
              <li>Receipts component sum is <strong>not</strong> legally audited turnover.</li>
              <li>Gross value added is <strong>not</strong> owner net personal income.</li>
              <li>Ownership form is <strong>gender-neutral</strong> and does not establish proprietor gender.</li>
              <li>b2i222 and b2i223 measure <strong>computer/internet adoption</strong>, not accounting practices.</li>
              <li>Cluster labels provide cohort context and <strong>never</strong> grant statutory eligibility.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};

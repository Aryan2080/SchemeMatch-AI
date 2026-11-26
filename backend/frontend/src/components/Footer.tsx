import React from 'react';
import { ShieldAlert, ExternalLink } from 'lucide-react';

export const Footer: React.FC = () => {
  return (
    <footer className="bg-slate-900 text-slate-300 mt-20 border-t border-slate-800">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 mb-8">
          <div className="md:col-span-2">
            <h3 className="text-white font-bold text-lg mb-2">SchemeMatch Platform</h3>
            <p className="text-sm text-slate-400 leading-relaxed mb-4">
              AI-driven government financial assistance discovery connecting unincorporated enterprises
              with Central and State subsidies, loans, and grants through deterministic eligibility rules.
            </p>
            <div className="flex items-start gap-2.5 p-3 rounded-lg bg-slate-800/80 border border-slate-700/60 text-xs text-amber-300/90 leading-normal">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>
                <strong>Statutory Disclaimer:</strong> SchemeMatch provides preliminary eligibility guidance only.
                Final sanction rests entirely with the competent government department. Unsupervised cluster labels
                provide context only and never substitute for official legal verification.
              </span>
            </div>
          </div>

          <div>
            <h4 className="text-white font-semibold text-sm mb-3">Authoritative Portals</h4>
            <ul className="space-y-2 text-xs text-slate-400">
              <li>
                <a href="https://www.myscheme.gov.in" target="_blank" rel="noreferrer" className="hover:text-white flex items-center gap-1">
                  myScheme Central Portal <ExternalLink className="w-3 h-3" />
                </a>
              </li>
              <li>
                <a href="https://msme.gov.in" target="_blank" rel="noreferrer" className="hover:text-white flex items-center gap-1">
                  Ministry of MSME <ExternalLink className="w-3 h-3" />
                </a>
              </li>
              <li>
                <a href="https://www.kviconline.gov.in" target="_blank" rel="noreferrer" className="hover:text-white flex items-center gap-1">
                  KVIC PMEGP Portal <ExternalLink className="w-3 h-3" />
                </a>
              </li>
              <li>
                <a href="https://udyamregistration.gov.in" target="_blank" rel="noreferrer" className="hover:text-white flex items-center gap-1">
                  Udyam Registration Portal <ExternalLink className="w-3 h-3" />
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-white font-semibold text-sm mb-3">Project Architecture</h4>
            <ul className="space-y-2 text-xs text-slate-400">
              <li><span className="text-slate-200">Member 1:</span> ASUSE 2025 Clustering (Unsupervised ML)</li>
              <li><span className="text-slate-200">Member 2:</span> Scheme Intelligence & Rule Engine</li>
              <li><span className="text-slate-200">Standard:</span> DPDP Rules 2025 Privacy Compliant</li>
              <li><span className="text-slate-200">Engine:</span> 3-State Deterministic AST Evaluator</li>
            </ul>
          </div>
        </div>

        <div className="pt-8 border-t border-slate-800 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-500 gap-4">
          <p>© 2026 SchemeMatch Research Project. Beneficiary Clustering for Government Scheme Matching.</p>
          <div className="flex gap-4">
            <span>Verified Knowledge Base: 18 Official Schemes</span>
            <span>Deterministic Three-State Resolution</span>
          </div>
        </div>
      </div>
    </footer>
  );
};

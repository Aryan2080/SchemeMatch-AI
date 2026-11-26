import React, { useState, useEffect } from 'react';
import { RecommendationCard, ConditionResult } from '../types';
import { EligibilityBadge } from './EligibilityBadge';
import { ApiService } from '../services/api';
import { X, ExternalLink, CheckCircle, AlertCircle, FileText, BookOpen, ShieldCheck } from 'lucide-react';

interface ModalProps {
  card: RecommendationCard | null;
  onClose: () => void;
}

export const CriterionExplanationModal: React.FC<ModalProps> = ({ card, onClose }) => {
  const [criteria, setCriteria] = useState<ConditionResult[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    if (!card) return;
    setLoading(true);
    if (card.evaluation_id) {
      ApiService.getCriterionResults(card.evaluation_id).then(res => {
        setCriteria(res);
        setLoading(false);
      });
    } else {
      setCriteria([]);
      setLoading(false);
    }
  }, [card]);

  if (!card) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[90vh] overflow-hidden flex flex-col border border-slate-200">
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-200 bg-slate-50 flex items-start justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-slate-200 text-slate-800">
                {card.scheme_code}
              </span>
              <EligibilityBadge status={card.status} size="md" />
              <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">{card.scheme_level} SCHEME</span>
            </div>
            <h2 className="text-xl font-bold text-slate-900">{card.official_scheme_name}</h2>
            <p className="text-xs text-slate-500">{card.ministry_department}</p>
          </div>
          <button 
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 overflow-y-auto space-y-6">
          {/* Summary Callout */}
          <div className={`p-4 rounded-xl border ${
            card.status === 'ELIGIBLE' 
              ? 'bg-emerald-50/70 border-emerald-200 text-emerald-950' 
              : card.status === 'NEEDS_VERIFICATION'
              ? 'bg-amber-50/70 border-amber-200 text-amber-950'
              : 'bg-rose-50/70 border-rose-200 text-rose-950'
          }`}>
            <h3 className="font-semibold text-sm mb-1 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4" />
              Evaluation Outcome Summary
            </h3>
            <p className="text-xs leading-relaxed">{card.summary_explanation}</p>
            <div className="mt-3 flex flex-wrap gap-4 text-xs font-medium border-t border-slate-200/40 pt-2">
              <span className="text-emerald-700 font-bold">Passed Conditions: {card.passed_conditions_count}</span>
              <span className="text-rose-700 font-bold">Failed Conditions: {card.failed_conditions_count}</span>
              <span className="text-amber-700 font-bold">Unverified Conditions: {card.unknown_conditions_count}</span>
            </div>
          </div>

          {/* Missing Checklist if Needs Verification */}
          {card.status === 'NEEDS_VERIFICATION' && (
            <div className="p-4 rounded-xl bg-amber-50/40 border border-amber-200/80 space-y-3">
              <div className="flex items-center gap-2 text-amber-900 font-bold text-sm">
                <AlertCircle className="w-4 h-4 text-amber-600" />
                Action Required to Complete Preliminary Qualification
              </div>
              <p className="text-xs text-slate-600">
                The preliminary rule evaluation found no disqualifying statutory blocks. 
                Upload or confirm the following items to verify eligibility:
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                {card.missing_fields.map((f, i) => (
                  <div key={i} className="flex items-center gap-2 p-2 rounded bg-white border border-amber-200 text-slate-800">
                    <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
                    <span>Missing Field: <code className="font-mono text-amber-800">{f}</code></span>
                  </div>
                ))}
                {card.missing_documents.map((d, i) => (
                  <div key={i} className="flex items-center gap-2 p-2 rounded bg-white border border-amber-200 text-slate-800">
                    <FileText className="w-3.5 h-3.5 text-amber-600" />
                    <span>Required Document: <strong>{d}</strong></span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Criterion-by-Criterion Table */}
          <div>
            <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-sky-600" />
              Statutory Criterion-by-Criterion Rule Analysis
            </h3>
            
            {loading ? (
              <div className="py-8 text-center text-xs text-slate-500">Loading statutory rule breakdown...</div>
            ) : criteria.length === 0 ? (
              <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-500 text-center">
                All mandatory scheme conditions satisfied based on approved profile data.
              </div>
            ) : (
              <div className="overflow-x-auto border border-slate-200 rounded-xl">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100 text-slate-700 font-semibold border-b border-slate-200">
                    <tr>
                      <th className="py-2.5 px-3">Statutory Criterion</th>
                      <th className="py-2.5 px-3">Condition Rule</th>
                      <th className="py-2.5 px-3">Profile Value</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Explanation & Official Citation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {criteria.map((c, i) => (
                      <tr key={i} className="hover:bg-slate-50/80">
                        <td className="py-3 px-3 font-medium text-slate-900">
                          <div>{c.rule_name}</div>
                          <div className="flex items-center gap-1.5 mt-0.5">
                            <span className="text-[10px] text-slate-400 font-mono">{c.rule_code}</span>
                            {c.condition_group && (
                              <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                                Group: {c.condition_group}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-3 px-3 font-mono text-[11px] text-slate-600">
                          {c.required_condition}
                        </td>
                        <td className="py-3 px-3 font-mono text-[11px] text-slate-800 font-semibold">
                          {c.actual_value === null ? '<Missing>' : String(c.actual_value)}
                        </td>
                        <td className="py-3 px-3">
                          <EligibilityBadge status={c.outcome} size="sm" />
                        </td>
                        <td className="py-3 px-3 space-y-1">
                          <p className="text-slate-700 leading-relaxed">{c.explanation}</p>
                          <div className="text-[10px] text-slate-500 italic">
                            Source: {c.official_source_citation}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Benefit & Application Info */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs">
            <div>
              <span className="text-slate-500 block mb-1 font-medium">Scheme Financial Assistance</span>
              <p className="font-semibold text-slate-900">{card.benefit_description}</p>
              {card.benefit_maximum && (
                <p className="text-sky-700 font-bold mt-1">
                  Ceiling Limit: ₹{card.benefit_maximum.toLocaleString('en-IN')}
                </p>
              )}
            </div>
            <div>
              <span className="text-slate-500 block mb-1 font-medium">Official Application Guidance</span>
              <p className="text-slate-700 mb-2">
                Submit through the designated national portal. Ensure all required document verifications are ready.
              </p>
              <div className="flex flex-wrap gap-2">
                <a
                  href={card.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-600 text-white font-medium hover:bg-sky-700 transition-colors shadow-sm"
                >
                  Go to Official Application Portal <ExternalLink className="w-3.5 h-3.5" />
                </a>
                <a
                  href={card.official_information_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition-colors"
                >
                  View Ministry Guidelines <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 bg-slate-50 border-t border-slate-200 flex justify-between items-center text-xs text-slate-500">
          <span>Non-Interference Guarantee: Clustering metadata is excluded from mandatory eligibility checks.</span>
          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-800 text-white font-medium rounded-lg hover:bg-slate-900 transition-colors"
          >
            Close Breakdown
          </button>
        </div>
      </div>
    </div>
  );
};

import React from 'react';
import { EvaluationStatus, ConditionOutcome } from '../types';
import { CheckCircle2, AlertTriangle, XCircle, HelpCircle } from 'lucide-react';

interface EligibilityBadgeProps {
  status: EvaluationStatus | ConditionOutcome;
  size?: 'sm' | 'md' | 'lg';
}

export const EligibilityBadge: React.FC<EligibilityBadgeProps> = ({ status, size = 'md' }) => {
  const sizeClasses = {
    sm: 'text-xs px-2 py-0.5 gap-1',
    md: 'text-xs px-2.5 py-1 gap-1.5 font-medium',
    lg: 'text-sm px-3.5 py-1.5 gap-2 font-semibold',
  };

  if (status === 'ELIGIBLE' || status === 'PASS') {
    return (
      <span className={`inline-flex items-center rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200/60 ${sizeClasses[size]}`}>
        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
        <span>{status === 'ELIGIBLE' ? 'Preliminary Eligible' : 'Passed'}</span>
      </span>
    );
  }

  if (status === 'NEEDS_VERIFICATION' || status === 'UNKNOWN') {
    return (
      <span className={`inline-flex items-center rounded-full bg-amber-50 text-amber-800 border border-amber-200/80 ${sizeClasses[size]}`}>
        <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0" />
        <span>{status === 'NEEDS_VERIFICATION' ? 'Needs Verification' : 'Requires Proof'}</span>
      </span>
    );
  }

  return (
    <span className={`inline-flex items-center rounded-full bg-rose-50 text-rose-700 border border-rose-200/60 ${sizeClasses[size]}`}>
      <XCircle className="w-3.5 h-3.5 text-rose-600 shrink-0" />
      <span>{status === 'INELIGIBLE' ? 'Ineligible' : 'Failed'}</span>
    </span>
  );
};

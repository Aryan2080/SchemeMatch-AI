import React, { useState } from 'react';
import { defaultSchemes } from '../services/api';
import { EligibilityBadge } from '../components/EligibilityBadge';
import { 
  ShieldCheck, 
  Terminal, 
  PlusCircle, 
  Play, 
  Database, 
  CheckCircle2, 
  AlertTriangle, 
  XCircle, 
  Sliders 
} from 'lucide-react';

export const AdminDashboard: React.FC = () => {
  // Sandbox State
  const [fieldPath, setFieldPath] = useState<string>('applicant.age');
  const [operator, setOperator] = useState<string>('GTE');
  const [targetValue, setTargetValue] = useState<string>('18');
  const [testPayloadValue, setTestPayloadValue] = useState<string>('24');
  const [isMandatory, setIsMandatory] = useState<boolean>(true);
  const [testResult, setTestResult] = useState<any>(null);

  const handleTestRule = () => {
    let outcome = 'UNKNOWN';
    let diag = '';
    const actual = testPayloadValue === '' ? null : Number(testPayloadValue) || testPayloadValue;
    const target = Number(targetValue) || targetValue;

    if (actual === null) {
      outcome = 'UNKNOWN';
      diag = `Field '${fieldPath}' is not provided in profile context.`;
    } else {
      if (operator === 'GTE') {
        outcome = Number(actual) >= Number(target) ? 'PASS' : 'FAIL';
        diag = outcome === 'PASS' ? `Actual ${actual} >= Target ${target}` : `Actual ${actual} is less than required ${target}`;
      } else if (operator === 'LTE') {
        outcome = Number(actual) <= Number(target) ? 'PASS' : 'FAIL';
        diag = outcome === 'PASS' ? `Actual ${actual} <= Target ${target}` : `Actual ${actual} exceeds limit ${target}`;
      } else if (operator === 'EQ') {
        outcome = String(actual).toUpperCase() === String(target).toUpperCase() ? 'PASS' : 'FAIL';
        diag = outcome === 'PASS' ? `Exact match '${actual}'` : `Mismatch: expected '${target}', found '${actual}'`;
      } else if (operator === 'IS_TRUE') {
        const boolVal = String(actual).toLowerCase() === 'true';
        outcome = boolVal ? 'PASS' : 'FAIL';
        diag = outcome === 'PASS' ? 'Boolean condition satisfied (True)' : 'Boolean condition failed (False)';
      }
    }

    setTestResult({
      outcome,
      diag,
      actual,
      required: `${fieldPath} ${operator} ${targetValue}`
    });
  };

  return (
    <div className="space-y-8 py-4">
      {/* Header */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-2">
        <div className="flex items-center gap-2">
          <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-amber-100 text-amber-900 border border-amber-200">
            ADMINISTRATIVE CONSOLE
          </span>
          <span className="text-xs text-slate-500">Government Scheme Rules & Catalogue Operations</span>
        </div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <ShieldCheck className="w-6 h-6 text-amber-600" />
          Rule-Based Eligibility Administration & Verification
        </h1>
        <p className="text-xs text-slate-500">
          Publish, inspect, and unit-test statutory eligibility rules before deploying to live applicant evaluations.
        </p>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="p-5 rounded-xl bg-white border border-slate-200">
          <span className="text-xs text-slate-500 font-medium">Total Schemes</span>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">18</div>
          <span className="text-[11px] text-emerald-600 font-semibold">100% Verified Sources</span>
        </div>
        <div className="p-5 rounded-xl bg-white border border-slate-200">
          <span className="text-xs text-slate-500 font-medium">Active Statutory Rules</span>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">34</div>
          <span className="text-[11px] text-sky-600 font-semibold">Deterministic AST Logic</span>
        </div>
        <div className="p-5 rounded-xl bg-white border border-slate-200">
          <span className="text-xs text-slate-500 font-medium">Evaluation State</span>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">3-State</div>
          <span className="text-[11px] text-indigo-600 font-semibold">Pass / Fail / Unknown</span>
        </div>
        <div className="p-5 rounded-xl bg-white border border-slate-200">
          <span className="text-xs text-slate-500 font-medium">Member 1 Contract</span>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">v1.0.0</div>
          <span className="text-[11px] text-purple-600 font-semibold">CORE6 + Categoricals</span>
        </div>
      </div>

      {/* Interactive Rule Testing Sandbox */}
      <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Terminal className="w-5 h-5 text-sky-600" />
            Deterministic Rule Tester Sandbox
          </h2>
          <span className="text-xs text-slate-500">Test AST operator logic in isolated memory</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="block text-slate-600 font-medium mb-1">Target Field Path</label>
            <input
              type="text"
              value={fieldPath}
              onChange={(e) => setFieldPath(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono text-xs bg-slate-50"
            />
          </div>

          <div>
            <label className="block text-slate-600 font-medium mb-1">Operator</label>
            <select
              value={operator}
              onChange={(e) => setOperator(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-slate-50"
            >
              <option value="GTE">GTE (Greater than or equal)</option>
              <option value="LTE">LTE (Less than or equal)</option>
              <option value="EQ">EQ (Exact match)</option>
              <option value="IS_TRUE">IS_TRUE (Boolean True)</option>
              <option value="IN">IN (Membership in list)</option>
              <option value="BETWEEN">BETWEEN (Range)</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-600 font-medium mb-1">Statutory Target Value</label>
            <input
              type="text"
              value={targetValue}
              onChange={(e) => setTargetValue(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono text-xs bg-slate-50"
            />
          </div>

          <div>
            <label className="block text-slate-600 font-medium mb-1">Mock Profile Input Value</label>
            <input
              type="text"
              value={testPayloadValue}
              onChange={(e) => setTestPayloadValue(e.target.value)}
              placeholder="Leave empty for UNKNOWN"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono text-xs bg-slate-50"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2">
          <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={isMandatory}
              onChange={(e) => setIsMandatory(e.target.checked)}
              className="rounded text-sky-600"
            />
            <span>Mandatory Statutory Condition (Failure will trigger overall INELIGIBLE)</span>
          </label>

          <button
            onClick={handleTestRule}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 text-white font-semibold text-xs hover:bg-sky-700 transition-colors"
          >
            <Play className="w-3.5 h-3.5" />
            Execute Test
          </button>
        </div>

        {/* Test Result Display */}
        {testResult && (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 mt-4 space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-700">Evaluation Outcome:</span>
              <EligibilityBadge status={testResult.outcome} size="sm" />
            </div>
            <div className="font-mono text-[11px] text-slate-600">
              Evaluated Rule: <strong>{testResult.required}</strong>
            </div>
            <p className="text-slate-800 leading-normal font-sans">
              Diagnostic Output: {testResult.diag}
            </p>
          </div>
        )}
      </div>

      {/* Scheme Catalogue Administration Table */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-slate-900">Active Scheme Master Records</h2>
        <div className="overflow-x-auto border border-slate-200 rounded-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100 text-slate-700 font-semibold border-b border-slate-200">
              <tr>
                <th className="py-2.5 px-3">Code</th>
                <th className="py-2.5 px-3">Official Title</th>
                <th className="py-2.5 px-3">Level / State</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {defaultSchemes.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/60">
                  <td className="py-3 px-3 font-mono font-bold text-slate-900">{s.scheme_code}</td>
                  <td className="py-3 px-3 font-medium text-slate-800">{s.official_scheme_name}</td>
                  <td className="py-3 px-3">{s.scheme_level} ({s.state_code})</td>
                  <td className="py-3 px-3">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                      ACTIVE
                    </span>
                  </td>
                  <td className="py-3 px-3 font-mono text-[11px] text-slate-600">{s.scheme_category}</td>
                  <td className="py-3 px-3">
                    <span className="text-sky-600 hover:underline font-semibold cursor-pointer">
                      Inspect Version
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

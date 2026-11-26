import React, { useState } from 'react';
import { defaultSchemes } from '../services/api';
import { Scheme, SchemeLevel, SchemeCategory } from '../types';
import { Search, Filter, ExternalLink, BookOpen, Layers, Check, FileCheck, Building, Landmark } from 'lucide-react';

export const SchemeDiscoveryPage: React.FC = () => {
  const [search, setSearch] = useState<string>('');
  const [levelFilter, setLevelFilter] = useState<string>('ALL');
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [selectedScheme, setSelectedScheme] = useState<Scheme | null>(null);

  const filteredSchemes = defaultSchemes.filter(s => {
    if (levelFilter !== 'ALL' && s.scheme_level !== levelFilter) return false;
    if (categoryFilter !== 'ALL' && s.scheme_category !== categoryFilter) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      const matchName = s.official_scheme_name.toLowerCase().includes(q);
      const matchCode = s.scheme_code.toLowerCase().includes(q);
      const matchMin = s.ministry_department.toLowerCase().includes(q);
      const matchDesc = s.short_description.toLowerCase().includes(q);
      const matchBene = s.target_beneficiary.toLowerCase().includes(q);
      return matchName || matchCode || matchMin || matchDesc || matchBene;
    }
    return true;
  });

  return (
    <div className="space-y-8 py-4">
      {/* Header */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Landmark className="w-6 h-6 text-sky-600" />
            Verified Government Scheme Knowledge Base
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Authoritative repository of 18 MSME and entrepreneurship schemes cross-referenced with official ministerial guidelines.
          </p>
        </div>

        {/* Search & Filters */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              placeholder="Search scheme name, ministry, target..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full text-xs pl-9 pr-3 py-2.5 rounded-xl border border-slate-300 focus:ring-sky-500 focus:border-sky-500 bg-slate-50"
            />
          </div>

          <div>
            <select
              value={levelFilter}
              onChange={(e) => setLevelFilter(e.target.value)}
              className="w-full text-xs py-2.5 px-3 rounded-xl border border-slate-300 bg-slate-50 focus:ring-sky-500 focus:border-sky-500"
            >
              <option value="ALL">All Levels (Central & State)</option>
              <option value="CENTRAL">Central Government Schemes</option>
              <option value="STATE">State Government Specific Schemes</option>
            </select>
          </div>

          <div>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full text-xs py-2.5 px-3 rounded-xl border border-slate-300 bg-slate-50 focus:ring-sky-500 focus:border-sky-500"
            >
              <option value="ALL">All Categories</option>
              <option value="CAPITAL_SUBSIDY">Capital Subsidy (Margin Money)</option>
              <option value="CREDIT_LOAN">Collateral-Free Institutional Credit</option>
              <option value="INTEREST_SUBVENTION">Interest Subvention / Relief</option>
              <option value="GRANT">Incentive Grant / Technology</option>
            </select>
          </div>
        </div>
      </div>

      {/* Grid of Schemes */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {filteredSchemes.map((scheme) => (
          <div
            key={scheme.id}
            className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm hover:shadow-md transition-shadow flex flex-col justify-between space-y-4"
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-sky-50 text-sky-800 border border-sky-100">
                  {scheme.scheme_code}
                </span>
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider ${
                  scheme.scheme_level === 'CENTRAL' ? 'bg-indigo-50 text-indigo-700' : 'bg-emerald-50 text-emerald-700'
                }`}>
                  {scheme.scheme_level}
                </span>
              </div>

              <h3 className="font-bold text-slate-900 text-base leading-snug line-clamp-2">
                {scheme.official_scheme_name}
              </h3>

              <p className="text-xs text-slate-600 line-clamp-3 leading-relaxed">
                {scheme.short_description}
              </p>

              <div className="pt-2 border-t border-slate-100 space-y-1.5 text-xs text-slate-700">
                <div className="flex items-start gap-1">
                  <Building className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
                  <span className="text-[11px] text-slate-500 line-clamp-1">{scheme.ministry_department}</span>
                </div>
                <div className="font-semibold text-slate-900">
                  {scheme.benefit_description}
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex items-center justify-between gap-2">
              <a
                href={scheme.official_information_url}
                target="_blank"
                rel="noreferrer"
                className="text-xs font-semibold text-slate-600 hover:text-slate-900 flex items-center gap-1"
              >
                Official Guidelines <ExternalLink className="w-3 h-3" />
              </a>

              <a
                href={scheme.application_url}
                target="_blank"
                rel="noreferrer"
                className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-semibold hover:bg-sky-700 transition-colors"
              >
                Apply Online
              </a>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

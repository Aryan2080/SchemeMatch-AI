from datetime import date, datetime
from typing import Any, Dict, List, Optional
from app.rules.types import (
    ConditionOutcome,
    SchemeEligibilityStatus,
    CriterionEvaluationResult,
    SchemeEvaluationSummary,
)
from app.rules.operators import EvaluatorOperator

def resolve_field_path(data: Dict[str, Any], path: str) -> Any:
    """
    Safely resolves dot-separated path (e.g. 'applicant.age' or 'profile.project_cost_rs')
    from nested dictionaries or fallback flat dictionary.
    Returns None if missing.
    """
    if not path or not data:
        return None

    # Check direct flat key first
    if path in data and data[path] is not None:
        return data[path]

    # Resolve dot hierarchy
    parts = path.split(".")
    curr: Any = data
    for part in parts:
        if isinstance(curr, dict) and part in curr:
            curr = curr[part]
        elif hasattr(curr, part):
            curr = getattr(curr, part)
        else:
            # Fallback check if the last leaf exists at top-level
            leaf = parts[-1]
            if leaf in data and data[leaf] is not None:
                return data[leaf]
            return None

    return curr

class DeterministicRuleEvaluator:
    """
    Evaluates individual eligibility rules against enterprise and applicant profiles.
    No eval() or arbitrary code execution; deterministic AST/operator dispatch only.
    """

    @classmethod
    def evaluate_rule(cls, rule: Any, context: Dict[str, Any]) -> CriterionEvaluationResult:
        field_path = getattr(rule, "field_path", "")
        operator = getattr(rule, "operator", "")
        if hasattr(operator, "value"):
            operator = operator.value
        target_value = getattr(rule, "target_value", None)
        is_mandatory = getattr(rule, "is_mandatory", True)
        condition_group = getattr(rule, "condition_group", None)
        rule_code = getattr(rule, "rule_code", "UNKNOWN_RULE")
        rule_name = getattr(rule, "rule_name", "Unknown Rule")
        rule_category = getattr(rule, "rule_category", "GENERAL")
        if hasattr(rule_category, "value"):
            rule_category = rule_category.value
        citation = getattr(rule, "official_source_citation", "Official Scheme Guidelines")

        actual_value = resolve_field_path(context, field_path)

        # Domain-specific statutory rule handlers
        if rule_code == "SUI_NON_INDIVIDUAL_51_PCT_STAKE":
            ownership_form = resolve_field_path(context, "profile.ownership_form")
            ind_forms = {None, "", "PROPRIETARY", "INDIVIDUAL", "SOLE_PROPRIETORSHIP", "1", "2"}
            if ownership_form in ind_forms or str(ownership_form).upper() in ind_forms:
                outcome = ConditionOutcome.PASS
                diagnostic = "Individual/proprietary enterprise; non-individual 51% shareholding condition is not applicable."
            else:
                pct = resolve_field_path(context, "profile.sc_st_woman_shareholding_pct")
                ctrl = resolve_field_path(context, "profile.sc_st_woman_controlling_stake")
                actual_value = f"shareholding={pct}%, controlling_stake={ctrl}"
                if pct is None or ctrl is None:
                    outcome = ConditionOutcome.UNKNOWN
                    diagnostic = (
                        f"Non-individual enterprise ({ownership_form}) requires verified >=51% shareholding "
                        "and controlling stake verification."
                    )
                elif float(pct) >= 51.0 and ctrl is True:
                    outcome = ConditionOutcome.PASS
                    diagnostic = f"Non-individual enterprise satisfies >=51% shareholding ({pct}%) and controlling stake."
                else:
                    outcome = ConditionOutcome.FAIL
                    diagnostic = (
                        f"Non-individual enterprise fails >=51% shareholding ({pct}%) or controlling stake ({ctrl})."
                    )
        elif rule_code == "SCLCSS_NON_INDIVIDUAL_51_PCT_SC_ST":
            # Dedicated SC/ST ownership check: NEVER infer from sc_st_woman_shareholding_pct
            ownership_form = resolve_field_path(context, "profile.ownership_form")
            ind_forms = {None, "", "PROPRIETARY", "INDIVIDUAL", "SOLE_PROPRIETORSHIP", "1", "2"}
            if ownership_form in ind_forms or str(ownership_form).upper() in ind_forms:
                outcome = ConditionOutcome.PASS
                diagnostic = "Individual/proprietary enterprise; non-individual 51% SC/ST shareholding condition is not applicable."
            else:
                pct = resolve_field_path(context, "profile.sc_st_shareholding_pct")
                ctrl = resolve_field_path(context, "profile.sc_st_controlling_stake")
                ev_ok = resolve_field_path(context, "profile.sc_st_ownership_evidence_verified")
                actual_value = f"sc_st_shareholding={pct}%, controlling_stake={ctrl}, verified={ev_ok}"
                if (pct is not None and float(pct) < 51.0) or ctrl is False:
                    outcome = ConditionOutcome.FAIL
                    diagnostic = (
                        f"Non-individual enterprise fails >=51% SC/ST shareholding ({pct}%) or SC/ST controlling stake ({ctrl})."
                    )
                elif pct is None or ctrl is None or ev_ok is not True:
                    outcome = ConditionOutcome.UNKNOWN
                    diagnostic = (
                        f"Non-individual enterprise ({ownership_form}) requires verified >=51% SC/ST shareholding, "
                        "SC/ST controlling stake, and supporting ownership evidence."
                    )
                else:
                    outcome = ConditionOutcome.PASS
                    diagnostic = f"Non-individual enterprise satisfies verified >=51% SC/ST shareholding ({pct}%) and controlling stake."
        elif rule_code == "SCLCSS_SECTOR":
            sector = str(resolve_field_path(context, "profile.broad_sector") or "").upper()
            major = resolve_field_path(context, "profile.sclcss_major_activity")
            undertaking = resolve_field_path(context, "profile.sclcss_mixed_activity_undertaking_verified")
            actual_value = f"sector={sector or None}, major_activity={major}, undertaking_verified={undertaking}"
            mixed_sectors = {"MIXED", "MANUFACTURING_TRADING", "SERVICES_TRADING"}
            if not sector and major is None:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "Enterprise sector and major activity classification are missing for SCLCSS."
            elif sector in ("MANUFACTURING", "SERVICES") and major is None:
                outcome = ConditionOutcome.PASS
                diagnostic = f"Enterprise operates in eligible {sector} sector."
            elif sector == "TRADING" and major is None:
                outcome = ConditionOutcome.FAIL
                diagnostic = "Trading-only enterprises are ineligible under SCLCSS guidelines."
            elif sector in mixed_sectors or major is not None:
                if major is None or str(major).strip() == "":
                    outcome = ConditionOutcome.UNKNOWN
                    diagnostic = "Mixed-activity enterprise requires explicit major activity and verified undertaking."
                else:
                    major_u = str(major).strip().upper()
                    if major_u == "TRADING":
                        outcome = ConditionOutcome.FAIL
                        diagnostic = "Mixed-activity enterprise with Trading as major activity is ineligible under SCLCSS."
                    elif major_u in ("MANUFACTURING", "SERVICES"):
                        if undertaking is True:
                            outcome = ConditionOutcome.PASS
                            diagnostic = f"Mixed-activity enterprise has verified undertaking confirming {major_u} as major activity."
                        elif undertaking is False:
                            outcome = ConditionOutcome.FAIL
                            diagnostic = "Mixed-activity undertaking was not confirmed for Manufacturing/Services major activity."
                        else:
                            outcome = ConditionOutcome.UNKNOWN
                            diagnostic = (
                                f"Mixed-activity enterprise declares {major_u} as major activity, "
                                "but verified undertaking/declaration is required."
                            )
                    else:
                        outcome = ConditionOutcome.UNKNOWN
                        diagnostic = f"Unrecognized major activity '{major}'; verification required."
            else:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = f"Sector '{sector}' requires verification under SCLCSS."
        elif rule_code == "PMEGP_SECTOR_ELIGIBILITY":
            sector = str(resolve_field_path(context, "profile.broad_sector") or "").upper()
            act_cat = resolve_field_path(context, "profile.pmegp_activity_category")
            is_retail = resolve_field_path(context, "profile.pmegp_is_retail_outlet")
            region_exc = resolve_field_path(context, "profile.pmegp_qualifying_region_exception")
            kvic_prod = resolve_field_path(context, "profile.pmegp_sells_kvic_sfurti_products")
            backed_mfg = resolve_field_path(context, "profile.pmegp_backed_by_mfg_service")
            ev_ok = resolve_field_path(context, "profile.pmegp_activity_evidence_verified")

            is_trading_case = (
                sector == "TRADING"
                or str(act_cat or "").upper() == "RETAIL_TRADING"
                or is_retail is True
            )
            if not is_trading_case and sector in ("MANUFACTURING", "SERVICES"):
                outcome = ConditionOutcome.PASS
                diagnostic = f"Enterprise operates in eligible {sector} sector under PMEGP."
            elif is_trading_case:
                actual_value = (
                    f"retail_outlet={is_retail}, region={region_exc}, "
                    f"kvic_sfurti={kvic_prod}, backed_mfg={backed_mfg}, verified={ev_ok}"
                )
                reg_ok = str(region_exc or "").upper() in ("NER", "LWE_DISTRICT", "ANDAMAN_NICOBAR")
                prod_ok = kvic_prod is True
                fac_ok = backed_mfg is True
                if reg_ok or prod_ok or fac_ok:
                    if ev_ok is True:
                        outcome = ConditionOutcome.PASS
                        diagnostic = "Retail/trading outlet qualifies under verified official PMEGP exception."
                    else:
                        outcome = ConditionOutcome.UNKNOWN
                        diagnostic = "Retail/trading exception claimed, but supporting regional/product/facility evidence is unverified."
                elif (
                    str(region_exc or "").upper() in ("NONE", "NOT_APPLICABLE")
                    and kvic_prod is False
                    and backed_mfg is False
                ):
                    outcome = ConditionOutcome.FAIL
                    diagnostic = "Pure retail/trading outlet without qualifying NER/LWE/A&N, KVIC/SFURTI, or mfg/service facility backing is ineligible."
                else:
                    outcome = ConditionOutcome.UNKNOWN
                    diagnostic = "Retail/trading activity requires regional, KVIC/SFURTI product, or mfg/service-backing classification."
            else:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "Broad sector or PMEGP activity classification is missing."
        elif rule_code == "PMEGP_NEGATIVE_LIST":
            act_cat = resolve_field_path(context, "profile.pmegp_activity_category")
            legacy_neg = resolve_field_path(context, "profile.is_pmegp_negative_list_activity")
            ev_ok = resolve_field_path(context, "profile.pmegp_activity_evidence_verified")
            actual_value = f"category={act_cat}, legacy_neg={legacy_neg}, verified={ev_ok}"
            if str(act_cat or "").upper() == "PROHIBITED_NEGATIVE_LIST" or legacy_neg is True:
                outcome = ConditionOutcome.FAIL
                diagnostic = "Proposed activity falls under the KVIC PMEGP Negative List and is strictly ineligible."
            elif act_cat is None and legacy_neg is None:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "Proposed business activity classification and negative-list assessment are missing."
            elif ev_ok is not True:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "Proposed activity declared non-prohibited, but supporting negative-list assessment evidence is unverified."
            else:
                outcome = ConditionOutcome.PASS
                diagnostic = "Proposed activity is verified outside the KVIC PMEGP Negative List."
        elif rule_code == "PMEGP_PROJECT_COST_CEILING":
            sector = str(resolve_field_path(context, "profile.broad_sector") or "").upper()
            act_cat = str(resolve_field_path(context, "profile.pmegp_activity_category") or "").upper()
            is_retail = resolve_field_path(context, "profile.pmegp_is_retail_outlet")
            is_service_or_business = sector in ("SERVICES", "SERVICE", "TRADING") or act_cat == "RETAIL_TRADING" or is_retail is True
            effective_ceiling = 2000000.0 if is_service_or_business else 5000000.0
            target_value = effective_ceiling
            outcome, diagnostic = EvaluatorOperator.evaluate(operator, actual_value, effective_ceiling)
        elif rule_code == "PMEGP_CONDITIONAL_EDUCATION":
            sector = str(resolve_field_path(context, "profile.broad_sector") or "").upper()
            act_cat = str(resolve_field_path(context, "profile.pmegp_activity_category") or "").upper()
            is_retail = resolve_field_path(context, "profile.pmegp_is_retail_outlet")
            cost = resolve_field_path(context, "profile.project_cost_rs")
            if cost is None or not sector:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "Project cost and sector are required to evaluate PMEGP conditional education rule."
            else:
                is_srv = sector in ("SERVICES", "SERVICE", "TRADING") or act_cat == "RETAIL_TRADING" or is_retail is True
                threshold = 500000.0 if is_srv else 1000000.0
                if float(cost) <= threshold:
                    outcome = ConditionOutcome.PASS
                    diagnostic = (
                        f"Project cost (Rs {float(cost):,.0f}) does not exceed Rs {threshold:,.0f} for {sector}; "
                        "minimum VIII standard qualification is not mandatory."
                    )
                else:
                    edu = resolve_field_path(context, "applicant.education_level")
                    actual_value = edu
                    if edu is None or str(edu).strip() == "":
                        outcome = ConditionOutcome.UNKNOWN
                        diagnostic = (
                            f"Project cost exceeds Rs {threshold:,.0f} for {sector}; "
                            "verification of at least VIII standard educational qualification is required."
                        )
                    else:
                        edu_norm = str(edu).strip().upper()
                        eligible_edu = {
                            "8TH", "8TH PASS", "8TH_PASS", "VIII", "VIII PASS", "VIII_PASS",
                            "MIDDLE", "SECONDARY", "10TH", "10TH PASS", "10TH_PASS",
                            "MATRIC", "HIGHER_SECONDARY", "12TH", "12TH PASS", "12TH_PASS",
                            "DIPLOMA", "ITI", "GRADUATE", "POST_GRADUATE", "POSTGRADUATE"
                        }
                        ineligible_edu = {"ILLITERATE", "PRIMARY", "BELOW_8TH", "5TH", "5TH PASS", "NONE"}
                        if edu_norm in eligible_edu:
                            outcome = ConditionOutcome.PASS
                            diagnostic = f"Applicant education '{edu}' satisfies minimum VIII standard requirement."
                        elif edu_norm in ineligible_edu:
                            outcome = ConditionOutcome.FAIL
                            diagnostic = (
                                f"Applicant education '{edu}' does not meet minimum VIII standard requirement "
                                f"for {sector} projects exceeding Rs {threshold:,.0f}."
                            )
                        else:
                            outcome = ConditionOutcome.UNKNOWN
                            diagnostic = f"Education level '{edu}' could not be conclusively verified against VIII standard requirement."
        elif rule_code == "SISFS_DPIIT_RECOGNITION":
            recognized = resolve_field_path(context, "profile.dpiit_recognized")
            reg_num = resolve_field_path(context, "profile.dpiit_recognition_number")
            actual_value = f"dpiit_recognized={recognized}, number={reg_num}"
            if recognized is False:
                outcome = ConditionOutcome.FAIL
                diagnostic = "Startup is not DPIIT recognized; DPIIT recognition is mandatory for SISFS."
            elif recognized is True and reg_num and str(reg_num).strip():
                outcome = ConditionOutcome.PASS
                diagnostic = f"Valid DPIIT recognition confirmed ({reg_num})."
            else:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "DPIIT recognition status and recognition number verification required."
        elif rule_code == "SISFS_NEW_INCORPORATION":
            inc_date = resolve_field_path(context, "profile.incorporation_date")
            stat_age = resolve_field_path(context, "profile.statutory_enterprise_age_years")
            computed_age = None
            if inc_date is not None:
                if isinstance(inc_date, str):
                    try:
                        inc_date = datetime.strptime(inc_date[:10], "%Y-%m-%d").date()
                    except ValueError:
                        inc_date = None
                if isinstance(inc_date, datetime):
                    inc_date = inc_date.date()
                if isinstance(inc_date, date):
                    computed_age = (date.today() - inc_date).days / 365.25
            elif stat_age is not None:
                computed_age = float(stat_age)
            actual_value = round(computed_age, 2) if computed_age is not None else None
            if computed_age is None:
                outcome = ConditionOutcome.UNKNOWN
                diagnostic = "Formal incorporation date or statutory enterprise age verification required (ASUSE owner tenure is not used)."
            elif computed_age <= 2.0:
                outcome = ConditionOutcome.PASS
                diagnostic = f"Startup incorporation age ({computed_age:.2f} years) is within the 2-year SISFS limit."
            else:
                outcome = ConditionOutcome.FAIL
                diagnostic = f"Startup incorporation age ({computed_age:.2f} years) exceeds the 2-year SISFS limit."
        else:
            outcome, diagnostic = EvaluatorOperator.evaluate(operator, actual_value, target_value)

        # Verification safeguard: If an applicant claims an affirmative caste category (SC/ST/OBC),
        # verify that supporting certificate/evidence is verified or present
        if field_path == "applicant.social_category" and outcome == ConditionOutcome.PASS:
            target_list = target_value if isinstance(target_value, list) else [target_value]
            requires_affirmative = any(c in ["SC", "ST", "OBC", "SPECIAL_CATEGORY"] for c in target_list)
            if requires_affirmative and actual_value in ["SC", "ST", "OBC", "SPECIAL_CATEGORY"]:
                has_cert = (
                    resolve_field_path(context, "documents.has_caste_certificate") is True
                    or resolve_field_path(context, "applicant.caste_certificate_verified") is True
                    or resolve_field_path(context, "has_caste_certificate") is True
                )
                if not has_cert:
                    outcome = ConditionOutcome.UNKNOWN
                    diagnostic = (
                        f"Applicant declared social category '{actual_value}', but Caste Certificate is unverified. "
                        "Official caste verification required."
                    )

        # Formulate human-friendly explanation and message
        if outcome == ConditionOutcome.PASS:
            pass_msg = getattr(rule, "pass_message", None)
            explanation = pass_msg if pass_msg else f"Requirement satisfied: {diagnostic}"
        elif outcome == ConditionOutcome.FAIL:
            fail_msg = getattr(rule, "failure_message", None)
            explanation = fail_msg if fail_msg else f"Requirement not met: {diagnostic}"
        else: # UNKNOWN
            if "Unrecognized operator" in diagnostic or "Type conversion error" in diagnostic:
                explanation = f"Rule evaluation error: {diagnostic}"
            else:
                unk_msg = getattr(rule, "unknown_message", None)
                explanation = unk_msg if unk_msg else f"Information required: Field '{field_path}' is missing or unverified."

        required_condition_text = f"{field_path} {operator} {target_value}"

        return CriterionEvaluationResult(
            rule_id=getattr(rule, "id", 0),
            rule_code=rule_code,
            rule_name=rule_name,
            rule_category=str(rule_category),
            field_path=field_path,
            operator=str(operator),
            target_value=target_value,
            actual_value=actual_value,
            is_mandatory=is_mandatory,
            condition_group=condition_group,
            outcome=outcome,
            required_condition_text=required_condition_text,
            explanation=explanation,
            official_source_citation=citation,
        )

class SchemeEvaluator:
    """
    Evaluates a set of active rules for a scheme against the profile context.
    Supports nested AND/OR condition groups and deterministic 3-state resolution.
    Determines overall status: ELIGIBLE, INELIGIBLE, NEEDS_VERIFICATION.
    """

    @classmethod
    def evaluate_scheme(
        cls,
        scheme: Any,
        version: Any,
        rules: List[Any],
        context: Dict[str, Any]
    ) -> SchemeEvaluationSummary:
        criteria_results: List[CriterionEvaluationResult] = []
        missing_fields: List[str] = []
        missing_documents: List[str] = []

        passed_count = 0
        failed_count = 0
        unknown_count = 0
        mandatory_failed = False
        mandatory_unknown = False

        failed_mandatory_reasons: List[str] = []
        unknown_mandatory_reasons: List[str] = []

        # Split into standalone rules and condition groups
        standalone_results: List[CriterionEvaluationResult] = []
        group_results: Dict[str, List[CriterionEvaluationResult]] = {}

        for rule in rules:
            result = DeterministicRuleEvaluator.evaluate_rule(rule, context)
            criteria_results.append(result)

            if result.outcome == ConditionOutcome.PASS:
                passed_count += 1
            elif result.outcome == ConditionOutcome.FAIL:
                failed_count += 1
            elif result.outcome == ConditionOutcome.UNKNOWN:
                unknown_count += 1

            if result.condition_group:
                group_results.setdefault(result.condition_group, []).append(result)
            else:
                standalone_results.append(result)

        # 1. Evaluate Standalone Rules (AND logic)
        for res in standalone_results:
            if res.is_mandatory:
                if res.outcome == ConditionOutcome.FAIL:
                    mandatory_failed = True
                    failed_mandatory_reasons.append(res.rule_name)
                elif res.outcome == ConditionOutcome.UNKNOWN:
                    mandatory_unknown = True
                    unknown_mandatory_reasons.append(res.field_path)
                    if res.field_path not in missing_fields:
                        missing_fields.append(res.field_path)

        # 2. Evaluate Condition Groups (OR logic within group)
        for grp_name, group_res_list in group_results.items():
            group_passed = any(r.outcome == ConditionOutcome.PASS for r in group_res_list)
            group_unknown = any(r.outcome == ConditionOutcome.UNKNOWN for r in group_res_list)
            group_is_mandatory = any(r.is_mandatory for r in group_res_list)

            if group_passed:
                # Group is satisfied via at least one qualifying alternative
                pass
            elif group_unknown:
                # Group is not yet satisfied, but has unverified options that could qualify
                if group_is_mandatory:
                    mandatory_unknown = True
                    for r in group_res_list:
                        if r.outcome == ConditionOutcome.UNKNOWN:
                            unknown_mandatory_reasons.append(r.field_path)
                            if r.field_path not in missing_fields:
                                missing_fields.append(r.field_path)
            else:
                # All alternatives in the group definitively failed
                if group_is_mandatory:
                    mandatory_failed = True
                    failed_mandatory_reasons.append(f"Group '{grp_name}' (No qualifying alternative satisfied)")

        # 3. Inspect required scheme documents if available on the scheme
        if hasattr(scheme, "documents") and scheme.documents:
            docs_ctx = context.get("documents", {})
            for doc in scheme.documents:
                doc_name_clean = doc.document_name.lower().replace(" ", "_").replace("-", "_")
                has_doc = docs_ctx.get(doc_name_clean, context.get(f"has_{doc_name_clean}"))
                if has_doc is None:
                    has_doc = context.get(doc.document_name)

                if has_doc is False or has_doc is None:
                    if doc.document_name not in missing_documents:
                        missing_documents.append(doc.document_name)
                    # If document is strictly mandatory for the scheme, flag for verification
                    if getattr(doc, "is_mandatory", False):
                        mandatory_unknown = True

        # 3-State Overall Status Resolution Matrix:
        # 1. INELIGIBLE: At least one mandatory condition or mandatory condition group definitively fails
        # 2. NEEDS_VERIFICATION: No mandatory fails, but at least one mandatory condition is UNKNOWN
        # 3. ELIGIBLE: All applicable mandatory conditions and groups PASS with verified information
        if mandatory_failed:
            overall_status = SchemeEligibilityStatus.INELIGIBLE
            reasons_summary = "; ".join(failed_mandatory_reasons[:3])
            summary_explanation = (
                f"Applicant does not satisfy one or more mandatory statutory criteria for {scheme.official_scheme_name}: {reasons_summary}."
            )
        elif mandatory_unknown:
            overall_status = SchemeEligibilityStatus.NEEDS_VERIFICATION
            missing_items = list(dict.fromkeys(missing_fields + missing_documents))
            reasons_summary = ", ".join(missing_items[:3])
            summary_explanation = (
                f"Preliminary check shows no disqualifying conditions for {scheme.official_scheme_name}, "
                f"but requires verification of: {reasons_summary}."
            )
        else:
            overall_status = SchemeEligibilityStatus.ELIGIBLE
            if getattr(scheme, "scheme_code", "") == "STARTUP_INDIA_SEED":
                summary_explanation = (
                    "Meets the recorded statutory checks; incubator evaluation and selection remain separate."
                )
            else:
                summary_explanation = (
                    f"All mandatory preliminary eligibility conditions satisfied for {scheme.official_scheme_name}."
                )

        stat_map = {
            SchemeEligibilityStatus.ELIGIBLE: "PASS",
            SchemeEligibilityStatus.INELIGIBLE: "FAIL",
            SchemeEligibilityStatus.NEEDS_VERIFICATION: "NEEDS_VERIFICATION",
        }
        is_sisfs = getattr(scheme, "scheme_code", "") == "STARTUP_INDIA_SEED"
        sisfs_dims = [
            "1. Market need and problem being addressed",
            "2. Feasibility and technical claims",
            "3. Potential impact",
            "4. Novelty and differentiation",
            "5. Team capability",
            "6. Fund-utilization plan",
            "7. Presentation and incubator-specific assessment",
        ] if is_sisfs else None

        # Contextual cluster metadata snapshot (Member 1 segmentation)
        # Note: Non-eligibility factor as mandated by project requirements!
        cluster_info = context.get("cluster", {})
        context_cluster_id = cluster_info.get("cluster_id") or context.get("cluster_id")
        context_cluster_name = cluster_info.get("cluster_name") or context.get("cluster_name")

        return SchemeEvaluationSummary(
            scheme_id=scheme.id,
            scheme_code=scheme.scheme_code,
            official_scheme_name=scheme.official_scheme_name,
            scheme_version=getattr(version, "version_string", "1.0.0"),
            status=overall_status,
            statutory_eligibility=stat_map.get(overall_status, "NEEDS_VERIFICATION"),
            incubator_assessment_status="NOT_ASSESSED" if is_sisfs else None,
            incubator_assessment_dimensions=sisfs_dims,
            summary_explanation=summary_explanation,
            total_conditions=len(rules),
            passed_count=passed_count,
            failed_count=failed_count,
            unknown_count=unknown_count,
            criteria_results=criteria_results,
            missing_fields=missing_fields,
            missing_documents=missing_documents,
            context_cluster_id=context_cluster_id,
            context_cluster_name=context_cluster_name,
        )

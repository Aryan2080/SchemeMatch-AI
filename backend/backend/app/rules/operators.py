from typing import Any, Tuple
from app.rules.types import RuleOperator, ConditionOutcome

class EvaluatorOperator:
    @staticmethod
    def evaluate(operator: str, actual_value: Any, target_value: Any) -> Tuple[ConditionOutcome, str]:
        """
        Safely and deterministically evaluates an operator against actual_value and target_value.
        Returns (ConditionOutcome, diagnostic_message).
        If actual_value is None, returns UNKNOWN.
        """
        # If the actual profile value is missing or unverified, it is UNKNOWN
        if actual_value is None:
            return ConditionOutcome.UNKNOWN, "Value is not provided in profile and requires applicant verification."

        try:
            op = RuleOperator(operator)
        except ValueError:
            return ConditionOutcome.UNKNOWN, f"Unrecognized operator: {operator}"

        try:
            if op == RuleOperator.IS_TRUE:
                if isinstance(actual_value, str):
                    passed = actual_value.strip().lower() in ("true", "yes", "1")
                else:
                    passed = bool(actual_value) is True
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected condition to be True, found '{actual_value}'")

            elif op == RuleOperator.IS_FALSE:
                if isinstance(actual_value, str):
                    passed = actual_value.strip().lower() in ("false", "no", "0")
                else:
                    passed = bool(actual_value) is False
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected condition to be False, found '{actual_value}'")

            elif op == RuleOperator.EQ:
                # String case-insensitive comparison if both are strings
                if isinstance(actual_value, str) and isinstance(target_value, str):
                    passed = actual_value.strip().upper() == target_value.strip().upper()
                else:
                    passed = actual_value == target_value
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected equal to {target_value}, found {actual_value}")

            elif op == RuleOperator.NEQ:
                if isinstance(actual_value, str) and isinstance(target_value, str):
                    passed = actual_value.strip().upper() != target_value.strip().upper()
                else:
                    passed = actual_value != target_value
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected not equal to {target_value}, found {actual_value}")

            elif op == RuleOperator.GT:
                act = float(actual_value)
                tgt = float(target_value)
                passed = act > tgt
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value > {tgt:,.2f}, found {act:,.2f}")

            elif op == RuleOperator.GTE:
                act = float(actual_value)
                tgt = float(target_value)
                passed = act >= tgt
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value >= {tgt:,.2f}, found {act:,.2f}")

            elif op == RuleOperator.LT:
                act = float(actual_value)
                tgt = float(target_value)
                passed = act < tgt
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value < {tgt:,.2f}, found {act:,.2f}")

            elif op == RuleOperator.LTE:
                act = float(actual_value)
                tgt = float(target_value)
                passed = act <= tgt
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value <= {tgt:,.2f}, found {act:,.2f}")

            elif op == RuleOperator.BETWEEN:
                act = float(actual_value)
                if not isinstance(target_value, (list, tuple)) or len(target_value) != 2:
                    return ConditionOutcome.UNKNOWN, "Target value for BETWEEN must be a 2-element [min, max] list"
                min_val = float(target_value[0])
                max_val = float(target_value[1])
                passed = min_val <= act <= max_val
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value between {min_val:,.2f} and {max_val:,.2f}, found {act:,.2f}")

            elif op == RuleOperator.IN:
                # Target value must be list or set
                targets = target_value if isinstance(target_value, list) else [target_value]
                if isinstance(actual_value, str):
                    normalized_targets = [str(t).strip().upper() for t in targets]
                    passed = actual_value.strip().upper() in normalized_targets
                else:
                    passed = actual_value in targets
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value in {targets}, found {actual_value}")

            elif op == RuleOperator.NOT_IN:
                targets = target_value if isinstance(target_value, list) else [target_value]
                if isinstance(actual_value, str):
                    normalized_targets = [str(t).strip().upper() for t in targets]
                    passed = actual_value.strip().upper() not in normalized_targets
                else:
                    passed = actual_value not in targets
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected value not in {targets}, found {actual_value}")

            elif op == RuleOperator.CONTAINS:
                passed = str(target_value).lower() in str(actual_value).lower()
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected to contain '{target_value}', found '{actual_value}'")

            elif op == RuleOperator.ANY_OF:
                # Both may be collections
                act_list = actual_value if isinstance(actual_value, list) else [actual_value]
                tgt_list = target_value if isinstance(target_value, list) else [target_value]
                act_set = {str(x).upper() for x in act_list}
                tgt_set = {str(x).upper() for x in tgt_list}
                passed = len(act_set.intersection(tgt_set)) > 0
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected at least one of {tgt_list}, found {act_list}")

            elif op == RuleOperator.ALL_OF:
                act_list = actual_value if isinstance(actual_value, list) else [actual_value]
                tgt_list = target_value if isinstance(target_value, list) else [target_value]
                act_set = {str(x).upper() for x in act_list}
                tgt_set = {str(x).upper() for x in tgt_list}
                passed = tgt_set.issubset(act_set)
                return (ConditionOutcome.PASS if passed else ConditionOutcome.FAIL,
                        f"Expected all of {tgt_list}, found {act_list}")

            return ConditionOutcome.UNKNOWN, f"Unhandled operator: {operator}"

        except (ValueError, TypeError) as ex:
            return ConditionOutcome.UNKNOWN, f"Type conversion error during evaluation: {str(ex)}"

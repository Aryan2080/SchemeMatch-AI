"""Propagate Vol II verification-pass findings into feature_dictionary_v0_1.csv.

Status changes: PROVISIONAL -> VERIFIED for 46 raw source variables whose
semantics are confirmed in Vol II; also update description / verified_codes
/ source_reference / treatment_note where Vol II provides them.

The derived feature 'tenure_under_current_owner_at_location' stays PROVISIONAL
per open question G1 (user confirmation of the single b2i215=2026 row
still pending).
"""
import csv
from collections import Counter

PATH = r'D:/Unsupervised/data/external/feature_dictionary_v0_1.csv'

UPDATES = {}

# --- L2: items 234-238 Additional registration/licenses ---
L2_CODE_LIST = ('Up to 5 slots, codes: 01=GST Act; 03=State Specific license/registration '
                '(Shop & Estab, Labour, Trade, Drug, Factory, Electricity Board, State Business '
                'Register, Panchayat/Local Body); 07=KVIC/KVIP/DC Handloom/Handicrafts; '
                '09=Commissioner (incl. Income Tax); 11=RTO; 13=Other industry-specific; '
                '98=No other; 99=Any other not covered')
for slot, col in enumerate(['b2i234', 'b2i235', 'b2c236', 'b2i237', 'b2c238'], start=1):
    UPDATES[('asuseL2', col)] = {
        'verification_status': 'VERIFIED',
        'verified_codes': L2_CODE_LIST if slot == 1 else f'Same code list as b2i234 (slot {slot} of 5)',
        'treatment_note': 'Nominal categorical. Rows with code 98 in slot 1 denote "none". '
                          'NaN is skip-logic (b2i227=2). Collapse to multi-hot indicators '
                          'at the feature-engineering stage.' if slot == 1
                          else f'Nominal categorical, slot {slot}.',
        'source_reference': 'ASUSE 2025 Vol II (B2, items 234-238); reports/audit/vol_ii_verification.md',
    }

# --- L3: activity flags items 251-264 ---
L3_FLAGS = ['b2pt1i251', 'b2pt1i252', 'b2pt1i253', 'b2pt1i254', 'b2pt1i255',
            'b2pt1i256', 'b2pt1i257', 'b2pt1i258', 'b2pt1i259', 'b2pt1i260',
            'b2pt1i261', 'b2pt1i262', 'b2pt1i263', 'b2pt1i264']
for col in L3_FLAGS:
    UPDATES[('asuseL3', col)] = {
        'verification_status': 'VERIFIED',
        'verified_codes': 'yes-1, no-2',
        'treatment_note': 'Binary categorical. Preserve NaN for skip-logic non-applicability.',
        'source_reference': 'ASUSE 2025 Vol II (B3, items 251-264); reports/audit/vol_ii_verification.md',
    }

UPDATES[('asuseL3', 'b2pt2i265')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': '1=last 30 days; 2=last calendar month; 3=last financial year (365 days); '
                      '4=from audited books of accounts',
    'treatment_note': 'Nominal categorical.',
    'source_reference': 'ASUSE 2025 Vol II (B3, item 265); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL3', 'b2pt2i266')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Integer 1-31 inclusive',
    'treatment_note': 'Skip-logic child of b2pt2i265=3. Preserve NaN when not applicable.',
    'source_reference': 'ASUSE 2025 Vol II (B3, item 266); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL3', 'b2pt2i267')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Integer (months)',
    'treatment_note': 'Skip-logic child of b2pt2i265=4. Preserve NaN when not applicable.',
    'source_reference': 'ASUSE 2025 Vol II (B3, item 267); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL3', 'b2pt3c271')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': '1=independent, 2=main/parent of branch, 3=branch',
    'treatment_note': 'Nominal categorical.',
    'source_reference': 'ASUSE 2025 Vol II (B3, item 271); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL3', 'b2pt3c272')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Integer count',
    'treatment_note': 'Skip-logic child of b2pt3c271=2. Preserve NaN when not applicable.',
    'source_reference': 'ASUSE 2025 Vol II (B3, item 272); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL3', 'b2pt3i273')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'yes-1, no-2',
    'treatment_note': 'Skip-logic child of b2pt3c271=3. Preserve NaN when not applicable.',
    'source_reference': 'ASUSE 2025 Vol II (B3, item 273); reports/audit/vol_ii_verification.md',
}

# --- L6: Block 5 receipts ---
UPDATES[('asuseL6', 'b5c2')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Item codes in series 55x/58x/61x/63x/64x/65x/66x/67x/69x/71x/72x/73x; '
                      'codes ending in 9 (e.g., 549, 569, 589, 619) are per-sub-block subtotals; '
                      'items ending in 6 are specific receipt flows.',
    'treatment_note': 'Categorical identifier. Subtotal items must be excluded from component '
                      'sums (see aggregation spec).',
    'source_reference': 'ASUSE 2025 Vol II (B5 structure); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL6', 'b5c3')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': '3-digit product code; NaN for non-product items',
    'treatment_note': 'Categorical. NaN is by design for items without a product dimension.',
    'source_reference': 'ASUSE 2025 Vol II (B5 product_code); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL6', 'b5c4')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Rs. (whole numbers)',
    'treatment_note': 'Continuous. Additive only within per-item component sets '
                      '(never across subtotals and components). Outliers preserved.',
    'source_reference': 'ASUSE 2025 Vol II (B5 value_rs); reports/audit/vol_ii_verification.md',
}

# --- L7: Block 6 other receipts ---
UPDATES[('asuseL7', 'b6c2')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Items 731-741 (sub-category of grants/donations and other receipts); '
                      '749 (subtotal 731-741); 751-755; 759 (subtotal 751-755); '
                      '761-764 (percentages, different unit)',
    'treatment_note': 'Categorical. Subtotals (749, 759) excluded from component sums. '
                      'Percentage items (761-764) kept as separate columns.',
    'source_reference': 'ASUSE 2025 Vol II (B6 structure); reports/audit/vol_ii_verification.md; '
                        'reports/audit/l7_export_consistency.md',
}
UPDATES[('asuseL7', 'b6c3')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Rs. for 731-741 and 751-755; percentage for 761-764',
    'treatment_note': 'Continuous Rs. for most items; % for 761-764 (do not mix units).',
    'source_reference': 'ASUSE 2025 Vol II (B6 value); reports/audit/vol_ii_verification.md',
}

# --- L9: Block 8 employment ---
UPDATES[('asuseL9', 'b8c2')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': 'Items 909 (hired workers), 919 (other workers), '
                      '929 (working proprietors/partners), 939 (total)',
    'treatment_note': 'Categorical. Prefer 939 (official total); fallback is 909+919+929.',
    'source_reference': 'ASUSE 2025 Vol II (B8 item_no); reports/audit/vol_ii_verification.md',
}
EMP_LABELS = {
    'b8c3': ('Male full-time count', 'Full-time male'),
    'b8c4': ('Female full-time count', 'Full-time female'),
    'b8c5': ('Transgender full-time count', 'Full-time transgender'),
    'b8c6': ('Male part-time count', 'Part-time male'),
    'b8c7': ('Female part-time count', 'Part-time female'),
    'b8c8': ('Transgender part-time count', 'Part-time transgender'),
    'b8c9': ('Total across gender and full/part-time for the item', 'Total'),
}
for col, (note, _) in EMP_LABELS.items():
    is_total = (col == 'b8c9')
    UPDATES[('asuseL9', col)] = {
        'verification_status': 'VERIFIED',
        'verified_codes': 'Integer count',
        'treatment_note': note + ('.' if is_total else '. Fairness audit only, not initial clustering.'),
        'source_reference': f'ASUSE 2025 Vol II (B8 col {col[-1]}); reports/audit/vol_ii_verification.md',
    }

# --- L11: Block 10 fixed assets — CORRECTED ---
UPDATES[('asuseL11', 'b10c2')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': '1001=Land, 1002=Buildings, 1003=Plant & machinery, 1004=Transport, '
                      '1005=Computers/ICT, 1006=Software, 1007=Other fixed assets, '
                      '1008=Subtotal (1001-1007), 1011/1012=Depreciation-related '
                      '(Vol II detail pending), 1019=Grand total including depreciation',
    'treatment_note': '1008 and 1019 are totals/subtotals; exclude them from component sums.',
    'source_reference': 'ASUSE 2025 Vol II (B10 item_no, page 35); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL11', 'b10c3')] = {
    'verification_status': 'VERIFIED',
    'description': 'Market value of assets (Rs.) as on the last date of reference period - Owned',
    'verified_codes': 'Rs. (whole numbers)',
    'treatment_note': 'End-of-period stock value for owned assets. Prior report misread this as '
                      '"opening"; Vol II [10] header is explicit.',
    'source_reference': 'ASUSE 2025 Vol II (B10 col 3 - owned); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL11', 'b10c4')] = {
    'verification_status': 'VERIFIED',
    'description': 'Market value of assets (Rs.) as on the last date of reference period - Hired',
    'verified_codes': 'Rs.',
    'treatment_note': 'End-of-period stock value for hired assets. Prior report misread this as '
                      '"additions"; Vol II [10] header is explicit.',
    'source_reference': 'ASUSE 2025 Vol II (B10 col 4 - hired); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL11', 'b10c5')] = {
    'verification_status': 'VERIFIED',
    'description': 'Net additions to owned assets during last 365 days / last year (may be negative)',
    'verified_codes': 'Rs. (can be negative)',
    'treatment_note': 'Flow for owned assets. Prior report misread this as "disposals"; Vol II '
                      'says "net additions". Negative values are legitimate.',
    'source_reference': 'ASUSE 2025 Vol II (B10 col 5 - net additions); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL11', 'b10c6')] = {
    'verification_status': 'VERIFIED',
    'description': 'Rent / rental payable on hired assets for the reference period (Rs.)',
    'verified_codes': 'Rs.',
    'treatment_note': 'FLOW (rent), not stock. Do NOT add to b10c3 or b10c4. Prior report '
                      'misread this as "closing value"; Vol II [10] header is explicit.',
    'source_reference': 'ASUSE 2025 Vol II (B10 col 6 - rent payable); reports/audit/vol_ii_verification.md',
}

# --- L12: Block 11 outstanding loans ---
UPDATES[('asuseL12', 'b11c2')] = {
    'verification_status': 'VERIFIED',
    'verified_codes': '1101=Central/State term lending; 1102=Government scheme; '
                      '1103=Commercial banks; 1104=Co-op banks/societies; '
                      '1105=MFIs/SHG; 1106=Other institutional; 1107=Money lenders; '
                      '1108=Business partner(s); 1111=Suppliers/contractors; '
                      '1112=Friends/relatives; 1113=Others; '
                      '1119=OUTSTANDING subtotal (1101-1113); '
                      '1120=Collateral-free/subsidized code (1=collateral-free, 2=subsidized, 3=no) '
                      '- NOT a loan amount; 1121=Loans ADVANCED to Households (B11.1); '
                      '1122=Loans ADVANCED to Others (B11.1); '
                      '1129=Loans ADVANCED total (B11.1) - NOT the outstanding grand total',
    'treatment_note': 'Categorical. Block 11 (1101-1120) and Block 11.1 (1121-1129) share this '
                      'CSV. 1119 is the OUTSTANDING grand total; 1129 is the ADVANCED total. '
                      'Do NOT mix. 1120 rows carry a code in b11c3, not a rupee value - exclude '
                      'from monetary sums.',
    'source_reference': 'ASUSE 2025 Vol II (B11, B11.1 pages 35-36); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL12', 'b11c3')] = {
    'verification_status': 'VERIFIED',
    'description': 'Amount outstanding as on last date of reference period (Rs.); for item 1120 '
                   'rows this column holds a code (1/2/3), not a rupee amount',
    'verified_codes': 'Rs. for items 1101-1119, 1121, 1122, 1129; code {1,2,3} for item 1120',
    'treatment_note': 'Continuous Rs. for monetary items only. Preserve NaN; do NOT substitute '
                      'zero (Rule 2).',
    'source_reference': 'ASUSE 2025 Vol II (B11 col 3); reports/audit/vol_ii_verification.md',
}
UPDATES[('asuseL12', 'b11c4')] = {
    'verification_status': 'VERIFIED',
    'description': 'Interest payable for the reference period (Rs.)',
    'verified_codes': 'Rs.',
    'treatment_note': 'Continuous Rs. Preserve NaN. Prior semantic report left this UNRESOLVED; '
                      'Vol II [11] header is explicit.',
    'source_reference': 'ASUSE 2025 Vol II (B11 col 4); reports/audit/vol_ii_verification.md',
}


def main():
    with open(PATH, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    pre = Counter(r['verification_status'] for r in rows)
    fields_changed = 0
    status_flips = 0
    touched_rows = 0
    for r in rows:
        key = (r['table'], r['column'])
        if key in UPDATES:
            touched_rows += 1
            pre_status = r['verification_status']
            for k, v in UPDATES[key].items():
                if r.get(k) != v:
                    r[k] = v
                    fields_changed += 1
            if pre_status != r['verification_status']:
                status_flips += 1

    with open(PATH, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    post = Counter(r['verification_status'] for r in rows)
    print(f'rows touched  : {touched_rows}')
    print(f'fields updated: {fields_changed}')
    print(f'status flips  : {status_flips}')
    print(f'pre  status overall: {dict(pre)}')
    print(f'post status overall: {dict(post)}')


if __name__ == '__main__':
    main()

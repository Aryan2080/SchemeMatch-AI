# SchemeMatch — Government Scheme Research Methodology
**Member 2 Technical Documentation — Government Scheme Intelligence**

---

## 1. Executive Summary & Purpose
The objective of Workstream A is to curate, verify, structure, and maintain an authoritative catalogue of Central and State Government financial-assistance schemes for MSMEs, marginalized entrepreneurs, and unincorporated enterprises.

Rather than relying on generic secondary aggregators or unverified web summaries, SchemeMatch establishes a strict **Primary Source Verification Protocol** where every active rule condition is directly traceable to official operational guidelines issued by the implementing Ministry, Department, or statutory agency.

---

## 2. Research Hierarchy & Sources

### 2.1 Central Discovery Portals (First Destination)
1. **myScheme (Government of India)**: Used for discovery, classification taxonomy, and cross-checking scheme scope across Central ministries.
2. **Ministry of MSME (MoMSME)**: Authoritative source for MSME classification, PMEGP, CGTMSE, MSME Champions (ZED), CLCSS, and National SC-ST Hub.
3. **Department of Financial Services (DFS), Ministry of Finance**: Authoritative lending norms for Pradhan Mantri MUDRA Yojana (PMMY) and Stand-Up India.
4. **Ministry of Housing and Urban Affairs (MoHUA)**: Official source for PM SVANidhi (Street Vendors AtmaNirbhar Nidhi).
5. **Ministry of Food Processing Industries (MoFPI)**: Authoritative operational guidelines for PM Formalisation of Micro food processing Enterprises (PMFME).
6. **Ministry of Rural Development (MoRD)**: Guidelines for Deendayal Antyodaya Yojana - National Rural Livelihoods Mission (DAY-NRLM) Women SHG bank linkages.
7. **DPIIT (Ministry of Commerce and Industry)**: Rules for Startup India Seed Fund Scheme (SISFS).

### 2.2 State Government Sources
1. **Punjab Department of Industries and Commerce (Invest Punjab)**: Punjab Industrial and Business Development Policy (IBDP 2022–27) for state capital subsidies, electricity duty exemptions, and stamp duty waivers.
2. **Maharashtra Directorate of Industries (MAITRI Portal)**: Maharashtra Package Scheme of Incentives (PSI 2019–24/Extended) for state interest subvention and power tariff incentives.

---

## 3. Scheme Verification Protocol

Every scheme included in SchemeMatch underwent a systematic 6-step review process:
```
[1. Discovery] 
   └── Discover scheme via myScheme or Ministerial Gazette.
[2. Source Acquisition] 
   └── Retrieve official PDF guidelines from gov.in domain.
[3. Clause Extraction] 
   └── Extract statutory eligibility clauses (age, sector, cost limits, location).
[4. Rule Atomization] 
   └── Convert clauses into atomic operator rules (GTE, LTE, IN, BETWEEN, EQ).
[5. Source Citation Linking] 
   └── Attach exact guideline clause and publication date to each rule.
[6. Peer Review & Versioning] 
   └── Freeze under active SchemeVersion (e.g. 1.0.0) with immutable historical preservation.
```

---

## 4. Curated Scheme Catalogue (Initial 18 Verified Schemes)

| Scheme Code | Official Scheme Name | Responsible Ministry / Agency | Level | Primary Category | Max Benefit Ceiling |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PMEGP** | Prime Minister's Employment Generation Programme | MoMSME / KVIC | Central | Capital Subsidy | ₹50 Lakh (Mfg) / ₹20 Lakh (Svc) |
| **MUDRA_SHISHU** | PMMY — Shishu Category | DFS / MoF / Member Lending Inst. | Central | Credit / Loan | ₹50,000 |
| **MUDRA_KISHORE**| PMMY — Kishore Category | DFS / MoF / Commercial Banks | Central | Credit / Loan | ₹5,00,000 |
| **MUDRA_TARUN** | PMMY — Tarun Category | DFS / MoF / Commercial Banks | Central | Credit / Loan | ₹10,00,000 |
| **STAND_UP_INDIA**| Stand-Up India for SC/ST & Women | DFS / SIDBI | Central | Credit / Loan | ₹1,00,00,000 (₹1 Crore) |
| **PM_VISHWAKARMA**| PM Vishwakarma Scheme | MoMSME & MoSDE | Central | Credit & Toolkit Grant | ₹3,00,000 loan + ₹15,000 kit |
| **PM_SVANIDHI** | PM Street Vendor's AtmaNirbhar Nidhi | MoHUA / SIDBI | Central | Working Capital Loan | ₹50,000 (in 3 tranches) |
| **PMFME** | PM Formalisation of Micro food processing Enterprises | MoFPI / State Nodal Agencies | Central | Capital Subsidy | ₹10,00,000 (35% subsidy) |
| **CGTMSE** | Credit Guarantee Fund Trust for MSEs | MoMSME & SIDBI | Central | Credit Guarantee | ₹5,00,00,000 (85% cover) |
| **MSME_ZED** | MSME Sustainable (ZED) Certification | MoMSME / QCI | Central | Grant Subsidy | Up to 80% certification cost |
| **STARTUP_INDIA** | Startup India Seed Fund Scheme (SISFS) | DPIIT / Incubators | Central | Grant & Convertible Debt | ₹20 Lakh grant / ₹50 Lakh debt |
| **DAY_NRLM_SHG** | National Rural Livelihoods Mission | MoRD / SRLMs | Central | Interest Subvention | ₹20 Lakh collateral-free loan |
| **NSSH_SC_ST** | National SC-ST Hub Special Subsidy | MoMSME / NSIC | Central | Capital Subsidy | ₹25 Lakh (25% capital subsidy) |
| **PMS_EXHIBITION**| Procurement & Marketing Support Scheme | MoMSME / DC-MSME | Central | Exhibition Grant | 80% to 100% stall charge waiver |
| **ASPIRE_INNOV** | ASPIRE Rural Industry Incubation | MoMSME / NSIC | Central | Incubation Grant | Up to ₹1 Crore for incubators |
| **CLCSS_TECH** | Credit Linked Capital Subsidy (Tech Upgradation)| MoMSME / SIDBI | Central | Capital Subsidy | ₹15 Lakh (15% subsidy) |
| **PUNJAB_IBDP** | Punjab Industrial & Business Development Scheme | Dept of Industries, Punjab | State (PB)| Capital Subsidy & Tax Waiver | ₹25 Lakh capital subsidy + 100% ED |
| **MAHARASHTRA_PSI**| Maharashtra Package Scheme of Incentives | Directorate of Industries, MH | State (MH)| Interest Subvention | 5% interest subsidy for 7 years |

---

## 5. Maintenance & Versioning Policy
- **Immutable Rule History**: Old scheme versions are never overwritten in the database. When an official guideline changes (e.g. loan limit revision), a new `SchemeVersion` record (e.g., `1.1.0` or `2.0.0`) is created with its own linked rules.
- **Audit Logging**: Every creation, modification, suspension, or publication of a scheme rule triggers an immutable record in `audit_logs` capturing the administrator's ID, timestamp, and modification payload.
- **Statutory Disclaimers**: All outputs prominently display that SchemeMatch provides *preliminary matching guidance* and that the *final sanction decision rests solely with the designated implementing ministry*.

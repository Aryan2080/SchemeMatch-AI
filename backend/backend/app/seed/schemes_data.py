from datetime import date
from typing import List, Dict, Any

SCHEMES_CATALOGUE: List[Dict[str, Any]] = [
    {
        "scheme_code": "PMEGP",
        "official_scheme_name": "Prime Minister's Employment Generation Programme (PMEGP)",
        "short_description": "Credit-linked subsidy programme to generate self-employment through micro-enterprises in manufacturing and service sectors.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises (MoMSME)",
        "implementing_agency": "Khadi and Village Industries Commission (KVIC) & State KVIB / DICs",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Individual entrepreneurs above 18 years, SHGs, Co-operative Societies",
        "scheme_category": "CAPITAL_SUBSIDY",
        "benefit_description": "Margin money subsidy of 15% to 35% of project cost (General: 15% Urban, 25% Rural; Special Category: 25% Urban, 35% Rural).",
        "benefit_minimum": 100000.0,
        "benefit_maximum": 5000000.0, # Up to Rs 50 Lakh for Mfg, Rs 20 Lakh for Services
        "subsidy_percentage": 35.0,
        "application_process": "Apply online at PMEGP e-Portal with detailed project report, Aadhaar, Caste certificate (if applicable), and EDP training completion.",
        "application_url": "https://www.kviconline.gov.in/pmegpeportal/pmegphome/index.jsp",
        "official_information_url": "https://msme.gov.in/schemes/prime-ministers-employment-generation-programme-pmegp",
        "sources": [
            {
                "source_title": "PMEGP Operational Guidelines 2024-25",
                "source_url": "https://www.kviconline.gov.in/pmegp/pmegpweb/docs/PMEGP_Scheme_Guidelines.pdf",
                "guideline_clause_reference": "Clause 3: Beneficiary Eligibility & Project Cost Ceilings",
                "publication_date": "2024-04-01",
                "verified_by": "SchemeMatch MSME Verification Desk",
                "source_notes": "Authoritative guidelines published by KVIC & MoMSME for 15th Finance Commission cycle."
            }
        ],
        "documents": [
            {"document_name": "Project Report", "is_mandatory": True, "issuing_authority": "Chartered Accountant / DIC / Self-prepared", "description": "Detailed project feasibility report."},
            {"document_name": "Aadhaar Card", "is_mandatory": True, "issuing_authority": "UIDAI", "description": "Identity and address proof."},
            {"document_name": "Caste Certificate", "is_mandatory": False, "issuing_authority": "Tehsildar / Sub-Divisional Magistrate", "description": "Mandatory only for Special category (SC/ST/OBC) claim."},
            {"document_name": "Educational Certificate", "is_mandatory": True, "issuing_authority": "Recognized Board / School", "description": "8th pass certificate for projects > Rs 10L in Mfg or > Rs 5L in Services."}
        ]
    },
    {
        "scheme_code": "MUDRA_SHISHU",
        "official_scheme_name": "Pradhan Mantri MUDRA Yojana (PMMY) - Shishu",
        "short_description": "Collateral-free micro loans up to Rs 50,000 for nano entrepreneurs starting or operating tiny business ventures.",
        "ministry_department": "Department of Financial Services (DFS), Ministry of Finance",
        "implementing_agency": "Member Lending Institutions (Commercial Banks, RRBs, SFBs, MFIs)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Micro-entrepreneurs, shopkeepers, fruit/vegetable vendors, small artisans",
        "scheme_category": "CREDIT_LOAN",
        "benefit_description": "Institutional institutional loan up to Rs 50,000 without collateral, at competitive interest rates with zero processing fee.",
        "benefit_minimum": 10000.0,
        "benefit_maximum": 50000.0,
        "subsidy_percentage": 0.0,
        "application_process": "Apply via Udyamimitra portal or directly at any public, private bank or MFI branch.",
        "application_url": "https://www.udyamimitra.in",
        "official_information_url": "https://www.mudra.org.in",
        "sources": [
            {
                "source_title": "MUDRA Scheme Architecture & Lending Guidelines",
                "source_url": "https://www.mudra.org.in/Offerings",
                "guideline_clause_reference": "Section 2.1: Shishu Loan Category",
                "publication_date": "2024-01-15",
                "verified_by": "SchemeMatch DFS Desk",
                "source_notes": "Official lending guidelines for collateral-free micro enterprise credit."
            }
        ],
        "documents": [
            {"document_name": "Identity Proof (Aadhaar / Voter ID / PAN)", "is_mandatory": True, "issuing_authority": "Govt Authority", "description": "Official KYC document."},
            {"document_name": "Business Address Proof", "is_mandatory": True, "issuing_authority": "Local Authority / Utility Bill", "description": "Proof of establishment location."}
        ]
    },
    {
        "scheme_code": "MUDRA_KISHORE",
        "official_scheme_name": "Pradhan Mantri MUDRA Yojana (PMMY) - Kishore",
        "short_description": "Loans from Rs 50,000 to Rs 5,00,000 for growing micro-enterprises to acquire machinery or meet working capital requirements.",
        "ministry_department": "Department of Financial Services (DFS), Ministry of Finance",
        "implementing_agency": "Commercial Banks, Small Finance Banks, NBFCs",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Existing micro-enterprises looking to expand operations or upgrade equipment",
        "scheme_category": "CREDIT_LOAN",
        "benefit_description": "Term loan and working capital finance from Rs 50,000 up to Rs 5 Lakh without collateral.",
        "benefit_minimum": 50001.0,
        "benefit_maximum": 500000.0,
        "subsidy_percentage": 0.0,
        "application_process": "Submit application with 6-month bank statements, machinery quotes and past sales records via Udyamimitra.",
        "application_url": "https://www.udyamimitra.in",
        "official_information_url": "https://www.mudra.org.in",
        "sources": [
            {
                "source_title": "PMMY Lending Guidelines",
                "source_url": "https://www.mudra.org.in/Offerings",
                "guideline_clause_reference": "Section 2.2: Kishore Loan Category",
                "publication_date": "2024-01-15",
                "verified_by": "SchemeMatch DFS Desk",
                "source_notes": "Verification of loan limit ceilings and eligibility requirements."
            }
        ],
        "documents": [
            {"document_name": "Bank Statement (Last 6 months)", "is_mandatory": True, "issuing_authority": "Bank", "description": "Operational banking turnover proof."},
            {"document_name": "Quotation of Machinery / Raw Material", "is_mandatory": True, "issuing_authority": "Supplier", "description": "Supplier quotation for items to be purchased."}
        ]
    },
    {
        "scheme_code": "MUDRA_TARUN",
        "official_scheme_name": "Pradhan Mantri MUDRA Yojana (PMMY) - Tarun",
        "short_description": "Credit assistance from Rs 5 Lakh to Rs 10 Lakh (enhanced up to Rs 20 Lakh in Budget 2024) for established small enterprises.",
        "ministry_department": "Department of Financial Services (DFS), Ministry of Finance",
        "implementing_agency": "Commercial Banks, SFBs, NBFCs",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Established small businesses requiring expansion capital",
        "scheme_category": "CREDIT_LOAN",
        "benefit_description": "Substantial working capital and asset acquisition finance from Rs 5 Lakh up to Rs 10 Lakh (extendable).",
        "benefit_minimum": 500001.0,
        "benefit_maximum": 1000000.0,
        "subsidy_percentage": 0.0,
        "application_process": "Apply through bank or online portal with past 2 years financial statements and IT returns.",
        "application_url": "https://www.udyamimitra.in",
        "official_information_url": "https://www.mudra.org.in",
        "sources": [
            {
                "source_title": "PMMY Operational Guidelines",
                "source_url": "https://www.mudra.org.in/Offerings",
                "guideline_clause_reference": "Section 2.3: Tarun Category",
                "publication_date": "2024-01-15",
                "verified_by": "SchemeMatch DFS Desk",
                "source_notes": "Authoritative ceiling and documentation prerequisites."
            }
        ],
        "documents": [
            {"document_name": "Income Tax Returns / Audited Accounts (2 Years)", "is_mandatory": True, "issuing_authority": "Income Tax Department / CA", "description": "Financial viability verification."},
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "Ministry of MSME", "description": "Formal MSME classification certificate."}
        ]
    },
    {
        "scheme_code": "STAND_UP_INDIA",
        "official_scheme_name": "Stand-Up India Scheme for SC/ST and Women Entrepreneurs",
        "short_description": "Bank loans between Rs 10 Lakh and Rs 1 Crore to at least one SC or ST borrower and at least one woman borrower per bank branch for greenfield enterprises.",
        "ministry_department": "Department of Financial Services (DFS), Ministry of Finance",
        "implementing_agency": "Scheduled Commercial Banks & SIDBI",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "SC, ST and Women entrepreneurs setting up greenfield (new) ventures",
        "scheme_category": "CREDIT_LOAN",
        "benefit_description": "Composite loan (term loan and working capital) between Rs 10 Lakh and Rs 100 Lakh covering up to 85% of project cost.",
        "benefit_minimum": 1000000.0,
        "benefit_maximum": 10000000.0,
        "subsidy_percentage": 0.0,
        "application_process": "Apply online at Stand-Up India Portal or at scheduled commercial bank branch.",
        "application_url": "https://www.standupmitra.in",
        "official_information_url": "https://www.standupmitra.in/Home/SUISchemes",
        "sources": [
            {
                "source_title": "Stand-Up India Guidelines 2024",
                "source_url": "https://www.standupmitra.in/Home/SUISchemes",
                "guideline_clause_reference": "Clause 2: Eligibility Criteria (SC/ST or Woman Entrepreneur, Greenfield only)",
                "publication_date": "2024-03-01",
                "verified_by": "SchemeMatch Banking Specialist",
                "source_notes": "Official eligibility mandates: minimum 51% shareholding by SC/ST or Woman in non-individual enterprises."
            }
        ],
        "documents": [
            {"document_name": "Caste Certificate / Proof of Gender", "is_mandatory": True, "issuing_authority": "State Revenue Department", "description": "SC/ST certificate or identity proof confirming woman entrepreneur."},
            {"document_name": "Detailed Project Report (DPR)", "is_mandatory": True, "issuing_authority": "Promoter / Consultant", "description": "Techno-economic feasibility report for greenfield unit."},
            {"document_name": "Proof of No Default", "is_mandatory": True, "issuing_authority": "CIBIL / Bank Undertaking", "description": "Borrower must not be in default to any financial institution."}
        ]
    },
    {
        "scheme_code": "PM_VISHWAKARMA",
        "official_scheme_name": "PM Vishwakarma Scheme",
        "short_description": "End-to-end holistic support to traditional artisans and craftspeople working with their hands and tools across 18 approved trades.",
        "ministry_department": "Ministry of MSME & Ministry of Skill Development and Entrepreneurship",
        "implementing_agency": "MoMSME, MoSDE, DFS, and CSC Network",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Traditional artisans and craftspeople in 18 approved trades (Carpenter, Potter, Blacksmith, Weaver, etc.)",
        "scheme_category": "CREDIT_LOAN",
        "benefit_description": "Recognition via PM Vishwakarma Certificate, skill training with Rs 500/day stipend, Rs 15,000 tool kit incentive, and collateral-free enterprise loan up to Rs 3 Lakh (Tranche 1: Rs 1 Lakh at 5% concessional interest, Tranche 2: Rs 2 Lakh).",
        "benefit_minimum": 15000.0,
        "benefit_maximum": 300000.0,
        "subsidy_percentage": 8.0, # Concessional interest subvention
        "application_process": "Register via Common Services Centres (CSC) with biometrics, followed by Gram Panchayat / Urban Local Body verification.",
        "application_url": "https://pmvishwakarma.gov.in",
        "official_information_url": "https://pmvishwakarma.gov.in/Home/SchemeGuidelines",
        "sources": [
            {
                "source_title": "PM Vishwakarma Scheme Guidelines 2023-2028",
                "source_url": "https://pmvishwakarma.gov.in/Home/SchemeGuidelines",
                "guideline_clause_reference": "Section 3: Target Trades and Artisan Eligibility",
                "publication_date": "2023-09-17",
                "verified_by": "SchemeMatch Research Team",
                "source_notes": "Official cabinet guidelines outlining 18 traditional family-based crafts."
            }
        ],
        "documents": [
            {"document_name": "Aadhaar Card", "is_mandatory": True, "issuing_authority": "UIDAI", "description": "Biometric verification."},
            {"document_name": "Bank Passbook", "is_mandatory": True, "issuing_authority": "Bank", "description": "DBT bank account."},
            {"document_name": "Trade Self-Declaration", "is_mandatory": True, "issuing_authority": "Self / Gram Panchayat", "description": "Declaration of engaging in one of 18 trades."}
        ]
    },
    {
        "scheme_code": "PM_SVANIDHI",
        "official_scheme_name": "PM Street Vendor's AtmaNirbhar Nidhi (PM SVANidhi)",
        "short_description": "Micro-credit facility for urban, peri-urban and rural street vendors to restart operational livelihoods.",
        "ministry_department": "Ministry of Housing and Urban Affairs (MoHUA)",
        "implementing_agency": "MoHUA & Small Industries Development Bank of India (SIDBI)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Street vendors, hawkers and thela-wallahs in urban or peri-urban localities",
        "scheme_category": "CREDIT_LOAN",
        "benefit_description": "Collateral-free working capital loan: 1st tranche Rs 10,000, 2nd tranche Rs 20,000 upon timely repayment, and 3rd tranche up to Rs 50,000, with 7% interest subsidy.",
        "benefit_minimum": 10000.0,
        "benefit_maximum": 50000.0,
        "subsidy_percentage": 7.0,
        "application_process": "Apply online at PMSVANidhi portal or via Urban Local Body (ULB) / Town Vending Committee.",
        "application_url": "https://pmsvanidhi.mohua.gov.in",
        "official_information_url": "https://pmsvanidhi.mohua.gov.in/Home/Schemes",
        "sources": [
            {
                "source_title": "PM SVANidhi Operational Guidelines",
                "source_url": "https://pmsvanidhi.mohua.gov.in/Home/Schemes",
                "guideline_clause_reference": "Section 4: Eligibility Criteria for Beneficiaries",
                "publication_date": "2023-10-01",
                "verified_by": "SchemeMatch MoHUA Specialist",
                "source_notes": "Guidelines for street vendor certificate of vending / recommendation letter."
            }
        ],
        "documents": [
            {"document_name": "Certificate of Vending / Letter of Recommendation", "is_mandatory": True, "issuing_authority": "Urban Local Body (ULB) / Town Vending Committee", "description": "Verification of vending activity."},
            {"document_name": "Aadhaar Card", "is_mandatory": True, "issuing_authority": "UIDAI", "description": "Identity verification."}
        ]
    },
    {
        "scheme_code": "PMFME",
        "official_scheme_name": "PM Formalisation of Micro food processing Enterprises (PMFME) Scheme",
        "short_description": "Financial, technical and business support for upgrading existing micro food processing enterprises and SHGs/FPOs.",
        "ministry_department": "Ministry of Food Processing Industries (MoFPI)",
        "implementing_agency": "State Nodal Agencies (SNA) & National Institute of Food Technology (NIFTEM)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Existing and new micro food processing enterprises, SHGs, Producer Co-operatives",
        "scheme_category": "CAPITAL_SUBSIDY",
        "benefit_description": "Credit-linked capital subsidy @ 35% of eligible project cost with a maximum ceiling of Rs 10 Lakh per unit.",
        "benefit_minimum": 50000.0,
        "benefit_maximum": 1000000.0,
        "subsidy_percentage": 35.0,
        "application_process": "Apply online through the PMFME portal with project report and District Resource Person (DRP) facilitation.",
        "application_url": "https://pmfme.mofpi.gov.in",
        "official_information_url": "https://mofpi.gov.in/pmfme",
        "sources": [
            {
                "source_title": "PMFME Scheme Guidelines 2024",
                "source_url": "https://pmfme.mofpi.gov.in/pmfme/#/Home-Page",
                "guideline_clause_reference": "Clause 4.1: Individual Micro Enterprises Support",
                "publication_date": "2024-02-10",
                "verified_by": "SchemeMatch Agri-Food Analyst",
                "source_notes": "35% credit-linked capital subsidy capped at Rs 10 Lakh."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "MSME registration."},
            {"document_name": "FSSAI License / Registration", "is_mandatory": True, "issuing_authority": "FSSAI", "description": "Food safety compliance."},
            {"document_name": "Detailed Project Report for Food Processing Unit", "is_mandatory": True, "issuing_authority": "DRP / Consultant", "description": "Machinery and processing project breakdown."}
        ]
    },
    {
        "scheme_code": "CGTMSE",
        "official_scheme_name": "Credit Guarantee Fund Trust for Micro and Small Enterprises (CGTMSE)",
        "short_description": "Credit guarantee cover to Member Lending Institutions (MLIs) to provide collateral-free loans to new and existing Micro and Small Enterprises.",
        "ministry_department": "Ministry of MSME & SIDBI",
        "implementing_agency": "CGTMSE Trust & Member Lending Institutions",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "New and existing Micro and Small Enterprises in Manufacturing and Services (Trading included up to caps)",
        "scheme_category": "CREDIT_GUARANTEE",
        "benefit_description": "Credit guarantee coverage up to 85% for loans up to Rs 5 Crore (enhanced guarantee for women, SC/ST, and ZED-certified units).",
        "benefit_minimum": 100000.0,
        "benefit_maximum": 50000000.0,
        "subsidy_percentage": 85.0, # Guarantee cover
        "application_process": "Request CGTMSE-backed credit directly through any commercial bank, regional rural bank or NBFC.",
        "application_url": "https://www.cgtmse.in",
        "official_information_url": "https://www.cgtmse.in/AboutUs",
        "sources": [
            {
                "source_title": "CGTMSE Revised Guarantee Guidelines 2024",
                "source_url": "https://www.cgtmse.in/AboutUs",
                "guideline_clause_reference": "Circular No. 224/2023-24: Guarantee Coverage Ceilings",
                "publication_date": "2024-03-31",
                "verified_by": "SchemeMatch Credit Risk Analyst",
                "source_notes": "Credit guarantee ceiling increased to Rs 500 Lakh with concessions for women and aspirational districts."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Valid Udyam number."},
            {"document_name": "Financial Statements & Projections", "is_mandatory": True, "issuing_authority": "CA / Banker", "description": "Cash flow and debt service coverage."}
        ]
    },
    {
        "scheme_code": "MSME_ZED",
        "official_scheme_name": "MSME Sustainable (ZED) Certification Scheme",
        "short_description": "Subsidy on cost of ZED (Zero Defect Zero Effect) certification and handholding for manufacturing MSMEs.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises",
        "implementing_agency": "Quality Council of India (QCI) & National Productivity Council (NPC)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Manufacturing Micro, Small and Medium Enterprises with valid Udyam registration",
        "scheme_category": "GRANT",
        "benefit_description": "Financial subsidy on certification costs: 80% for Micro, 60% for Small, 50% for Medium enterprises (additional 10% for women/SC/ST owned units). Plus handholding support up to Rs 5 Lakh.",
        "benefit_minimum": 10000.0,
        "benefit_maximum": 500000.0,
        "subsidy_percentage": 80.0,
        "application_process": "Register on the ZED portal with Udyam number and complete self-assessment followed by desktop and on-site audit.",
        "application_url": "https://zed.msme.gov.in",
        "official_information_url": "https://zed.msme.gov.in/Home/AboutScheme",
        "sources": [
            {
                "source_title": "MSME Sustainable (ZED) Certification Guidelines",
                "source_url": "https://zed.msme.gov.in/Home/AboutScheme",
                "guideline_clause_reference": "Section 5: Financial Assistance & Eligibility",
                "publication_date": "2023-11-01",
                "verified_by": "SchemeMatch Quality & MSME Desk",
                "source_notes": "Mandates Udyam registration and restricts eligibility to Manufacturing sector."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Proof of Manufacturing MSME status."},
            {"document_name": "Pollution Control Board Clearance / Consent to Operate", "is_mandatory": False, "issuing_authority": "State PCB", "description": "Applicable for Silver/Gold ZED levels."}
        ]
    },
    {
        "scheme_code": "STARTUP_INDIA_SEED",
        "official_scheme_name": "Startup India Seed Fund Scheme (SISFS)",
        "short_description": "Financial assistance to early-stage DPIIT-recognized startups for proof of concept, prototype development, product trials and commercialization.",
        "ministry_department": "Department for Promotion of Industry and Internal Trade (DPIIT), Ministry of Commerce and Industry",
        "implementing_agency": "DPIIT & Selected Incubators across India",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "DPIIT recognized innovative startups incorporated not more than 2 years prior",
        "scheme_category": "GRANT",
        "benefit_description": "Up to Rs 20 Lakh as grant for Proof of Concept / prototype validation, and up to Rs 50 Lakh through convertible debentures or debt.",
        "benefit_minimum": 500000.0,
        "benefit_maximum": 5000000.0,
        "subsidy_percentage": 100.0,
        "application_process": "Apply through Startup India portal by selecting preferred incubators.",
        "application_url": "https://seedfund.startupindia.gov.in",
        "official_information_url": "https://seedfund.startupindia.gov.in/about",
        "sources": [
            {
                "source_title": "SISFS Guidelines 2024",
                "source_url": "https://seedfund.startupindia.gov.in/about",
                "guideline_clause_reference": "Section 4: Startup Eligibility Criteria (DPIIT recognized, < 2 years, < Rs 10L prior monetary support)",
                "publication_date": "2024-01-01",
                "verified_by": "SchemeMatch Innovation Specialist",
                "source_notes": "Strict incorporation age limit (< 2 years) and innovation requirement."
            }
        ],
        "documents": [
            {"document_name": "DPIIT Recognition Certificate", "is_mandatory": True, "issuing_authority": "DPIIT", "description": "Official startup recognition certificate."},
            {"document_name": "Incorporation Certificate (CIN / LLP)", "is_mandatory": True, "issuing_authority": "Ministry of Corporate Affairs", "description": "Proof of incorporation date."}
        ]
    },
    {
        "scheme_code": "DAY_NRLM_SHG",
        "official_scheme_name": "Deendayal Antyodaya Yojana - National Rural Livelihoods Mission (DAY-NRLM)",
        "short_description": "Poverty alleviation through building strong grassroots institutions of poor rural women and linking them to collateral-free bank credit.",
        "ministry_department": "Ministry of Rural Development (MoRD)",
        "implementing_agency": "State Rural Livelihood Missions (SRLM) & Scheduled Commercial / Cooperative Banks",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Rural Women Self Help Groups (SHGs) practicing Panchasutra",
        "scheme_category": "INTEREST_SUBVENTION",
        "benefit_description": "Collateral-free bank loans up to Rs 20 Lakh with interest subvention down to 7% per annum for prompt repayment.",
        "benefit_minimum": 100000.0,
        "benefit_maximum": 2000000.0,
        "subsidy_percentage": 5.0, # Interest subvention
        "application_process": "Apply via Village Organization (VO) / Cluster Level Federation (CLF) to local bank branch.",
        "application_url": "https://nrlm.gov.in",
        "official_information_url": "https://aajeevika.gov.in",
        "sources": [
            {
                "source_title": "DAY-NRLM Financial Inclusion Guidelines",
                "source_url": "https://nrlm.gov.in",
                "guideline_clause_reference": "RBI Master Circular - Deendayal Antyodaya Yojana (NRLM) 2024",
                "publication_date": "2024-07-01",
                "verified_by": "SchemeMatch Rural Development Analyst",
                "source_notes": "Exclusively applicable to rural women SHGs adhering to Panchasutra."
            }
        ],
        "documents": [
            {"document_name": "SHG Resolution & Panchasutra Register", "is_mandatory": True, "issuing_authority": "Self Help Group / SRLM", "description": "Proof of regular meetings, savings and inter-loaning."},
            {"document_name": "Rural Residence Certificate", "is_mandatory": True, "issuing_authority": "Gram Panchayat", "description": "Verification of rural establishment."}
        ]
    },
    {
        "scheme_code": "NSSH_SC_ST",
        "official_scheme_name": "National SC-ST Hub (NSSH) Special Subsidy Scheme",
        "short_description": "Capacity building and capital subsidy to promote entrepreneurship culture among SC and ST entrepreneurs to participate in public procurement.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises",
        "implementing_agency": "National Small Industries Corporation (NSIC)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "SC and ST entrepreneurs with 100% ownership in enterprise (or 51% in partnerships)",
        "scheme_category": "CAPITAL_SUBSIDY",
        "benefit_description": "Special Capital Subsidy @ 25% for purchase of plant & machinery, reimbursement of certification fees, and tender participation fee exemptions.",
        "benefit_minimum": 50000.0,
        "benefit_maximum": 2500000.0,
        "subsidy_percentage": 25.0,
        "application_process": "Register at National SC-ST Hub portal with Udyam number and caste certificate.",
        "application_url": "https://www.scsthub.in",
        "official_information_url": "https://www.scsthub.in/scheme-guidelines",
        "sources": [
            {
                "source_title": "National SC-ST Hub Operational Guidelines",
                "source_url": "https://www.scsthub.in/scheme-guidelines",
                "guideline_clause_reference": "Section 3: Eligibility Criteria for SC/ST Enterprises",
                "publication_date": "2023-08-15",
                "verified_by": "SchemeMatch Affirmative Action Desk",
                "source_notes": "Strict caste verification requirement; requires SC or ST category certificate."
            }
        ],
        "documents": [
            {"document_name": "Caste Certificate (SC/ST)", "is_mandatory": True, "issuing_authority": "Authorized State Revenue Officer", "description": "Mandatory caste proof."},
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Proof of SC/ST entrepreneur registration."}
        ]
    },
    {
        "scheme_code": "PMS_EXHIBITION",
        "official_scheme_name": "Procurement and Marketing Support (PMS) Scheme for MSMEs",
        "short_description": "Reimbursement and financial support to Micro and Small enterprises for participating in trade fairs, exhibitions and modern packaging.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises",
        "implementing_agency": "Office of Development Commissioner (DC-MSME)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Micro and Small manufacturing and service enterprises with valid Udyam registration",
        "scheme_category": "GRANT",
        "benefit_description": "Reimbursement of 80% to 100% of stall charges (up to Rs 1.5 Lakh for domestic and Rs 3 Lakh for international exhibitions) plus packaging design grants.",
        "benefit_minimum": 20000.0,
        "benefit_maximum": 300000.0,
        "subsidy_percentage": 80.0,
        "application_process": "Apply online via DC-MSME PMS portal prior to trade fair participation.",
        "application_url": "https://my.msme.gov.in/MyMsme/Reg/COM_MatuAssistance.aspx",
        "official_information_url": "https://msme.gov.in/procurement-and-marketing-support-pms-scheme",
        "sources": [
            {
                "source_title": "PMS Scheme Guidelines 2024",
                "source_url": "https://msme.gov.in/procurement-and-marketing-support-pms-scheme",
                "guideline_clause_reference": "Section 6: Components and Financial Assistance Scale",
                "publication_date": "2024-02-01",
                "verified_by": "SchemeMatch Trade Desk",
                "source_notes": "Restricted to Micro and Small enterprises. Medium enterprises are excluded."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Verification of Micro or Small category."}
        ]
    },
    {
        "scheme_code": "ASPIRE_INNOVATION",
        "official_scheme_name": "A Scheme for Promotion of Innovation, Rural Industries and Entrepreneurship (ASPIRE)",
        "short_description": "Livelihood Business Incubators (LBIs) and Technology Business Incubators (TBIs) to promote rural agro-industries and entrepreneurship.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises",
        "implementing_agency": "Coir Board, KVIC, and National Small Industries Corporation (NSIC)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Rural entrepreneurs, Agro-business units, and incubatees in agro-rural technologies",
        "scheme_category": "GRANT",
        "benefit_description": "One-time grant assistance up to Rs 1 Crore for machinery/equipment for Livelihood Business Incubators and incubation support.",
        "benefit_minimum": 100000.0,
        "benefit_maximum": 10000000.0,
        "subsidy_percentage": 100.0,
        "application_process": "Submit project proposal to the ASPIRE Steering Committee under DC-MSME.",
        "application_url": "https://aspire.msme.gov.in",
        "official_information_url": "https://msme.gov.in/aspire-scheme-promotion-innovation-rural-industries-and-entrepreneurship",
        "sources": [
            {
                "source_title": "ASPIRE Scheme Guidelines 2023",
                "source_url": "https://aspire.msme.gov.in",
                "guideline_clause_reference": "Section 4: Rural Enterprise Incubation",
                "publication_date": "2023-06-01",
                "verified_by": "SchemeMatch Agro Specialist",
                "source_notes": "Focused on rural agro-business innovations and skill incubation."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Enterprise registration."},
            {"document_name": "Agro-Rural Business Proposal", "is_mandatory": True, "issuing_authority": "Applicant / Incubator", "description": "Proposal for rural industrialization."}
        ]
    },
    {
        "scheme_code": "PUNJAB_IBDP_MSME",
        "official_scheme_name": "Punjab Industrial and Business Development Scheme (MSME Fiscal Incentives)",
        "short_description": "State-level investment incentive offering capital subsidy, 100% electricity duty exemption and stamp duty waiver for MSMEs in Punjab.",
        "ministry_department": "Department of Industries and Commerce, Government of Punjab",
        "implementing_agency": "Punjab Bureau of Investment Promotion (Invest Punjab) & District Industries Centres (DIC)",
        "scheme_level": "STATE",
        "state_code": "PB",
        "target_beneficiary": "Micro, Small and Medium Enterprises physically established in the State of Punjab",
        "scheme_category": "CAPITAL_SUBSIDY",
        "benefit_description": "Capital subsidy of up to 25% on Fixed Capital Investment (FCI) capped at Rs 25 Lakh, electricity duty exemption for 7 years, and 100% stamp duty reimbursement.",
        "benefit_minimum": 50000.0,
        "benefit_maximum": 2500000.0,
        "subsidy_percentage": 25.0,
        "application_process": "Apply online at Invest Punjab Business First Portal before commissioning or within approved window.",
        "application_url": "https://pbindustries.gov.in",
        "official_information_url": "https://pbindustries.gov.in/static/incentives",
        "sources": [
            {
                "source_title": "Punjab Industrial and Business Development Policy 2022-27",
                "source_url": "https://pbindustries.gov.in/static/incentives",
                "guideline_clause_reference": "Chapter 12: Fiscal Incentives for MSMEs in Punjab",
                "publication_date": "2022-11-01",
                "verified_by": "SchemeMatch State Policy Desk",
                "source_notes": "State requirement: Establishment must be situated within the geographical borders of Punjab (state_code == 'PB')."
            }
        ],
        "documents": [
            {"document_name": "Punjab Land / Rent / Lease Deed", "is_mandatory": True, "issuing_authority": "Revenue Authority of Punjab", "description": "Proof of physical enterprise location in Punjab."},
            {"document_name": "Udyam Registration with Punjab Address", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Udyam certificate reflecting Punjab plant location."},
            {"document_name": "Electricity Bill with PSPCL Account", "is_mandatory": True, "issuing_authority": "Punjab State Power Corporation Limited", "description": "Verification of industrial power connection in Punjab."}
        ]
    },
    {
        "scheme_code": "MAHARASHTRA_PSI",
        "official_scheme_name": "Maharashtra Package Scheme of Incentives (PSI) for MSMEs",
        "short_description": "Comprehensive fiscal incentives including interest subsidy, power tariff subsidy and stamp duty exemption for industrial units in Maharashtra.",
        "ministry_department": "Industries, Energy and Labour Department, Government of Maharashtra",
        "implementing_agency": "Directorate of Industries, Maharashtra & District Industries Centres",
        "scheme_level": "STATE",
        "state_code": "MH",
        "target_beneficiary": "Manufacturing MSMEs located in developing zones (B, C, D, D+ and Vidarbha/Marathwada) of Maharashtra",
        "scheme_category": "INTEREST_SUBVENTION",
        "benefit_description": "Interest subsidy @ 5% on term loans for up to 5-7 years, power tariff subsidy of Rs 1 to Rs 2 per unit, and SGST reimbursement up to 80% of FCI.",
        "benefit_minimum": 100000.0,
        "benefit_maximum": 5000000.0,
        "subsidy_percentage": 5.0,
        "application_process": "Register at Maharashtra Maitri Single Window Portal with Eligibility Certificate application.",
        "application_url": "https://maitri.mahaonline.gov.in",
        "official_information_url": "https://di.maharashtra.gov.in",
        "sources": [
            {
                "source_title": "Maharashtra Package Scheme of Incentives (PSI) 2019-2024 (Extended)",
                "source_url": "https://di.maharashtra.gov.in",
                "guideline_clause_reference": "Section 4: Scale of Incentives for MSMEs",
                "publication_date": "2023-04-01",
                "verified_by": "SchemeMatch Maharashtra State Analyst",
                "source_notes": "Geographical restriction: physical plant must be located within Maharashtra (state_code == 'MH')."
            }
        ],
        "documents": [
            {"document_name": "Maharashtra Industrial Plant Deed / MIDC Allotment", "is_mandatory": True, "issuing_authority": "MIDC / Revenue Department MH", "description": "Proof of industrial location in Maharashtra."},
            {"document_name": "Udyam Certificate with Maharashtra State Code", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "MSME verification."}
        ]
    },
    {
        "scheme_code": "CLCSS_TECH",
        "official_scheme_name": "Credit Linked Capital Subsidy Scheme for Technology Upgradation (CLCSS)",
        "short_description": "[DISCONTINUED FOR GENERAL MSMEs as of 31 Mar 2020] Legacy 15% upfront capital subsidy for Micro & Small manufacturing units. Note: Special CLCSS (SCLCSS) for SC/ST MSEs remains active under NSSH.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises",
        "implementing_agency": "SIDBI & NABARD",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Legacy: Micro and Small manufacturing units (Discontinued for fresh general sanctions; see NSSH SCLCSS for SC/ST MSEs)",
        "scheme_category": "CAPITAL_SUBSIDY",
        "scheme_status": "EXPIRED",
        "benefit_description": "Legacy 15% upfront capital subsidy (Max Rs 15 Lakh) concluded on March 31, 2020.",
        "benefit_minimum": 50000.0,
        "benefit_maximum": 1500000.0,
        "subsidy_percentage": 15.0,
        "application_process": "Apply through the lending bank via the Online CLCSS portal.",
        "application_url": "https://clcss.dcmsme.gov.in",
        "official_information_url": "https://msme.gov.in/credit-linked-capital-subsidy-scheme",
        "sources": [
            {
                "source_title": "CLCSS Guidelines for Technology Upgradation",
                "source_url": "https://clcss.dcmsme.gov.in",
                "guideline_clause_reference": "Section 2: Eligible Enterprises and Machinery Ceiling",
                "publication_date": "2023-01-15",
                "verified_by": "SchemeMatch Technology Desk",
                "source_notes": "Restricted to Micro and Small manufacturing units. Sole trading units ineligible."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Verification of Micro/Small manufacturing status."},
            {"document_name": "Machinery Purchase Invoices & Quotations", "is_mandatory": True, "issuing_authority": "OEM / Equipment Supplier", "description": "Evidence of approved technology modernization."}
        ]
    },
    {
        "scheme_code": "SCLCSS_SC_ST",
        "official_scheme_name": "Special Credit Linked Capital Subsidy Scheme (SCLCSS) under National SC-ST Hub",
        "short_description": "25% upfront capital subsidy (up to Rs 25 Lakh) on institutional term loans for SC/ST Micro & Small Enterprises acquiring new plant, machinery and equipment.",
        "ministry_department": "Ministry of Micro, Small and Medium Enterprises (MoMSME)",
        "implementing_agency": "National Small Industries Corporation (NSIC) & Prime Lending Institutions",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "SC/ST owned Micro and Small Enterprises in Manufacturing and Service sectors (excludes trading)",
        "scheme_category": "CAPITAL_SUBSIDY",
        "scheme_status": "ACTIVE",
        "benefit_description": "25% capital subsidy on institutional term loan for new plant & machinery / equipment, capped at Rs 25 Lakh.",
        "benefit_minimum": 50000.0,
        "benefit_maximum": 2500000.0,
        "subsidy_percentage": 25.0,
        "application_process": "Avail term loan from Prime Lending Institution (PLI) and submit subsidy claim online through the SCLCSS portal via lending bank.",
        "application_url": "https://sclcss.msme.gov.in",
        "official_information_url": "https://sclcss.msme.gov.in/Manual/Guidelines.pdf",
        "sources": [
            {
                "source_title": "SCLCSS Official Operational Guidelines (MoMSME / NSSH)",
                "source_url": "https://sclcss.msme.gov.in/Manual/Guidelines.pdf",
                "guideline_clause_reference": "Eligibility Criteria & Plant/Machinery Subsidy Norms",
                "publication_date": "2024-01-01",
                "verified_by": "SchemeMatch MSME Verification Desk",
                "source_notes": "Active 25% subsidy for SC/ST MSEs in manufacturing and services; pure trading activities excluded."
            }
        ],
        "documents": [
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Valid MSE Udyam registration."},
            {"document_name": "SC/ST Caste Certificate", "is_mandatory": True, "issuing_authority": "Competent Revenue Authority", "description": "Proof of SC/ST ownership (>=51% in non-individual entities)."},
            {"document_name": "Bank Term Loan Sanction & New Machinery Invoices", "is_mandatory": True, "issuing_authority": "PLI / OEM", "description": "Proof of term loan and brand-new plant & machinery purchase."}
        ]
    },
    {
        "scheme_code": "MUDRA_TARUN_PLUS",
        "official_scheme_name": "Pradhan Mantri MUDRA Yojana (PMMY) - Tarun Plus",
        "short_description": "Collateral-free institutional loans above Rs 10 Lakh up to Rs 20 Lakh for micro-enterprises that have successfully repaid an earlier Tarun loan.",
        "ministry_department": "Department of Financial Services (DFS), Ministry of Finance",
        "implementing_agency": "Member Lending Institutions (Banks, RRBs, SFBs, NBFCs)",
        "scheme_level": "CENTRAL",
        "state_code": "ALL",
        "target_beneficiary": "Established micro-entrepreneurs who have previously availed and successfully repaid a MUDRA Tarun loan",
        "scheme_category": "CREDIT_LOAN",
        "scheme_status": "ACTIVE",
        "benefit_description": "Collateral-free credit above Rs 10 Lakh up to Rs 20 Lakh backed by CGFMU guarantee.",
        "benefit_minimum": 1000001.0,
        "benefit_maximum": 2000000.0,
        "subsidy_percentage": 0.0,
        "application_process": "Apply via JanSamarth portal or directly at the bank where previous Tarun loan was repaid.",
        "application_url": "https://www.jansamarth.in",
        "official_information_url": "https://www.mudra.org.in",
        "sources": [
            {
                "source_title": "PMMY Tarun Plus Operational Guidelines (DFS, Oct 2024)",
                "source_url": "https://www.mudra.org.in/Offerings",
                "guideline_clause_reference": "Tarun Plus Category (Rs 10L - Rs 20L)",
                "publication_date": "2024-10-24",
                "verified_by": "SchemeMatch DFS Desk",
                "source_notes": "Strictly requires successful repayment of a previous Tarun category loan."
            }
        ],
        "documents": [
            {"document_name": "Previous Tarun Loan Closure / No-Dues Certificate", "is_mandatory": True, "issuing_authority": "Lending Bank / MLI", "description": "Proof of successful repayment of prior Tarun loan."},
            {"document_name": "Udyam Registration Certificate", "is_mandatory": True, "issuing_authority": "MoMSME", "description": "Formal MSME identity."}
        ]
    }
]

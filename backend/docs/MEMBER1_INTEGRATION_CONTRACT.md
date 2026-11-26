# SchemeMatch — Member 1 Integration Contract
**Contract Version: 1.0.0 | ASUSE 2025 Canonical Survey Data Integration**

---

## 1. Workstream Responsibilities & Division of Ownership

| Attribute | Member 1 (Data Science & ML) | Member 2 (Application & Rules) |
| :--- | :--- | :--- |
| **Dataset Ownership** | ASUSE 2025 Master, EDA, cleaning, feature matrices | Scheme catalogue, rule definitions, app database |
| **Techniques** | Unsupervised Clustering (K-Means, Agglomerative) | AST deterministic rule evaluation, FastAPI, React |
| **Primary Output** | Enterprise segments, cluster profiles, archetypes | Three-state eligibility outcomes, document guidance |
| **Touchpoint** | Feature engineering & cluster output schemas | Integration adapter & immutable profile versioning |

---

## 2. Approved ASUSE Feature Dictionary

### 2.1 Numerical CORE6 Features
These 6 continuous numerical features are engineered and approved by Member 1 from the ASUSE enterprise schedule:

| Feature Identifier | Type | Unit | Official Description |
| :--- | :--- | :--- | :--- |
| `receipts_component_sum_rs` | Float | INR | Gross sum of receipts components from enterprise operations. |
| `employment_total_headcount` | Integer| Count | Total headcount of workers (hired regular, casual, and unpaid household). |
| `tenure_under_current_owner_at_location`| Float | Years | Duration of enterprise operations under the current owner at present premises. |
| `opex_total_rs` | Float | INR | Total operational expenditure (raw materials, utilities, rent, wages). |
| `gross_value_added_market_rs` | Float | INR | Gross Value Added calculated at market prices. |
| `fixed_assets_owned_market_value_rs` | Float | INR | Estimated market value of all owned physical plant, building, and assets. |

### 2.2 Categorical Features
| Feature Identifier | Type | Description / Standard Values |
| :--- | :--- | :--- |
| `ownership_form` | String | `PROPRIETARY_MALE`, `PROPRIETARY_FEMALE`, `PARTNERSHIP`, `SHG`, `COOPERATIVE` |
| `nic_section` | String | National Industrial Classification Section code (e.g. `C` = Manufacturing, `G` = Trade, `I` = Services) |
| `b2i227` | String | ASUSE survey item B2.i.227: Government or institutional financial assistance received flag |
| `b2i222` | String | ASUSE survey item B2.i.222: Maintenance of formal books of accounts status |
| `b2i223` | String | ASUSE survey item B2.i.223: Formal statutory registration under relevant government acts |

### 2.3 Unsupervised Cluster Metadata Payload
```json
{
  "cluster_id": 3,
  "cluster_name": "Cluster 3: Rural Agro-Processing Micro Units",
  "cluster_description": "Micro units engaged in secondary processing and value addition of agrarian produce in rural locations.",
  "confidence_score": 0.92,
  "model_version": "KMeans-ASUSE2025-v1",
  "algorithm_used": "K-Means Clustering with Silhouette Optimization"
}
```

---

## 3. Semantic Safety Rules & Explicit Prohibitions

Member 2's application layer enforces the following strict non-interference and interpretation boundaries:

1. **Tenure is NOT Enterprise Age**: `tenure_under_current_owner_at_location` represents tenure under the current entrepreneur at the current site; it must NEVER be assumed to equal overall enterprise legal age.
2. **Fixed Asset Value is NOT Machinery Investment**: `fixed_assets_owned_market_value_rs` reflects general market valuation of all physical assets; it must NEVER substitute for statutory eligible plant and machinery investment under MSME rules.
3. **Receipts Sum is NOT Audited Turnover**: `receipts_component_sum_rs` is a survey schedule aggregate; official schemes require audited financial turnover or GST/IT returns.
4. **Gross Value Added is NOT Personal Income**: `gross_value_added_market_rs` measures economic productivity; it must NEVER be treated as personal income or net taxable profit.
5. **Ownership Form does NOT Prove Caste**: `ownership_form` does not establish an entrepreneur's social category (`SC`/`ST`/`OBC`/`Minority`). Separate applicant self-declaration and caste certificates are mandatory.
6. **Cluster Label NEVER Determines Legal Eligibility**: Belonging to a cluster (e.g. "Cluster 1: Urban Engineering") provides context for peers, but DOES NOT grant legal eligibility for manufacturing subsidies. The statutory rule engine checks all legal conditions independently.

---

## 4. Ingestion Endpoint
- **URL**: `POST /api/integration/member1/ingest`
- **Request Body**: `Member1ProfileIngestRequest` (containing `establishment_id`, `core6`, `categoricals`, and `cluster` payload).
- **Behavior**: Creates a new immutable `EnterpriseProfileVersion` record, updates active pointer on the establishment, triggers audit log, and preserves all canonical datasets intact.

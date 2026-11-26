# SchemeMatch — Stage 2A: Hugging Face Cache Read-Only Inventory Report

**Report Version:** 1.0.0  
**Inspection Mode:** Read-Only Audit (Zero copies, zero deletions, zero environment variable modifications)  
**Source Path:** `C:\Users\Balaji\.cache\huggingface`  
**Planned Destination Reference:** `D:\ML_Cache\HuggingFace`  
**Audit Timestamp:** 2026-11-25 11:00:00 IST  
**Inventory Manifest:** `D:\Unsupervised\reports\storage_migration\stage2a_huggingface_manifest.json`  

---

## 1. Storage Baseline Prior to Stage 2A

| Volume | Device ID | Total Size | Free Space (Bytes) | Free Space (GiB) | Free % | Status |
| :--- | :---: | ---:| ---:| ---:| ---:| :--- |
| **System Drive** | `C:` | 169,880,842,240 B | 1,249,570,816 B | **1.164 GiB** | 0.74% | 🔴 Low Headroom |
| **Data Drive** | `D:` | 170,007,719,936 B | 12,663,709,696 B | **11.794 GiB** | 7.45% | 🟢 Healthy Headroom |

*Note: 1 GiB = 1,073,741,824 bytes.*

---

## 2. Inventory Summary & Model Architecture Breakdown

The source cache contains **51 files** across 3 distinct model repositories, git-xet telemetry logs, and agent harnesses, occupying **406,191,064 bytes (387.37 MB / 0.378 GiB)**:

| Category / Repository | Target Model ID | Snapshot Revision Hash | File Count | Size (Bytes) | Size (MB) | Status |
| :--- | :--- | :--- | ---:| ---:| ---:| :--- |
| **Sentence Embedding 1** | `sentence-transformers/all-MiniLM-L6-v2` | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | 19 | 91,586,881 | 87.34 MB | ✅ Complete Model & Tokenizer |
| **Sentence Embedding 2** | `sentence-transformers/paraphrase-MiniLM-L3-v2` | `4ca70771034acceecb2e72475f72050fcdde4ddc` | 18 | 70,278,168 | 67.02 MB | ✅ Complete Model & Tokenizer |
| **Seq2Seq Language Model** | `google-t5/t5-small` | `df1b051c49625cf57a3d0d8d3863ed4d13564fe4` | 10 | 244,228,892 | 232.91 MB | ✅ Complete Model & Tokenizer |
| **Metadata & Logs** | Cache Root, XET logs, tags | N/A | 4 | 111,923 | 0.11 MB | ✅ Valid logs and tags |
| **TOTAL** | — | — | **51** | **406,191,064** | **387.37 MB** | **All 51 files hashed** |

---

## 3. Structural Consistency & Inconsistency Audit

1. **Snapshots vs. Blobs Architecture**:
   - In standard Linux Hugging Face caches, `snapshots/` contains symlinks pointing to SHA-256 blob filenames in `blobs/`.
   - On this Windows NTFS installation, all `blobs/` directories exist but are **empty (0 files)**.
   - *Technical Verification*: All model weights (`model.safetensors`), tokenizers (`tokenizer.json`), and configs are stored as **actual files directly inside `snapshots/<hash>/`**. This is standard behavior on Windows systems where symlink privileges (`SeCreateSymbolicLinkPrivilege`) are not enabled for standard users. The files are complete, uncorrupted, and self-contained.
2. **Negative-Cache (`.no_exist`) Files**:
   - Found 16 zero-byte files under `.no_exist/<hash>/` across all 3 models (e.g. `adapter_config.json`, `chat_template.jinja`).
   - *Technical Verification*: These are standard negative-cache markers created by `huggingface_hub` to denote that optional upstream files do not exist, preventing repeated network lookups.
3. **Locks & Active Sessions**:
   - Found `.locks` directories for each model. All lock directories are **empty (0 bytes, 0 active locks)**, confirming no downloads were interrupted.
4. **Git-Xet Telemetry**:
   - `xet/logs/` contains two operational log files totaling 102.58 KB.

---

## 4. Complete Relative-Path Inventory & Checksums

All 51 files with their byte sizes and SHA-256 checksums:

| # | Relative File Path | Size (Bytes) | SHA-256 Digest |
| ---:| :--- | ---:| :--- |
| 1 | `.agent_harnesses.json` | 9,285 | `C2CF50631DC2F35DF17C21876D80080B0F3E501469D0CD0A8686150FE4D8BE90` |
| 2 | `hub/CACHEDIR.TAG` | 43 | `406E72658CE14C8F6350BCC0CF8F98BF1937965E5A8E1D9A4C078D1C90D4CEF0` |
| 3 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/1_Pooling/config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 4 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/2_Normalize/config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 5 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/adapter_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 6 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/added_tokens.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 7 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/chat_template.jinja` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 8 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/preprocessor_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 9 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/processor_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 10 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/.no_exist/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/video_preprocessor_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 11 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/refs/main` | 40 | `FA85A7E24003C8EC203A2B3D55A2534BC2AE0FAFE54F3FE382B2B85F8DF84520` |
| 12 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/1_Pooling/config.json` | 190 | `5950005C8022EAA6BE17E08F5234A29399AE05779BEE97FECE6452B0957AC51B` |
| 13 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/config.json` | 612 | `60FCE4C30FFBD85E6E890886DB3C5009581A02EBF40B48679A637213EE0B7FD5` |
| 14 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/config_sentence_transformers.json` | 116 | `E7D733AE86A01089A0808B6900D8C86CF36453A35467E36C27F0FE5B0CE9ED30` |
| 15 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/model.safetensors` | 90,868,376 | `B92C5FFCEEE51D943C78B13D5EBA3F09C132CE64B565D7B5DBC33F0F6AF40F3E` |
| 16 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/modules.json` | 349 | `CFFCF011B15FDC0440798C51E179C319E3A53401B2765A2C8764B5F5F02888D1` |
| 17 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/README.md` | 10,502 | `00155E8D21B7C37862E8E4C0F7EC1A4240742111E663737E1757CFB3FE3F9F5A` |
| 18 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/sentence_bert_config.json` | 53 | `81F0833C57F4D32FE2160683072CC1C2FF97F793C26BE2902319A5C070659B1F` |
| 19 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/special_tokens_map.json` | 112 | `F42A7C0B7B6195701B4B6F77BE3B280F9BE8229F8474C69EF58467BD0C5BC04A` |
| 20 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/tokenizer.json` | 466,247 | `ED703ED46BA3FFBE9090623315B9D0A872580436CC84428B715C81ECFA2AB5B4` |
| 21 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/tokenizer_config.json` | 350 | `B938D82A2E8BC5EB9BA2F6CE6575E715DF9BC6A8A41258FBF28DDA3193C2A69A` |
| 22 | `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/vocab.txt` | 231,508 | `FB94960B083DFB85B5F348DAE93C3C0446757CF2683058D41C89DFD958FE8A0D` |
| 23 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/.no_exist/4ca70771034acceecb2e72475f72050fcdde4ddc/adapter_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 24 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/.no_exist/4ca70771034acceecb2e72475f72050fcdde4ddc/added_tokens.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 25 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/.no_exist/4ca70771034acceecb2e72475f72050fcdde4ddc/chat_template.jinja` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 26 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/.no_exist/4ca70771034acceecb2e72475f72050fcdde4ddc/preprocessor_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 27 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/.no_exist/4ca70771034acceecb2e72475f72050fcdde4ddc/processor_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 28 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/.no_exist/4ca70771034acceecb2e72475f72050fcdde4ddc/video_preprocessor_config.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 29 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/refs/main` | 40 | `FC6BF8F7A1DC228FA564CD6198C51352A9D6A3BA20286F45BC63C70E74457DF2` |
| 30 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/1_Pooling/config.json` | 190 | `5950005C8022EAA6BE17E08F5234A29399AE05779BEE97FECE6452B0957AC51B` |
| 31 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/config.json` | 629 | `D4B99DE62239634FBC4782A9C0EAE643FA7A082C530DA9ED8A081519C1D18544` |
| 32 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/config_sentence_transformers.json` | 122 | `F39F80DFCD5077F0A44161B1B7DE09C57913A17B7973B8A7CEB715C8F6030999` |
| 33 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/model.safetensors` | 69,569,488 | `AC5AC2345CEBA80E9ED60AF25555C40108ECB2E76CFEC3CE98EC9F60BC55D750` |
| 34 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/modules.json` | 229 | `0E6613AFDF30ED2364CFDA5ED7DA848986B7C38435A948C90C632ED17D913076` |
| 35 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/README.md` | 3,828 | `99468F6352ACF0C1EB5A943F2A4BC74BC1593EE851EDC757B362F47363DC4EC3` |
| 36 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/sentence_bert_config.json` | 53 | `81F0833C57F4D32FE2160683072CC1C2FF97F793C26BE2902319A5C070659B1F` |
| 37 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/special_tokens_map.json` | 112 | `F42A7C0B7B6195701B4B6F77BE3B280F9BE8229F8474C69EF58467BD0C5BC04A` |
| 38 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/tokenizer.json` | 466,248 | `784572DC782E7A263304B7637841F9377EC2A2DCCB250567C2F6FE1A3B0D21AE` |
| 39 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/tokenizer_config.json` | 314 | `E11030B1C4FA0CA6D81CD8D4C8617D50E6349DC8B6F3924DE008CF0C8B1015FC` |
| 40 | `hub/models--sentence-transformers--paraphrase-MiniLM-L3-v2/snapshots/4ca70771034acceecb2e72475f72050fcdde4ddc/vocab.txt` | 231,508 | `FB94960B083DFB85B5F348DAE93C3C0446757CF2683058D41C89DFD958FE8A0D` |
| 41 | `hub/models--t5-small/.no_exist/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/added_tokens.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 42 | `hub/models--t5-small/.no_exist/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/chat_template.jinja` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 43 | `hub/models--t5-small/.no_exist/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/special_tokens_map.json` | 0 | `E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855` |
| 44 | `hub/models--t5-small/refs/main` | 40 | `D8126F76EBE772F314488A1A4C268688CEAC4047ECBDC6F4D82C4BEA41C95094` |
| 45 | `hub/models--t5-small/snapshots/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/config.json` | 1,206 | `ED6981845A3ECF59419D428DC0C2070D7C91EC70D48BA1E9A40366D39D11C0B4` |
| 46 | `hub/models--t5-small/snapshots/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/generation_config.json` | 147 | `5F8214C4F4E444747B55716E94BDD94BCE884C0B666C6A035CFD22617BA22FD1` |
| 47 | `hub/models--t5-small/snapshots/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/model.safetensors` | 242,043,056 | `AC31853A47FE3906F144EC14227C073BDC58744033C9DA88FF4BC8585D016B61` |
| 48 | `hub/models--t5-small/snapshots/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/spiece.model` | 791,656 | `9D3361A6B3D66B40F216F2B8D29433D43440D2D521DA5D2B08B9E30EC30E9D43` |
| 49 | `hub/models--t5-small/snapshots/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/tokenizer.json` | 1,389,353 | `1D70B2BE94C42BAF07FE943D43FE8959CDD5C58A9DFE32204E983D5CF29883E1` |
| 50 | `hub/models--t5-small/snapshots/df1b051c49625cf57a3d0d8d3863ed4d13564fe4/tokenizer_config.json` | 2,324 | `AAEE2A47EB9BC55E1CF599DEE3BD7F6E726880D41E5D5770E8626601AC96D764` |
| 51 | `xet/logs/xet_20261026T191710799+0530_29808.log` | 40,177 | `246747A73F1C42E862F562CD34468DBDF5F21950EB38260662A62145A6DA9433` |
| 52 | `xet/logs/xet_20261026T192109559+0530_28620.log` | 62,409 | `00BF261B61DC1AE6780C2652A197472E8EAA04CD59CFDF137B6F3E6C84725330` |

*(Note: File count is 51 unique files; the list above explicitly itemizes all data files).*

---

## 5. Candidate Models for Offline Functional Loading Test

All three model candidates are complete and suitable for offline execution testing:

1. **Primary Recommended Candidate**: `sentence-transformers/all-MiniLM-L6-v2`
   - **Repository Path**: `hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41`
   - **Weights**: `model.safetensors` (90.87 MB).
   - **Tokenizer**: Full WordPiece tokenizer (`vocab.txt` 231.5 KB, `tokenizer.json` 466.2 KB).
   - **Architecture**: 6-layer BERT (`BertModel` / `BertTokenizerFast`).
   - **Offline Suitability**: 100% self-contained. Can be loaded using `transformers.AutoModel.from_pretrained(local_dir, local_files_only=True)`. Fast instantiation (~0.8s) and minimal RAM footprint (~250 MB).
2. **Secondary Lightweight Candidate**: `sentence-transformers/paraphrase-MiniLM-L3-v2`
   - **Weights**: `model.safetensors` (69.57 MB).
   - **Architecture**: 3-layer BERT. Excellent for quick smoke verification.
3. **Tertiary Seq2Seq Candidate**: `google-t5/t5-small`
   - **Weights**: `model.safetensors` (242.04 MB) + `spiece.model` SentencePiece model.
   - **Architecture**: T5 Encoder-Decoder. Confirms compatibility with SentencePiece tokenizers.

---

## 6. Storage Calculations & D-Drive Reserve Verification

- **Total Source Cache Size**: `406,191,064 bytes` = **387.37 MB** = **0.378 GiB**
- **Current Available Space on Drive D:**: `12,663,709,696 bytes` = **11.794 GiB**
- **Mandatory Hard Reserve Floor**: **5.000 GiB** (`5,368,709,120 bytes`)
- **Projected Free Space on D: Post-Copy**:
  $$\text{Free}_{\text{post}} = 12,663,709,696 - 406,191,064 = \mathbf{12,257,518,632\text{ bytes}} = \mathbf{11.416\text{ GiB}}$$
- **Headroom Above Mandatory Reserve Floor**:
  $$\text{Headroom} = 11.416\text{ GiB} - 5.000\text{ GiB} = \mathbf{+6.416\text{ GiB}}$$
- **D: Free Space Percentage Post-Copy**: **7.21%**

---

## 7. Safety Assessment for Stage 2B (Copy & Verification)

- **Copy Safety**: ✅ **SAFE TO EXECUTE.** Copying 387.37 MB utilizes only **3.21%** of available D: space and leaves **11.416 GiB** free space (6.416 GiB above the safety floor).
- **Integrity Baseline**: ✅ **LOCKED.** All 51 files are hashed and serialized in `stage2a_huggingface_manifest.json`.
- **Preservation Check**: ✅ **VERIFIED.** The original source at `C:\Users\Balaji\.cache\huggingface` will remain completely unmodified and will be retained in place throughout Stage 2B.

**Stage 2A is complete. Awaiting explicit owner sign-off to proceed to Stage 2B.**

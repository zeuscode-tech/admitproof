# Global university catalogue: source and licence register

**Verified snapshot:** AdmitProof v3, 24 December 2026 UTC. This is a bibliometric discovery index, **not a teaching-quality, admissions, scholarship, or acceptance-probability ranking**. Each detailed program still requires independent official evidence. The five legacy reviewed programs stay separate. No new program is inferred from a university's research ranking.

## Primary, reusable sources
| Input | Edition/source | Licence and use |
|---|---|---|
| CWTS results/list | [CWTS Leiden Ranking Open Edition 2026](https://open.leidenranking.com/ranking/2026/list), [results DOI 10.5281/zenodo.23598718, version v1, published 4 Nov 2026](https://doi.org/10.5281/zenodo.23598718) | [CWTS Resources](https://open.leidenranking.com/resources) explicitly makes both ranking results and underlying data available under CC0; Zenodo record explicitly identifies CC0-1.0. |
| CWTS university names/countries + ROR IDs | Same version's `CWTS Leiden Ranking Open Edition 2026 - Universities.xlsx`, Zenodo MD5 `2af98924cd2b5372866776a81f12389f` | Exact 3,049 publisher metadata rows transcribed by reading the downloaded workbook, not by inventing university names. Metadata projection in repository (raw workbook not required for offline CI). |
| ROR website/name/location registry | [ROR Data v2.15, 20 Oct 2026, DOI 10.5281/zenodo.23500708](https://doi.org/10.5281/zenodo.23500708), exact public archive `v2.15-2026-10-20-ror-data.zip` | [ROR terms](https://ror.org/about/terms/) allow reuse of organisation metadata/IDs under CC0. Exact ROR ID join; never guessed domains or similar names. |
| GeoNames location fields contained in ROR | [GeoNames data](https://www.geonames.org/export/) via ROR v2.15 | ROR's [dataset licence notice](https://zenodo.org/records/23500708) expressly states GeoNames location data is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), not blanket CC0. Credit: **GeoNames via Research Organization Registry (ROR)**. Coordinates describe registry locations, not independently geocoded campus addresses. Data use/redistribution is commercially allowed with appropriate attribution. |

Attribution: Nees Jan van Eck (2026), CWTS Leiden Ranking Open Edition 2026 – Results, CWTS Leiden University, Zenodo DOI above; Research Organization Registry (2026), ROR Data v2.15 DOI above; GeoNames (CC BY 4.0), via ROR. No copyrighted QS/THE/US News data copied, no logos or provider endorsement implied. Code licence does not override these data licences.

## Exact selection
On the official 2026 list, select time period **2021–2024**, **All sciences**, **World**, **No minimum**, scientific impact, indicator set P/P(top10%)/PP(top10%), order by **P**, check **Core publications only** and **Fractional counting**. [Indicators](https://open.leidenranking.com/information/indicators) defines the publication indicators and aggregation. [Responsible use](https://open.leidenranking.com/information/responsibleuse) explains why ranking indicators should not stand in for broader institutional assessment or student choice.

Official displayed list contained 3,049 institutions and 122 country/territory codes. Ranking list was directly observed via public browser because shell DNS was unavailable (even after authorized DNS checks). Publication indicator P is a research-output statistic; **displayed rounded values**, not an independently recomputed publication count. Rank is the **observed ordinal of that selected, published list**. Displayed P ties can have distinct source ordinals; e.g. #1000 and #1001 both show P = 2,147. We keep display order rather than invent a secondary ranking or include more than 1,000 in the main top list.

- `universities`: exactly source ordinals 1–1000; 1,000 unique CWTS IDs, unique ROR IDs, and 69 represented country/territory codes. Leading row Shanghai Jiao Tong University, P=40,968; last displayed P=2,147.
- `country_supplement`: exactly 53 additional, highest-ranked displayed institution for each otherwise missing country/territory. Their actual source ranks (>1,000, ranging 1,069–3,020) are retained and they are explicitly supplementary. The two collections are disjoint and together cover all 122 source codes. These rows are **not** top-1,000 institutions.
- Country/territory allocation and names are those of the selected source edition; no geopolitical assertion or applicant jurisdiction is implied.
- University ID `ror:<nine-character ROR ID>`; publisher numeric CWTS source ID and link retained independently. Ranks should not be presented as broad academic quality or applicant suitability.
- 1,053 exact ROR metadata records and 1,053 approximate registered-location coordinate pairs. 997/1,000 main records and 1,049/1,053 total have a source-recorded website. Across combined records: 904 original HTTPS websites, 145 original HTTP websites (not upgraded or automatically researched), four null. Current reachability and admission authority are not established solely by ROR. Indexed status is distinct from verified programme evidence; only the five existing legacy programme mappings are marked linked/verified.

## Source identity joins and exceptions
The CWTS interactive list exposes numeric CWTS university ID, ordinal, displayed P, full-name tooltip and country flag code. The CC0 workbook provides full name, ROR ID and country text but not numeric CWTS ID. Operator captured the selected public table via DOM observation; the compact snapshots use a unique FNV-1a 32-bit fingerprint (base-36) of the full name after Unicode NFKC normalization, whitespace collapse and trim. Import requires exactly one workbook full-name fingerprint match (otherwise fails), checks publisher IDs/ordinals/counts/territory codes, and never guesses by fuzzy similarity. The complete compact-text transfer fingerprints matched those obtained in the browser: top1000 `96748814`, supplement `0fbc6300`. See [capture.js](../tools/global-catalogue/capture.js). Exact ROR ID joins from the resulting workbook row to ROR CSV fields; source-specific alias strings split by registry language group separator, not by guessed translation.

Three official page attributes contained unescaped double quotes, truncating the tooltip. Full row abbreviations and publisher workbook names/ROR IDs were reconciled explicitly, not by automatic name approximation:

| CWTS row | Visible publisher label | Verified workbook name / ROR |
|---|---|---|
| [433](https://open.leidenranking.com/ranking/2026/university/433), #582 | Univ Campania Luigi Vanvitelli | University of Campania "Luigi Vanvitelli" / 02kqnpp86 |
| [976](https://open.leidenranking.com/ranking/2026/university/976), #968 | Univ Med & Pharma Carol Davila Bucharest | University of Medicine and Pharmacy "Carol Davila" Bucharest / 04fm87419 |
| [32054](https://open.leidenranking.com/ranking/2026/university/32054), #2240 | Univ Prishtina | University of Prishtina "Hasan Prishtina" / 05t3p2g92 |

## Website edge cases (explicit, not silently substituted)
- Chinese Academy of Medical Sciences & Peking Union Medical College, rank 28 / `ror:02drdmm93`: ROR lists two homepages. [CAMS/PUMC official introduction](https://www.cams.ac.cn/en/AboutCAMSPUMC/Introduction/index.htm) and [PUMC home](https://www.pumc.edu.cn/en/) support the combined authority. Catalogue uses exact ROR-listed CAMS HTTPS and preserves secondary PUMC homepage as alternate. This is not program verification.
- University of Adelaide and University of South Australia historical rankings (#274, #691): ROR inactive and [University of Adelaide official study page](https://www.uni.adelaide.edu.au/study) says new applications ceased with 2026 transition; [institutional history](https://connect.adelaide.edu.au/nodes/view/7378) describes the merger into Adelaide University. Keep distinct historical ranked identities, no current applicant URL or successor identity inference.
- Universiti Teknologi MARA System (#464) inactive historical ROR entity; [official institution network website](https://www.uitm.edu.my/) is a valid organisation site but system identity needs review; keep recorded registry candidates visible as historical/reference metadata, not an active automatically researchable organisation.
- University of Zulia supplement #2959, active ROR record without a website. [Institutional journal front matter](https://produccioncientificaluz.org/index.php/cuestiones/article/download/38523/42799/#page=14) lists an institutional domain, but direct current HTTPS official homepage lookup returned inaccessible. Remain null rather than fabricate an active URL or treat a third-party partner as the university.

## Reproducibility and checksums

Public source artefacts in `backend/data/global-sources/`:
- `cwts-2026-universities.json` exact 3049 University/ROR/Country rows, SHA256 `af605368ce30a46ae796b2c2d49a5dbb8bab5fc03d0446d1edc100301bf25349`. Downloaded workbook SHA256 `7a849143d8c24f58ecdfe0562cc521c0e81b7297a11679a6719f24930ef7bed9`.
- `cwts-visible-top1000.txt` SHA256 `243e48bde0137339129b700f6c82fc2e0c0be0399990c5fc18ad8fbdc38ba94a`.
- `cwts-visible-country-supplement.txt` SHA256 `a066eadfe3f97a557b6106d96990aefb271a307fb36bba23be7344b21915a06b`.
- `ror-v2.15-subset.json` exact selected CSV fields for 1053 ROR records, SHA256 `550abcf3026c62571cb890f31a4b2487a4f8bd77d98ef597ee5b699a73149158`. Original downloaded official archive MD5 `5522990688eb1b94811a8145e131b41e`, SHA256 `7a7bf58d5ac18436ed98daf5da906913761d54869edf86d405e51966609dd133`. Full 39.3 MB archive is not in repository; optional replay from publisher file uses exact checksums, streamed CSV.
- Final generated `backend/data/global-universities.json` SHA256 `60d3bff5ce29a50daf75165123b8c3ebdc779e7e2d4d0e5c79d4cb4388ade922`.

From repo root (no network):
```sh
python -B tools/global-catalogue/ingest.py
cd tools/global-catalogue && PYTHONDONTWRITEBYTECODE=1 python -B -m unittest -v
```
Optional source re-extraction from the exact freely downloadable official files:
```sh
python -B tools/global-catalogue/ingest.py --cwts-workbook /path/to/CWTS-2026-Universities.xlsx --ror-archive /path/to/v2.15-2026-10-20-ror-data.zip
```
The CLI pins the edition and all intermediate artifacts, validates counts/joins, deduplicates numeric and ROR identities, uses atomic output replacement only on actual change and avoids touching output on invalid input. Identical source replays leave existing output untouched. Backend importer independently validates/rebuilds before compiling its read-only catalogue, query indexes and incremental app data. Future ranking refresh requires explicit operator verification and a newly pinned edition; no unattended external download or rewrite. This prevents silently migrating historical ranks/identities or auto-upgrading partially researched programs.

**Measured ingestion QA:** 11/11 offline tests on the exact final snapshot: deterministic replay and no-op idempotence, 3,049 source identities, actual top/supplement ranks, distinct country coverage, coordinates/GeoNames credit, website status and four explicit nulls, exact legacy links and aliases, 3 reviewed publisher exceptions, all 4 source input tamper fail-closed/no pre-existing output overwritten, unsafe/ambiguous website rejection. No paid credentials, AI request or deployment. Public observation is dated acquisition; not current factual freshness.


Independent reconciler additionally compared all 3,049 extracted name/ROR/country rows against the publisher binary workbook (exact equality), checked the original publisher MD5 and SHA256, then reconciled all 1,053 final source rank/identity/country/coordinate/website mappings (`qa/eval-v3/catalog-reconciliation.json`). The original workbook was subsequently moved outside the public checkout; offline deterministic replay from the four extracted artifacts passed 11/11 again. The workbook remains reproducible from its exact Zenodo DOI/checksum. Eight rows demonstrate why source-ranking country and ROR location must remain separate: CWTS groups six Hong Kong and two Macau institutions as CN; ROR location codes HK/MO are preserved independently. Counts use the published ranking allocation, and maps use registry coordinates with GeoNames attribution. No geographic reinterpretation, school merger or official URL upgrade is inferred.

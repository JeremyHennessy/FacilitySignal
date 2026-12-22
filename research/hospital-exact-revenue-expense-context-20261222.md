# Reported hospital revenue and operating expenses (review candidate)

Exact isolated parent `38937ccfa8cb8c1d3927cd7887ea8619d2a85956`; production guard still on `eeffe3b846d93abdf499d26bb8611025989f4524`.

The exact hospital cost report now places CMS G-3 as-filed net patient revenue, total operating expenses and net income together, with source cell actions and a portable evidence CSV. It additionally computes the clearly labeled difference **net patient revenue less operating expenses** when both same-report operands are available and nonnegative. That difference is not an official net-income figure, operating margin, cash flow, or a conclusion about current financial condition. Missing, negative, non-integer or unverified inputs cannot produce a calculated value; original negative numbers and missing values remain visible. No extra dataset or runtime fetch was added to the accounting view: this uses the verified statement already recovered for the same report, CCN, state, dates and edition. Do not deploy until the existing guarded restoration and hosted gates pass.

## Reproduced against the admitted public source

The independent test rehashed the existing CMS-2552-10 statement projection `6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36`, read its 3,561 exact historical report identities and separately recomputed the named G-3 differences from the three original rows.

- MA CCN 224047, report 782555, 2023-11-22 through 2023-12-31: USD 2,929,157 net patient revenue less USD 5,560,630 in expenses is **−USD 2,631,473**; reported net income remains **−USD 2,630,917**.
- CA CCN 050855, report 775808, 2023-10-11 through 2023-12-31: USD 93,359,910 less USD 56,276,728 is **USD 37,083,182**; reported net income is **USD 37,352,021**.
- OH CCN 364053, report 795250, 2024-01-01 through 2024-06-30: net patient revenue not reported; USD 12,838,639 of reported operating expenses therefore yields no calculated figure. No zero is substituted.

All three fixtures rendered at 360, 390, 768, 1024, 1440, 1920, 2560 and 3440 px in isolated Chrome on Windows. At 390 and 1440 the CSV matched the independently read source rows and arithmetic; exact worksheet drill-downs and Back/Forward/reload passed. A corrupted statement-digest control refused amounts, source links and export. Exact arithmetic fixtures included negative results, zero, missing/undefined values, malformed decimals and exclusion of a negative raw operand. Parent had no comparison panel; original reports, fiscal comparisons, and regulatory paths are unchanged.

Verified review assets: JS Git blob `b5282c4a42cc6df0ada750ad852bc7d0fcc45705`, HTML Git blob `dbcf1d307606292ae87f940d53004b9f035fb291`, script stamp `0b9c706a2140f58d`. Hosted baseline separately rehashed unchanged. This is public-data candidate verification, not deployment, full restored-runtime qualification, or release of any private finance.

Replay with existing Chrome and Playwright specified via `BROWSER_EXECUTABLE` and `PLAYWRIGHT_MODULE`: `node scripts/check_hospital_exact_revenue_expense_context_20261222.cjs`.

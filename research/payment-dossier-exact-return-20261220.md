# Payment evidence ↔ matched hospital dossier (staged)

2026-12-20 13:50 UTC cycle · exact main `eeffe3b846d93abdf499d26bb8611025989f4524` · prior isolated head `2eb64540b6435f8c50133d330c70f50b0c68b8d0` · review only.

## Product change

From a pinned exact payment result, a matched hospital now opens on the **same payment program**, scrolls to the payment section and keeps the original exact result as the existing “Back to research” destination. Previously the normal facility link landed on the generic dossier whose payment widget defaulted to Medicare Spending Per Beneficiary even for a different program. For exact payment matches use the pinned state/CCN and existing unique-directory association; unmatched, CCN-only, and aggregate rows still get no facility association. Do not infer that a provider has a penalty, financial consequence or clinical issue merely because a row associates. Keep the publisher's source grain and field values unchanged.

This additive [dependent candidate](payment-dossier-return-candidate-20261220.mjs) is applied **after** [the existing payment exact-link transform](payment-evidence-exact-link-candidate-20261220.mjs) to the pinned main script. Its staged check does not modify `product/product.js`, main, release configuration, Azure or the data estate. Ordinary hospital links and invalid/non-provider program requests retain the existing default. The dossier’s export keeps the exact source links separately from its local navigation.

## Verification

Node native JavaScript, with original product script SHA-256 `2c446efd05f13f4fb0b66effa128c4ecce708640d31909054f733aa45d7bf15e`; 14 SHA-pinned files (payment manifest, eleven original published payment shards, hospital directory and manifest), 4,272 exact assertions. Verified all 1,403 matched Illinois records across eight public program shards for exact dossier state, CCN, program and return link; replayed one exact entry plus its original-value dossier export for each of the eight programs, using the actual product functions with a fixture DOM. Tested unlinked unmatched HAC record, invalid program defaults and direct inconsistent CCN rejection. Syntax and expected scroll path were checked. This is not actual browser navigation, a layout test, a Pages deployment or release acceptance.

[Reproduction](verify-payment-dossier-return-20261220.mjs) takes pristine `product/product.js` and a local root containing the exact published manifest/shard and directory paths without the repository's `web/` prefix.

## Release boundary and next verification

Current main and production remain unchanged; [previous actual public payment observation](payment-evidence-live-baseline-native-qa-20261220.md) remains the baseline. No overlapping work was taken from PRs #793–#779; application integration and qualification are not claimed. [Exact #771 qualification](https://github.com/JeremyHennessy/FacilitySignal/pull/771#issuecomment-7820175171) remains a separate reserved nondeploying runtime gate. When appropriately admitted, test actual browser navigation from a non-default program such as Illinois HAC to its hospital payment section and Back to the exact result, plus copy/reload, warm/UTM, all seven product and four legacy widths, source and guarded acceptance checks. Do not deploy this review artifact as an application.

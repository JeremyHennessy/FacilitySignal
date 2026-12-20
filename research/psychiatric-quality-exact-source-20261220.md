# Portable evidence for CMS psychiatric facility quality observations

Base `eeffe3b846d93abdf499d26bb8611025989f4524`; tested frontend `0ee012e95eee1ffebaeef4a05a974a5e3889808e`, JS SHA-256 `79a2bbfd0af0022cd62266ee2d910418d48f85741f21916cdd594500afefa0bf`. Matching CMS report edition: 2026-11-12. The public source manifest and original source bytes are pinned separately in the replay. No source row, field, directory association, CSS, legacy route, Azure content, or release control changed.

## Customer workflow

Historic CMS program reporting can now be cited directly from the existing psychiatric facility catalog or from a saved dataset/individual record CSV. The portable URL has no unrelated browser query, selects the original jurisdiction and ordinal, and refuses a wrong source digest, wrong state, unresolved ordinal or missing pinned shard without substituting a record. The full historical source row reuses the existing field table and one-row export. A verified matching hospital dossier is linked only when the existing catalog directory contract admits it. An unmatched facility stays source-only. Existing state/national benchmark and ASC populations, search, sort, rendering and CSV layouts are unchanged except for the new trailing URL field on psychiatric facility exports. No equivalence to certification, inspections, regulatory findings, present facility status or clinical quality conclusions is implied.

## Focused rendered evidence

Actual Chrome 159.0.8154.108 at 390, 768, 1024, 1440, 1920, 2560 and 3440px used the four exact Git blobs and read-only public admitted data. The independently parsed Arizona shard has 32 rows; 224 exported matched-dataset row appearances checked, including the first row of page 2 (ordinal 69). The Arkansas ordinal 93 remains source-only. Fourteen individual CSV row appearances matched the original 78 fields plus edition, source, ordinal and portable URL. Link click, browser Back to page 2, Forward and direct reload worked; wrong-state and wrong-digest requests displayed no substitute. The Arizona pinned-shard 503 control withheld the exact row and its export. No uncaught page errors or horizontal document overflow on the tested detail. This is targeted browser/CSV verification, not full greenfield, restored-runtime, legacy acceptance, broad screenshot review or a production release.

[Repeatable Chrome replay](../scripts/verify_ipf_exact_observation_chrome_20261220.cjs) · [Structured verification](./psychiatric-quality-exact-source-20261220.json).

The reserved #771 restored check remains skipped (50148797391). Last verified live production is #761 `f4bc59c12181a548c30cb47f88a623b2c3e4ec36` (50064772447). Current main's guarded preparation stopped before deploy (50140153775). Reconcile the release queue and require exact full qualification plus hosted acceptance before promotion.

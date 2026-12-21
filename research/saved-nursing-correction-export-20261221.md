# Saved nursing evidence: a correction link that works for the recipient

2026-12-21T22:54:03.197Z · isolated candidate; not deployed.

On the prior review checkpoint `3e7f49e2f7d0d84e78e68258462f34ae3aec2d74`, a correction link exported from the saved NY 335148 / AZ 035070 nursing report opened the right source date, but “Back to research” sent a recipient to the sender’s local-only comparison. A fresh Chrome context reproduced the resulting “Select two to four exact saved records” error.

CSV correction links made from a saved comparison now return to the selected facility’s publicly accessible evidence brief. They no longer carry another saved member’s key in the link or require browser-local selection state. The page’s own links still return to the saved comparison. CSV correction links made from an explicitly shareable public comparison still return to that public comparison. This is scoped to correction link destinations; it neither changes the saved report’s row/column contents nor changes the treatment of other types of links.

Desktop Chrome ran 360, 390, 768, 1024, 1440, 1920, 2560 and 3440 px. All eight correction CSV rows had portable provider returns through the saved flow. At 390 and 1440 px the clean recipient reopened the exact NY health date 2026-04-22 and opened the individual brief without saved storage; the public comparison round trip kept its exact public URL; the saved flow preserved the in-app return, Back/Forward and reload. No unhandled page errors or horizontal page overflow in the tested views.

Candidate JS `2fb8c63d3364fd520935c69f10e685463eb8b502`; HTML `6a88d32006059cbda587caefe66190e54ba80439`. Hosted JS `f23dd54feebc92bf97a5baa043658ab0dfea8c3f` and HTML `32dde5b4caa672266cdfb9025416a8b6a8f99535` fetched independently and unchanged. Guarded main `eeffe3b846d93abdf499d26bb8611025989f4524` unchanged. No release, source admission, source retry, protected run or Azure write. [Regression replay](../scripts/check_saved_nursing_correction_export_20261221.cjs).

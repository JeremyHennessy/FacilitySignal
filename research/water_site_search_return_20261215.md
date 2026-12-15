# City care-site search return

Confirmed in ordinary production Chrome: the Cooling tower registrations filter opened Amsterdam Nursing Home's exact city record, but the explicit **Return to city sites** link discarded the `FS-094` scope. The same code path lost borough, keyword, family, page and the originating exact CMS address-review scope.

The candidate uses a bounded allowlist of city list filters in a nested bookmark. It builds an internal route, never a user-supplied navigation target. It preserves existing primary site and source selectors, direct links, published data, and canonical CSV links. Links between property tabs and comparisons retain the same search origin. The source export remains exact and scoped; no facility, ownership, tower or compliance claim is added.

Local asset and syntax checks and the actual helper round trip passed. The guard exercises the filtered list → exact property → comparison → exact return and Back/Forward on the rendered app. Browser qualification and hosted acceptance are pending.

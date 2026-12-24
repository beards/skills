# Review depth: picked from what the change does, and a flag overrides it

`ds-code-review` runs at one of three depths. In `quick` one agent finds and verifies. `standard` adds an independent sweep and independent verification of the entries that matter most. `deep` splits the change into modules, verifies every Finding above nit independently and keeps a coverage inventory. Extra subagents are the main cost of a review: in trials each verifier cost about 75k tokens before it checked anything.

Without a flag the main reviewer picks the depth itself, and may only go deeper as evidence arrives. We considered a fixed `standard` default with `deep` on request. It is cheaper on risky changes, but the user has to judge the risk before every review. A flag is final, whatever the risk, so the user can always cap the cost. Subagents never choose a depth.

`deep` is for changes that themselves alter a contract others rely on, stored data, concurrent behaviour or release order, not for every change that touches such code. The first rule went by what was touched and picked `deep` for 7 of 12 real pull requests, while earlier trials of `deep` cost more than `standard` and found no more serious problems.

The coverage inventory is `deep` only. It was part of every review at first, but it has to be fixed before finding starts, and in most trial runs it was filled in afterwards, where it proves nothing. Two checks stay in every depth because leaving them out hid real problems: problems that existing comments already raise are verified, and so are concrete, high-impact Suspicions.

# Upstream Canonical LXD UI Contribution Notes

## Target Repository & Fork Branch
- Upstream: https://github.com/canonical/lxd-ui
- Contribution guide: https://github.com/canonical/lxd-ui/blob/main/CONTRIBUTING.md
- Target issue: https://github.com/canonical/lxd-ui/issues/1453 (*Search improvements*)
- Fork branch (pushed & tested): https://github.com/dilagencaga/lxd-ui/tree/feat/profile-negated-search

## Current Status
- **Upstream PR Status:** Branch `feat/profile-negated-search` implemented, signed (`Signed-off-by` + GPG), tested (`52/52` Vitest files / `598/598` tests, `tsc`, `eslint`, `prettier`, `stylelint`, `depcruise`), and pushed to fork. Pending GPG public key upload to GitHub (`write:gpg_key`) and Canonical CLA confirmation before opening the PR against `canonical/lxd-ui`.

## Summary of Implemented Change
- Extracted a shared `matchesWithNegation` helper in `src/util/configQuery.tsx` (reused by both `instanceFilter.tsx` and `profileFilter.ts`) to avoid duplicating `!` negation logic.
- Added `profileMatchesQuery` in `src/util/profileFilter.ts` and updated `src/pages/profiles/ProfileList.tsx` so profile search supports `!`-prefixed negated queries (e.g., `!default`, `!user.team=blue`, `!user.backup=`), matching the instance list behavior introduced in `canonical/lxd-ui#2379`.
- Added unit tests in `src/util/profileFilter.spec.ts` covering name, description, `key=value`, empty-value, negated queries, and lone `!` handling.

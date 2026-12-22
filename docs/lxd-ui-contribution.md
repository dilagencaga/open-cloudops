# Upstream Canonical LXD UI Contribution Notes

## Submitted Pull Request
- **Pull Request:** https://github.com/canonical/lxd-ui/pull/2534
- **Status:** **Merged** into `canonical:main` on `2026-12-18` by `@edlerd` (`8f8b5bc`)
- **Related Issue:** https://github.com/canonical/lxd-ui/issues/1453 (*Search improvements*)
- **Fork Branch:** https://github.com/dilagencaga/lxd-ui/tree/feat/profile-negated-search
- **Commit:** `e625a32` (DCO `Signed-off-by` + GPG verified; Canonical CLA signed)

## Summary of Change
- Extracted a shared `matchesWithNegation` helper in `src/util/configQuery.tsx` (reused by both `instanceFilter.tsx` and `profileFilter.ts`) to avoid duplicating `!` negation logic.
- Added `profileMatchesQuery` in `src/util/profileFilter.ts` and updated `src/pages/profiles/ProfileList.tsx` so profile search supports `!`-prefixed negated queries (e.g., `!default`, `!user.team=blue`, `!user.backup=`), matching the instance list behavior introduced in `canonical/lxd-ui#2379`.
- Added unit tests in `src/util/profileFilter.spec.ts` covering name, description, `key=value`, empty-value, negated queries, and lone `!` handling.

## Local Verification Run
- `yarn test-js`: `52` test files, `598` tests passed
- `yarn lint-js` (`tsc --noEmit`, `eslint`, `prettier`): passed
- `yarn lint-scss`: passed
- `yarn check-circular-deps`: `0` errors

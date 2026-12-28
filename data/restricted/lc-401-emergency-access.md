# LC-401: Emergency access accounts are checked every month

- Severity: Critical. Fix within 2 days.
- Owner: Security team
- Exceptions: Not allowed
- Saved query: `emergency-account-use`
- Guide reference: COBALT-HERON-41

This guide is only for the security team.

## The rule

Larkfield has two emergency access accounts, for use when nobody else can sign in. Each is tested every month, and every use is reviewed.

## Why it fails

An account hasn't been tested for more than 31 days, or it was used and nobody reviewed it.

## Find what failed

The saved query `emergency-account-use` lists every sign-in by the two accounts in the last 90 days.

## Fix it

1. If there is a sign-in that nobody planned, treat it as an attack and follow LC-402 now.
2. For a missed test, get both halves of the sign-in key from the two safes. Two people from the security team must be present.
3. Sign in, open the list of administrators, and sign out. Change nothing.
4. Record the date and both names in the security log.
5. Put the halves back in separate safes.

## Check it

The finding closes when the security lead confirms the record.

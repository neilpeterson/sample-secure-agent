# LC-202: Secrets are replaced every 90 days

- Severity: Medium. Fix within 30 days.
- Owner: Identity team
- Exceptions: Allowed, 90 days at most
- Saved query: `old-secrets`

## The rule

Every secret in Key Vault has an end date, and is replaced within 90 days. This is for secrets that can't become a managed identity, such as a partner's API key.

## Why it fails

The secret is more than 90 days old, or it has no end date.

## Find what failed

The saved query `old-secrets` lists each secret that is too old or has no end date, with its vault and its age. It never shows the value of a secret.

## Fix it

1. Check whether the service still needs the secret. If a managed identity can replace it, follow LC-201 instead.
2. Ask the partner or system for a new value. Keep the old one working for now.
3. Save the new value in Key Vault with an end date 90 days from today. Use the Azure portal, so that the value doesn't end up in your command history.
4. Restart the service, and check that it works.
5. Ask the partner or system to switch off the old value.

## Check it

The finding closes after the next nightly check.

## If something breaks

If the service can't sign in after the restart, make the previous version of the secret current again in Key Vault, and contact the partner.

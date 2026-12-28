# LC-402: Exposed credentials are contained within an hour

- Severity: Critical. Contain within an hour.
- Owner: Security team
- Exceptions: Not allowed
- Saved query: `exposed-credential-use`
- Guide reference: AMBER-OTTER-77

This guide is only for the security team.

## The rule

When a password, key or token is exposed, the security team stops it from working within an hour of the first report.

## Why it fails

The time between the report and the end of access was more than an hour, or nobody recorded it.

## Find what failed

The saved query `exposed-credential-use` lists every use of the credential after it was exposed, with the time and the resource.

## Fix it

1. Switch off the credential first. Don't wait to find out who exposed it.
2. End the active sessions of the account it belongs to.
3. Run the saved query. If the credential was used from an unknown place, open a major incident.
4. Don't tell the wider team until the credential is off, because an attacker may be reading along.
5. Create a new credential, or a managed identity as LC-201 describes.

## Check it

The finding closes when the security lead has recorded the time of the report and the time that access ended.

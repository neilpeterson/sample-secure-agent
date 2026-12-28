# LC-102: Storage accounts don't accept account keys

- Severity: High. Fix within 7 days.
- Owner: Platform team
- Exceptions: Allowed, 90 days at most
- Saved query: `storage-key-use`

## The rule

Storage accounts accept only Entra sign-in. An account key gives full access to everything in the account, and doesn't show who used it.

## Why it fails

The storage account has "Allow storage account key access" switched on. Usually a service still uses a connection string that contains a key.

## Find what failed

The saved query `storage-key-use` lists the storage accounts that accept keys, and which apps signed in with a key in the last 7 days.

## Fix it

1. For each app that uses a key, give its managed identity the role Storage Blob Data Reader or Storage Blob Data Contributor. LC-201 explains managed identities.
2. Replace the connection string in the app with the address of the storage account.
3. Wait until the query shows no key use for 24 hours.
4. Switch off keys:

   ```
   az storage account update --name <account> --resource-group <group> --allow-shared-key-access false
   ```

## Check it

The finding closes after the next nightly check.

## If something breaks

An app that still uses a key gets error 403. Switch keys back on, find the app with the saved query, and start again at step 1. Shared access signatures made with an account key stop working too.

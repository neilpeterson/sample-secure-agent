# LC-101: Storage accounts don't allow public access

- Severity: Critical. Fix within 2 days.
- Owner: Platform team
- Exceptions: Not allowed
- Saved query: `public-storage`

## The rule

No storage account may let people read its files without signing in.

## Why it fails

The storage account has "Allow Blob anonymous access" switched on. This is often left over from a test, or copied from an old template.

## Find what failed

The saved query `public-storage` lists the storage accounts that allow public access, and how many anonymous requests each had in the last 7 days.

## Fix it

1. Look at the anonymous requests. If there are any, find out who makes them and give them another way to get the files, such as signing in with Entra.
2. Switch off public access:

   ```
   az storage account update --name <account> --resource-group <group> --allow-blob-public-access false
   ```

3. Make the same change in the service's Bicep, so that the next deployment doesn't undo it.

## Check it

The finding closes after the next nightly check. Anonymous requests to the account now fail with error 409.

## If something breaks

A web page or app that read files without signing in stops working. Don't switch public access back on. Publish files that are meant to be public through the company's content delivery network.

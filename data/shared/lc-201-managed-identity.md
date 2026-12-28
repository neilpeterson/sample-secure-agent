# LC-201: Services sign in with a managed identity

- Severity: High. Fix within 7 days.
- Owner: Identity team
- Exceptions: Allowed, 90 days at most
- Saved query: `client-secret-sign-ins`

## The rule

A service that runs in Azure signs in to other Azure services with a managed identity. It doesn't use a client secret or a password.

## Why it fails

The service has an app registration with a client secret, and it used that secret to sign in during the last 30 days.

## Find what failed

The saved query `client-secret-sign-ins` lists the services that signed in with a client secret, and what they signed in to.

## Fix it

1. Give the service a managed identity. For a container app:

   ```
   az containerapp identity assign --name <app> --resource-group <group> --system-assigned
   ```

2. Give that identity the same roles that the app registration has. Leave out any role that the service doesn't use.
3. In the code, use `DefaultAzureCredential` and remove the client secret from the settings.
4. Deploy, and wait until the query shows no sign-ins with the secret for 24 hours.
5. Delete the client secret.

## Check it

The finding closes after 7 days without a sign-in that uses the secret.

## If something breaks

Error 403 usually means that the managed identity is missing a role. A new role can take up to 10 minutes to work.

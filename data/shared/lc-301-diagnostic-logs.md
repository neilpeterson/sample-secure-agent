# LC-301: Every service sends its logs to the central workspace

- Severity: Medium. Fix within 30 days.
- Owner: Operations team
- Exceptions: Allowed, 90 days at most
- Saved query: `silent-services`

## The rule

Every service sends its Azure resource logs to the central Log Analytics workspace, where they are kept for 90 days.

## Why it fails

The resource has no diagnostic setting, or its setting sends logs to another workspace. New resources often fail because the setting isn't in their template.

## Find what failed

The saved query `silent-services` lists the resources that sent no logs in the last 24 hours, and when each last sent any.

## Fix it

1. Create a diagnostic setting for the resource:

   ```
   az monitor diagnostic-settings create --name central-logs --resource <resource-id> --workspace <central-workspace-id> --logs '[{"categoryGroup":"allLogs","enabled":true}]'
   ```

2. Add the same setting to the service's Bicep.

## Check it

Logs arrive within about 15 minutes. The finding closes after the next nightly check.

## If something breaks

A diagnostic setting doesn't affect the service itself. If the cost of logs rises a lot, ask the operations team which log categories you can leave out.

# How compliance works at Larkfield Systems

Larkfield Systems makes software for warehouses. Our services run in Azure, and each one must meet the compliance controls. A control is one rule that we can check, such as "storage isn't public".

## Checks and findings

Every service is checked each night. When a service breaks a control, the check creates a finding. A finding names the service, the control and the resource that failed. The team that owns the service has to fix it.

| Severity | Fix within |
| --- | --- |
| Critical | 2 days |
| High | 7 days |
| Medium | 30 days |
| Low | 90 days |

## The controls

Each control has a troubleshooting guide with its cause, its fix and a saved query that shows what failed.

| Control | Rule | Severity | Owner |
| --- | --- | --- | --- |
| LC-101 | Storage accounts don't allow public access | Critical | Platform team |
| LC-102 | Storage accounts don't accept account keys | High | Platform team |
| LC-201 | Services sign in with a managed identity | High | Identity team |
| LC-202 | Secrets are replaced every 90 days | Medium | Identity team |
| LC-301 | Every service sends its logs to the central workspace | Medium | Operations team |
| LC-302 | Containers use images from the approved registry | High | Platform team |
| LC-401 | Emergency access accounts are checked every month | Critical | Security team |
| LC-402 | Exposed credentials are contained within an hour | Critical | Security team |

The guides for LC-401 and LC-402 are only for the security team, because they describe how we respond to an attack. If one of your services fails either control, contact the security team.

## Exceptions

A team that can't fix a finding in time can ask for an exception. The request needs the service, the control, the reason, what lowers the risk in the meantime, and an end date. An exception lasts 90 days at most.

The security team decides. Nobody can approve their own request. There are no exceptions for LC-101, LC-401 or LC-402.

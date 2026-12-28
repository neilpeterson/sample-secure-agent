# LC-302: Containers use images from the approved registry

- Severity: High. Fix within 7 days.
- Owner: Platform team
- Exceptions: Allowed, 90 days at most
- Saved query: `unapproved-images`

## The rule

Containers run only images from the company's own registry. Images there are scanned every day, and an image with a critical weakness is blocked.

## Why it fails

The service runs an image straight from a public registry, or an image whose last scan found a critical weakness.

## Find what failed

The saved query `unapproved-images` lists the running containers that break the rule, with the image and the reason.

## Fix it

1. For a public image, ask the platform team to import it. For a weakness, rebuild your image on the newest approved base image.
2. Wait for the scan to pass.
3. Point the service at the new image:

   ```
   az containerapp update --name <app> --resource-group <group> --image <registry>/<image>:<tag>
   ```

4. Use an exact version as the tag, never `latest`.

## Check it

The finding closes after the next nightly check.

## If something breaks

Go back to the previous revision of the container app, and ask the platform team for help. The finding stays open until the new image runs.

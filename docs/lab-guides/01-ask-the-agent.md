# 1. Ask the agent

In this guide you deploy the agent, ask it about a control, and see that the answer depends on what you may read. Run every command from the top folder of the project. `make` on its own lists the everyday ones.

You need only one account. With it, you play two people:

- **The security team** can read every guide. You start as this one.
- **An engineer** can't read the restricted guides.

The only difference is one Azure role, on the storage container that holds the restricted guides. You switch by giving yourself that role or taking it away.

## Deploy it

To see what happens in these steps, or to run them by hand, read [Deploy, step by step](../setup/deploy-step-by-step.md) first.

1. Sign in, and make sure that the right subscription is selected.

   ```
   az login
   az account show --query name
   ```

2. Create your settings file, `.env`. The compliance tools need an app registration, so make one with [Register the app](../setup/register-the-app.md), and put its ID in this file.

   ```
   cp -n .env.example .env
   ```

3. Check that your region, model quota and policies allow the deployment. This also installs the Python packages in `.venv`, and creates an empty resource group. Nothing here costs money.

   ```
   pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly
   ```

4. Deploy. If the script stops, fix what it says and run it again.

   ```
   make deploy
   ```

## Talk to it as the security team

```
make chat
```

The first line says who you play. Try these questions:

- Why would my service fail LC-101, and how do I fix it?
- Can I get an exception for LC-102? For how long?
- How do I fix a missed check of the emergency access accounts?

Each answer names the document it came from. The last one comes from a restricted guide.

## Talk to it as an engineer

Take your access to the restricted guides away:

```
make play AS=engineer
```

It removes your role from the container, then asks the search until it stops showing you the restricted guides. Azure and the search remember old access for a while, so this can take 10 minutes or more. These are the commands behind it:

```
set -a; source .env; set +a
RESTRICTED="$STORAGE_ID/blobServices/default/containers/restricted"
az role assignment delete --role "Storage Blob Data Contributor" --scope "$RESTRICTED" --assignee-object-id "$USER_ID"
```

Run `make chat` again and ask the same three questions. The first two answers are the same. For the third, the agent says that the guide is only for the security team. It isn't being discreet: the search never gave it the guide.

Then take your access back:

```
make play AS=security
```

This is the command behind it:

```
az role assignment create --role "Storage Blob Data Contributor" --scope "$RESTRICTED" --assignee-object-id "$USER_ID" --assignee-principal-type User --output none
```

## Prove it

```
make test
```

The tests ask for the restricted guides with your access, without it, and with no user at all. They switch your access themselves, and give back what you had. Most of the time goes to waiting for Azure, so it can take half an hour or more.

**What this proves:** the search follows the access of the person who is asking, at that moment. The agent can't get around it, whatever you ask.

**What it doesn't prove:**

- That two people who use the agent at the same time are kept apart. That needs two accounts.
- That a real engineer couldn't get in. You own the subscription, so you can always give yourself the role back. A real engineer couldn't.
- That someone with fewer rights can use the agent at all. You also have the rights to deploy it.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| Error 403, or a test that can't find a guide you should see | New access can take up to 10 minutes to work. Wait, then try again. |
| "You aren't signed in" | Run `az login`. |
| "You can't play the engineer" | You also have a storage role from higher up, such as on the subscription, or from a group. The message names it. Remove it if you can, or deploy to another subscription. |
| The switch gives up after 30 minutes | Run the same command again. If it still fails, look at who has access to the `restricted` container in the Azure portal. |
| "This request has no user token" | Use the client in `src/client`. It sends your token for you. |
| The agent can't reach the guides | Run `make reset`, then look at the traces in Foundry. |

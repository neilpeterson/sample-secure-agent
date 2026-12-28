# 1. Ask the agent

In this guide you deploy the agent, ask it about a control, and see that it gives two people different answers. All commands are for PowerShell 7 on macOS, run from the top folder of the project.

You play two people:

- **You** deploy the agent, and belong to the security team.
- **The engineer** is your second user, who can use the agent and nothing else.

## Deploy it

1. Sign in, and make sure that the right subscription is selected.

   ```powershell
   az login
   az account show --query name
   ```

2. Create your settings file. Open `.env` and set `ENGINEER_UPN` to the sign-in name of your second user.

   ```powershell
   Copy-Item .env.example .env
   ```

3. Check that your region, model quota and policies allow the deployment. This creates an empty resource group, but nothing that costs money.

   ```powershell
   ./scripts/deploy.ps1 -CheckOnly
   ```

4. Deploy. If the script stops, fix what it says and run it again.

   ```powershell
   ./scripts/deploy.ps1
   ```

## Talk to it as yourself

```powershell
.venv/bin/python src/client/chat.py
```

Try these questions:

- Why would my service fail LC-101, and how do I fix it?
- Can I get an exception for LC-102? For how long?
- How do I fix a missed check of the emergency access accounts?

Each answer names the document it came from. The last one comes from a guide that only the security team can read.

## Talk to it as the engineer

Sign in as the engineer once. This sign-in has its own folder, so your own stays as it is.

```powershell
$tenant = az account show --query tenantId --output tsv
$env:AZURE_CONFIG_DIR = "$HOME/.azure-larkfield-engineer"
az login --tenant $tenant --allow-no-subscriptions
Remove-Item Env:AZURE_CONFIG_DIR
```

Then ask the same three questions.

```powershell
.venv/bin/python src/client/chat.py --as engineer
```

The first two answers are the same. For the third, the agent says that the guide is only for the security team. It isn't being discreet: the search never gave it the guide.

## Prove it

```powershell
.venv/bin/python -m pytest tests
```

The tests ask for the restricted guides as you, as the engineer, and with no user at all. Only you should get them.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| Error 403, or a test that can't find a guide you should see | New access can take up to 10 minutes to work. Wait, then try again. |
| "You aren't signed in" | Sign in again as that person. |
| "This request has no user token" | Use the client in `src/client`. It sends your token for you. |
| The agent can't reach the guides | Run `./scripts/reset.ps1`, then look at the traces in Foundry. |

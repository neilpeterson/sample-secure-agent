# 1. Ask the agent

In this guide you deploy the agent, ask it about a control, and see that it gives two people different answers. Run every command from the top folder of the project. `make` on its own lists them all.

You play two people:

- **You** deploy the agent, and belong to the security team.
- **The engineer** is your second user, who can use the agent and nothing else.

## Deploy it

To see what happens in these steps, or to run them by hand, read [Deploy, step by step](0-deploy-step-by-step.md) first.

1. Sign in, and make sure that the right subscription is selected.

   ```
   az login
   az account show --query name
   ```

2. Create your settings file. Open `.env` and set `ENGINEER_UPN` to the sign-in name of your second user.

   ```
   make settings
   ```

3. Check that your region, model quota and policies allow the deployment. This creates an empty resource group, but nothing that costs money.

   ```
   make check
   ```

4. Deploy. If the script stops, fix what it says and run it again.

   ```
   make deploy
   ```

## Talk to it as yourself

```
make chat
```

Try these questions:

- Why would my service fail LC-101, and how do I fix it?
- Can I get an exception for LC-102? For how long?
- How do I fix a missed check of the emergency access accounts?

Each answer names the document it came from. The last one comes from a guide that only the security team can read.

## Talk to it as the engineer

Sign in as the engineer once. This sign-in has its own folder, so your own stays as it is.

```
make login-engineer
```

Then ask the same three questions.

```
make chat-engineer
```

The first two answers are the same. For the third, the agent says that the guide is only for the security team. It isn't being discreet: the search never gave it the guide.

## Prove it

```
make test
```

The tests ask for the restricted guides as you, as the engineer, and with no user at all. Only you should get them.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| Error 403, or a test that can't find a guide you should see | New access can take up to 10 minutes to work. Wait, then try again. |
| "You aren't signed in" | Run `az login` for yourself, or `make login-engineer` for the engineer. |
| "This request has no user token" | Use the client in `src/client`. It sends your token for you. |
| The agent can't reach the guides | Run `make reset`, then look at the traces in Foundry. |

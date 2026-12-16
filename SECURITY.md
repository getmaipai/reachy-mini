# Security

How MaiPai for Reachy Mini treats your network and your keys, and how to report a problem. Bot-owned page: sync-bot.sh never overwrites it.

## What the project promises

- Nothing in the robot or the host contacts a server you did not choose.
- The settings page listens only on the computer it runs on until you turn on LAN access, and then asks every other device for a token.
- No key, token or password is stored in this repository. `bash scripts/check.sh` scans every tracked file for key-shaped values.

Add the promises that are specific to this robot below, each with the file that decides it.

## Report a problem privately

Please do not post a security problem in a public issue. Use GitHub's Security tab ("Report a vulnerability") when it is switched on. Until then, open a normal issue that says only "I have a security report" with no detail, and we will arrange a private way to receive it.

## Check it yourself

Point your own AI assistant at this repository with the prompt in [VERIFY.md](VERIFY.md).

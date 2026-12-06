# The Discord invite that repairs itself

`https://online.dw1horizon.com/discord` always opens the project's Discord, and the page's Discord button reads the
same invite from `https://online.dw1horizon.com/discord.json`. Nobody has to edit a link or deploy the page when an
invite dies: `keep_invite.py`, run from a timer on the machine that serves `online.dw1horizon.com`, asks Discord about
the invite in use and, when Discord says it no longer exists, has the bot make a new permanent one and points both
addresses at it.

## Setup

The bot needs Create Invite in the channel new members land in. With the script copied next to the online server:

```ini
# ~/.config/systemd/user/discord-invite.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 %h/online/bin/keep_invite.py --token-file BOT_TOKEN_FILE \
  --channel CHANNEL_ID --dir %h/online/discord \
  --on-change "sudo -n nginx -t && sudo -n systemctl reload nginx"

# ~/.config/systemd/user/discord-invite.timer
[Timer]
OnCalendar=*:07/10
Persistent=true
[Install]
WantedBy=timers.target
```

Run the script once without `--on-change` (it writes `redirect.conf`), then add to the site's `server` block:

```nginx
include /path/to/online/discord/redirect.conf;
```

`redirect.conf` holds the two locations and is rewritten only when the invite changes. To move to an invite of your
choice, write its code in `code` and start the service.

## Checks

`node web/test/links.mjs` (before every page deployment, and daily in the Links workflow) fails when the invite these
addresses give, or the page's own fallback invite, is gone or has an expiry date.

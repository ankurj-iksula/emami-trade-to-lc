# Auto deploy on the workshop server

Every push to the branch `workshop` goes live on https://trade2lc.iksulalive.com by itself. The server asks
GitHub once a minute, so nothing has to connect to the server. The result is shown at
https://trade2lc.iksulalive.com/deploy-status.txt (`DEPLOYING`, `LIVE` or `FAILED`, with the commit).

- Before each update the database is saved in `/var/backups/trade-lc` (newest 10 files).
- If the new version does not start, the version before it is started again. Database changes are not undone.
- After each deploy a self-check runs and adds its lines to the status page: the database, the background
  worker, the PDF service, the file store, and which outside services still use their local stand-in.
  Then a signed-in walk: made-up users sign in on the password page, open the data of every screen,
  make every Excel export and report, and take a made-up LC pack to its LC number with its Word and PDF
  files. The walk runs in one database transaction that is always undone, with files and mail in a
  temporary folder, so it leaves nothing behind and sends nothing.
  `CHECKS OK` means all passed. A failed check does not undo the deploy; its line says what to look at.
- Only people who may push to `workshop` can change the server, because the deploy runs as root.

## One-time setup

Step 1, on the server. The repository is public, so no key is needed. This waits in the background until the
branch `workshop` is on GitHub, then sets everything up:

```
sudo systemd-run --unit=trade-lc-setup --setenv=HOME=/root bash -c 'until [ -d /opt/trade-lc/app/.git ] || git clone -b workshop https://github.com/ankurj-iksula/emami-trade-to-lc.git /opt/trade-lc/app; do sleep 60; done; bash /opt/trade-lc/app/infra/deploy/server/setup.sh'
```

Look at it with `sudo journalctl -u trade-lc-setup -n 50`. If the server restarts while it waits, run it again.

Step 2, on the server, when the status page says `LIVE`: make the first administrator.

```
cd /opt/trade-lc/app
sudo docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
```

## Look at the log, or try a failed version again

```
sudo docker compose -f /opt/trade-lc/app/docker-compose.prod.yml exec web python manage.py self_check
sudo journalctl -u trade-lc-deploy -n 100
sudo rm /var/lib/trade-lc/tried
```

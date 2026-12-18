# Auto deploy on the workshop server

Every push to the branch `workshop` goes live on https://trade2lc.iksulalive.com by itself. The server asks
GitHub once a minute, so nothing has to connect to the server. The result is shown at
https://trade2lc.iksulalive.com/deploy-status.txt (`DEPLOYING`, `LIVE` or `FAILED`, with the commit).

- Before each update the database is saved in `/var/backups/trade-lc` (newest 10 files).
- If the new version does not start, the version before it is started again. Database changes are not undone.
- Only people who may push to `workshop` can change the server, because the deploy runs as root.

## One-time setup

Step 1, on the server: make a key that can only read this repository, and show it.

```
sudo mkdir -p /opt/trade-lc /root/.ssh
sudo ssh-keygen -q -t ed25519 -N '' -C trade2lc-server -f /root/.ssh/trade_lc_deploy
sudo cat /root/.ssh/trade_lc_deploy.pub
```

Step 2, on GitHub: repository Settings, Deploy keys, Add deploy key. Paste the line. Leave "Allow write access" off.

Step 3, on the server, after the branch `workshop` is on GitHub:

```
sudo git clone -b workshop -c core.sshCommand="ssh -i /root/.ssh/trade_lc_deploy -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" git@github.com:ankurj-iksula/emami-trade-to-lc.git /opt/trade-lc/app
sudo bash /opt/trade-lc/app/infra/deploy/server/setup.sh
```

Step 4, on the server, when the status page says `LIVE`: make the first administrator.

```
cd /opt/trade-lc/app
sudo docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
```

## Look at the log, or try a failed version again

```
sudo journalctl -u trade-lc-deploy -n 100
sudo rm /var/lib/trade-lc/tried
```

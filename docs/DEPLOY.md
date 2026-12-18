# Deploying Trade to LC

This guide puts the app on one Linux server with Docker, with HTTPS on your own web address.
It then explains how to move the same app to Azure later.

You type every command in a terminal on the server, unless the step says otherwise.
Replace `trade.example.com` with your real web address everywhere.

Files used by this guide:

- `docker-compose.prod.yml` (repository root): the list of services and how they start.
- `.env.production.example` (repository root): every setting, with a one-line note each.
- `backend/Dockerfile`: the backend image (web process and background worker).
- `frontend/Dockerfile`: the screens image (nginx).
- `infra/deploy/nginx.conf`: the nginx settings inside the screens image.

The workshop server works in another way. Other projects run on it, so its own nginx gives HTTPS, Caddy is not
started, and every push to the branch `workshop` goes live by itself. Its guide is
[infra/deploy/server/README.md](../infra/deploy/server/README.md). Sections 8 and 10 to 17 below are true for it too,
with two changes: the folder is `/opt/trade-lc/app`, and every `docker compose` command that starts something needs
both files: `docker compose -f docker-compose.prod.yml -f docker-compose.nginx.yml`.

## a. What runs where

| Service | Image | What it does | Reachable from the internet |
|---|---|---|---|
| caddy | caddy:2 | HTTPS for your web address; gets and renews the certificate by itself | Yes, ports 80 and 443 |
| frontend | built from `frontend/` | Shows the screens; passes `/api/` and `/admin/` to web; serves `/static/` | No (only through caddy) |
| web | built from `backend/` | Django API and admin pages (gunicorn, port 8000) | No |
| worker | same image as web | Background jobs: mailbox check, reading documents, scheduled reports | No |
| db | postgres:16 | The database | No |
| gotenberg | gotenberg/gotenberg:8 | Turns Word files into PDF for the LC pack | No |

Data is kept in Docker volumes, so it survives restarts and updates:

- `pgdata`: the database.
- `media`: stored documents (until Blob Storage is set).
- `maildrop`: the local mail folder (until Microsoft Graph is set).
- `static`: admin page styles.
- `caddy_data` and `caddy_config`: HTTPS certificates.

Until their keys are set, the app uses local stand-ins:

- No Azure OpenAI keys: a rule-based reader reads the documents.
- No Graph keys: mail comes from the `maildrop` volume instead of the shared mailbox.
- No Blob Storage connection: files are kept in the `media` volume.

### Why Caddy for HTTPS

We put Caddy in front of the nginx screens container. The other common way is nginx with certbot.

- Caddy gets the Let's Encrypt certificate on first start and renews it by itself.
- Caddy needs no extra container, no renewal timer and no reload script.
- The whole Caddy setting is one line in `docker-compose.prod.yml`.
- With certbot, the first certificate needs a separate start-up step, and renewals need a timer and an nginx reload.
- On Azure, Caddy is not used: Container Apps gives HTTPS itself, and the same frontend image runs behind it.

## b. Run it on an AWS server (for the workshop)

### 1. Create the server

1. Sign in to the AWS console.
2. At the top right, choose the region Asia Pacific (Mumbai), `ap-south-1`. Then open EC2 and choose Launch instance.
3. Choose Ubuntu Server 24.04 LTS, 64-bit (x86).
4. Choose the type `t3.medium` (2 vCPU and 4 GB memory). Set the disk to 40 GB, type gp3, and switch on its encryption.
5. Reason for this size: the database, three web processes, the worker and Gotenberg (which runs LibreOffice) use about 2 to 3 GB together. Building the images also needs memory. 2 GB is too tight.
6. Create or choose an SSH key pair, and download the key file. Keep it safe.
7. Create the server.

### 2. Give the server a fixed address

1. In EC2, open Elastic IPs and choose Allocate Elastic IP address.
2. Select the new address, choose Associate, and pick the server.
3. Write down this address. This guide calls it `SERVER_IP`.

### 3. Open the ports

1. Open the server in EC2, then the Security tab, then its security group.
2. Choose Edit inbound rules.
3. Allow SSH, port 22, only from your own office or home IP address.
4. Allow HTTP, port 80, from anywhere. Caddy needs it to get the certificate.
5. Allow HTTPS, port 443, from anywhere.

### 4. Point your web address at the server

1. Open the DNS settings where your domain is managed.
2. Add an A record: name `trade` (for `trade.example.com`), value `SERVER_IP`.
3. Wait until it works. On your own computer, run `nslookup trade.example.com`. It must show `SERVER_IP`.
4. Do this before the first start. Caddy asks for the certificate when it starts.

### 5. Connect to the server

1. On your computer, run:

   ```
   ssh -i path/to/your-key.pem ubuntu@SERVER_IP
   ```

2. The user name on this server is `ubuntu`.

### 6. Install Docker

1. Install Docker with Docker's own install script:

   ```
   curl -fsSL https://get.docker.com -o get-docker.sh
   sudo sh get-docker.sh
   ```

2. Let your user run Docker without sudo:

   ```
   sudo usermod -aG docker $USER
   ```

3. Log out (`exit`) and connect again.
4. Check that it works. Both commands must print a version:

   ```
   docker version
   docker compose version
   ```

5. Add 2 GB of swap space, so a build never runs out of memory:

   ```
   sudo fallocate -l 2G /swapfile
   sudo chmod 600 /swapfile
   sudo mkswap /swapfile
   sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   ```

### 7. Get the code

1. Run, with the repository address from GitHub:

   ```
   git clone --branch feat/app-foundation <repository-address> trade-lc
   cd trade-lc
   ```

2. If the repository is private, add a read-only deploy key for this server in the repository settings on GitHub, or sign in with a personal access token when git asks.

### 8. Fill in the settings

1. Copy the example file:

   ```
   cp .env.production.example .env.production
   chmod 600 .env.production
   ```

2. Make two random values, one for the secret key and one for the database password. Run this twice and copy each result:

   ```
   openssl rand -hex 32
   ```

3. Open the file:

   ```
   nano .env.production
   ```

4. Set `APP_DOMAIN` to your web address, for example `trade.example.com`.
5. Set `DJANGO_ALLOWED_HOSTS` to the same address.
6. Set `DJANGO_CSRF_TRUSTED_ORIGINS` to the address with `https://` in front.
7. Set `DJANGO_SECRET_KEY` to the first random value.
8. Set `POSTGRES_PASSWORD` to the second random value.
9. In `DATABASE_URL`, replace `PASSWORD` with the same second random value.
10. Leave the Azure, Graph and Entra ID values empty for now. Section c explains them.
11. Save with Ctrl+O, Enter, then close with Ctrl+X.
12. Never commit `.env.production` to git. It holds the secrets.

### 9. Start the app

1. Run:

   ```
   docker compose -f docker-compose.prod.yml up -d --build
   ```

2. The first build takes about 5 to 10 minutes.
3. Check the services:

   ```
   docker compose -f docker-compose.prod.yml ps
   ```

4. All six services must show `running` (or `Up`). `web` must show `healthy` after about one minute.
5. On start, `web` updates the database tables, sets up the background timers, and copies the admin page styles. You do not run these by hand.

### 10. Choose how people sign in

- With Microsoft sign-in set up (section on Entra ID below), leave `DEMO_SIGN_IN=false`. Only users an admin added can sign in, with their work email.
- For the workshop, if Microsoft sign-in is not ready yet, set `DEMO_SIGN_IN=true` in `.env.production` and run `docker compose -f docker-compose.prod.yml up -d` again. Users then sign in with a user name and password.
- Five wrong passwords lock that user name for 15 minutes.
- `DJANGO_DEBUG` stays `false` in both cases. The Django admin pages (`/admin/`) do not exist on the server; users are managed in the app.

### 11. Create the first admin user and the workshop users

1. Create the first admin. Answer the questions (password at least 12 characters):

   ```
   docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
   ```

2. Open `https://trade.example.com` and sign in as this user.
3. Open Admin, then Users, and add each workshop user: name, work email and role (Trade, Treasury, Import/Export, Finance or Audit). The user name is the work email.
4. With `DEMO_SIGN_IN=true`, give each user a password from the server:

   ```
   docker compose -f docker-compose.prod.yml exec web python manage.py changepassword name@company.example
   ```

5. Give each person their own password.
6. Open Admin, then Settings, and fill the company settings. The address of finance is needed: the request for the go-ahead goes there. "Ask banks from the system" is on at the start: finance sends the quote requests after seeing them, and each bank needs an email address in the Bank Master. Switch it off when finance asks the banks outside the system; then the system asks the address of finance for the quote. "A second person approves the LC pack" is on at the start.

### 11b. Load the masters

The app starts empty. It uses only the suppliers, banks, commodities, ports, vessels, users and settings you give it.

You can type them in under Admin, or fill the Excel file `Emami_Questions_and_Masters.xlsx` and load it in one go:

1. Put the filled Excel file and the blank Word forms of the banks in one folder named `masters`. Copy it to the server:

   ```
   scp -i path/to/your-key.pem -r masters ubuntu@SERVER_IP:~/masters
   ```

2. Let the app user read the files:

   ```
   chmod -R a+rX ~/masters
   ```

3. Check the file first. This saves nothing and lists every problem by sheet and row:

   ```
   cd ~/trade-lc
   docker compose -f docker-compose.prod.yml run --rm -v ~/masters:/masters:ro \
     web python manage.py load_masters /masters/Emami_Questions_and_Masters.xlsx --files /masters --check
   ```

4. Run the same command without `--check` to load it. If one cell is wrong, nothing is saved. Add `--skip M7` to leave out the Users sheet until the roles in it are confirmed.
5. You can correct the Excel file and load it again. Existing records are changed, not doubled. An empty cell in the settings sheet keeps the value the app has now.
6. With `DEMO_SIGN_IN=true`, give each loaded user a password as in step 11.
7. The loader never makes a full administrator. Use `createsuperuser` for that.

### 11c. Who can give the go-ahead by email

The final quote email of finance is the go-ahead for the LC (decision D41). The app accepts it only from the email
address of an active user with the Treasury or Finance role. So two things must be right:

1. The user's email address in Admin, Users is the address this person sends from.
2. The mail domain of the company is protected with SPF, DKIM and DMARC, so that nobody outside can send in its name.
   Ask Emami's Microsoft 365 administrator to confirm this before the trade mailbox is connected.

### 12. Check the site

1. Open `https://trade.example.com`. The browser must show a lock (valid certificate) and the sign-in page.
2. Open `https://trade.example.com/api/health`. It must show `{"status": "ok"}`.
3. Run `curl -i https://trade.example.com/api/me`. Without signing in it must answer `401`.
4. Sign in with a workshop user and open a trade.
5. Check that the PDF converter runs. The answer must contain `"status":"up"`:

   ```
   docker compose -f docker-compose.prod.yml exec web python -c "import urllib.request as u; print(u.urlopen('http://gotenberg:3000/health', timeout=10).read().decode())"
   ```

6. Before the workshop, generate one LC pack on a test trade. Each bank form must have a Word file and a PDF file. If there is only Word, the pack says "The PDF is missing for" and cannot be submitted: check `GOTENBERG_URL` in `.env.production`. `LC_WORD_ONLY` is for developer machines; the server ignores it when `DJANGO_DEBUG` is false.

### 13. See the logs

1. All services, last 100 lines, then follow new lines (Ctrl+C to stop):

   ```
   docker compose -f docker-compose.prod.yml logs --tail 100 -f
   ```

2. One service only, for example the worker:

   ```
   docker compose -f docker-compose.prod.yml logs --tail 100 -f worker
   ```

3. Useful names: `web` (API errors), `worker` (mail and document jobs), `caddy` (certificate), `frontend` (page requests).

### 14. Put a mail in the local mail folder (until Graph is set)

1. Copy a saved email file (`.eml`) from the server into the inbox folder:

   ```
   docker compose -f docker-compose.prod.yml cp mail.eml web:/app/maildrop/inbox/
   ```

2. The worker reads it at the next mailbox check (every 5 minutes, or `MAILBOX_POLL_MINUTES`).

### 15. Update after a fix

1. Run:

   ```
   cd ~/trade-lc
   git pull
   docker compose -f docker-compose.prod.yml up -d --build
   ```

2. Only the changed images are rebuilt. Database changes run by themselves when `web` starts.
3. Check with `docker compose -f docker-compose.prod.yml ps` that `web` is `healthy` again.

### 16. Change a setting

1. Edit `.env.production`.
2. Recreate the services so they read it:

   ```
   docker compose -f docker-compose.prod.yml up -d --force-recreate
   ```

### 17. Back up

1. Back up the database to a file in the current folder:

   ```
   docker compose -f docker-compose.prod.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > trade-lc-$(date +%Y%m%d-%H%M).dump
   ```

2. Back up the stored documents (the `media` volume):

   ```
   docker run --rm -v trade-lc_media:/data:ro -v "$PWD":/backup alpine tar czf /backup/media-$(date +%Y%m%d-%H%M).tgz -C /data .
   ```

3. Copy both files off the server, for example to your computer:

   ```
   scp -i path/to/your-key.pem ubuntu@SERVER_IP:~/trade-lc/*.dump ubuntu@SERVER_IP:~/trade-lc/*.tgz .
   ```

4. Also take a copy of the whole server in EC2 (Actions, Image and templates, Create image) before big changes.
5. To restore a database backup, first stop the app with `docker compose -f docker-compose.prod.yml stop web worker`, then run the command below (it replaces the tables in the file), then start again with `docker compose -f docker-compose.prod.yml up -d`:

   ```
   docker compose -f docker-compose.prod.yml exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < trade-lc-YYYYMMDD-HHMM.dump
   ```

### 18. Stop and start

1. Stop everything (data is kept): `docker compose -f docker-compose.prod.yml down`
2. Start again: `docker compose -f docker-compose.prod.yml up -d`
3. Never add `-v` to `down`. It deletes the volumes, which means the database and the files.

### 19. If something does not work

1. No lock or a certificate error: check `logs caddy`. Usually the A record does not point at `SERVER_IP` yet, or port 80 is closed.
2. `web` is not `healthy`: check `logs web`. A message about `DJANGO_SECRET_KEY` means it is empty.
3. `Bad Request (400)`: the web address is not in `DJANGO_ALLOWED_HOSTS`.
4. `Forbidden (403) CSRF` when saving: `DJANGO_CSRF_TRUSTED_ORIGINS` must be `https://` plus the web address.
5. `502 Bad Gateway`: `web` is starting or stopped. Wait one minute, then check `logs web`.
6. The database does not start: check `logs db`. If you changed `POSTGRES_PASSWORD` after the first start, the old password still applies, because the database was created with it.

## c. Sign-in with Entra ID, and the outside services

Each of these is optional for the workshop. When its values are filled, the app uses the real service instead of the stand-in.
After filling values, run step 16 (recreate the services).

### Entra ID sign-in

Done by an administrator of the Microsoft 365 tenant, in the Azure portal.

1. Open Microsoft Entra ID, then App registrations, then New registration.
2. Name: for example `Trade to LC`.
3. Supported account types: Accounts in this organizational directory only.
4. Redirect URI: platform Web, address `https://trade.example.com/api/auth/oidc/callback/` (keep the slash at the end).
5. Choose Register.
6. On the Overview page, copy the Application (client) ID into `OIDC_RP_CLIENT_ID`.
7. On the same page, copy the Directory (tenant) ID into `OIDC_TENANT_ID`.
8. Open Certificates and secrets, then New client secret. Choose an expiry date and note it in your calendar.
9. Copy the secret Value (not the Secret ID) into `OIDC_RP_CLIENT_SECRET`. It is shown only once.
10. Open API permissions. Keep Microsoft Graph `User.Read` (delegated). Add `openid`, `profile` and `email` (delegated) if they are not there.
11. If the web address changes later (for example on Azure), add the new redirect address here too.

### Microsoft Graph (the shared trade mailbox)

1. Use a separate app registration (recommended) or the same one.
2. Open API permissions, then Add a permission, then Microsoft Graph, then Application permissions.
3. Add `Mail.Read` and `Mail.Send`.
4. Choose Grant admin consent.
5. Limit the app to the shared trade mailbox only. An Exchange administrator does this with an application access policy (`New-ApplicationAccessPolicy` in Exchange Online PowerShell). Without it, the app could read every mailbox in the tenant.
6. Create a client secret as in the Entra ID steps.
7. Fill all four values: `GRAPH_TENANT_ID`, `GRAPH_CLIENT_ID`, `GRAPH_CLIENT_SECRET`, `GRAPH_MAILBOX` (the shared mailbox address).
8. When all four are filled, the app stops using the local mail folder.

### Azure OpenAI

1. Create an Azure OpenAI resource in the Azure portal.
2. Deploy two models: one to sort incoming documents, one to read fields. Note each deployment name.
3. Copy the Endpoint and a Key from Keys and Endpoint.
4. Fill `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_CLASSIFY_DEPLOYMENT` and `AZURE_OPENAI_EXTRACT_DEPLOYMENT`.
5. Keep `AZURE_OPENAI_API_VERSION` as it is in the example file.

### Azure AI Document Intelligence

1. Create a Document Intelligence resource.
2. Fill `DOCINTEL_ENDPOINT` and `DOCINTEL_API_KEY` from its Keys and Endpoint page.

## d. Moving to Azure later

The same two images and the same settings run on Azure. Only some values change.

### 1. Create the Azure resources

Create these in one resource group, in one region:

1. Container Registry: stores the two images.
2. Container Apps environment (with a Log Analytics workspace for the logs).
3. Azure Database for PostgreSQL Flexible Server, version 16, with a database `trade_lc`.
4. Storage account with a private Blob container `trade-lc`.
5. Key Vault: holds every secret.

### 2. Push the two images

Run on any computer with Docker, from the repository root, after `az login`. Replace `myregistry` and the version number.

1. Sign in to the registry:

   ```
   az acr login --name myregistry
   ```

2. Build both images for Linux on Intel/AMD processors:

   ```
   docker build --platform linux/amd64 -t myregistry.azurecr.io/trade-lc-backend:1.0.0 backend
   docker build --platform linux/amd64 --build-context deploy=infra/deploy -t myregistry.azurecr.io/trade-lc-frontend:1.0.0 frontend
   ```

3. Push them:

   ```
   docker push myregistry.azurecr.io/trade-lc-backend:1.0.0
   docker push myregistry.azurecr.io/trade-lc-frontend:1.0.0
   ```

### 3. Put the secrets in Key Vault

1. Add one Key Vault secret for each of: `DJANGO_SECRET_KEY`, `DATABASE_URL`, `AZURE_STORAGE_CONNECTION_STRING`, `OIDC_RP_CLIENT_SECRET`, `GRAPH_CLIENT_SECRET`, `AZURE_OPENAI_API_KEY`, `DOCINTEL_API_KEY`.
2. Turn on a managed identity for each container app (Identity page).
3. Give that identity the Key Vault Secrets User role on the Key Vault.
4. In each container app, add the secrets as Key Vault references, then set each environment variable to "Reference a secret".
5. Set the other settings (not secret) as plain environment variables, with the same names as in `.env.production`.

### 4. Settings that change on Azure

1. `DATABASE_URL`: `postgres://USER:PASSWORD@myserver.postgres.database.azure.com:5432/trade_lc?sslmode=require`. The app always uses TLS for a database on another machine, and Flexible Server requires it.
2. `AZURE_STORAGE_CONNECTION_STRING`: from the storage account, Access keys page. This must be set on Azure, because the containers do not share a disk.
3. `GRAPH_*`: must be set on Azure, for the same reason (the local mail folder is not shared).
4. `GOTENBERG_URL`: `http://gotenberg` (see step 5).
5. `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`: the new web address.
6. Not used on Azure: `APP_DOMAIN` and the `POSTGRES_*` values (they are only for the Caddy and db containers on the single server).

### 5. Create the container apps

1. App `trade-lc` (screens and API together):
   1. Container `web`: the backend image, with its default start command. Port 8000.
   2. Container `frontend`: the frontend image. Set `BACKEND_URL=http://127.0.0.1:8000`, because both containers in one app share one network address.
   3. Add an EmptyDir volume `static`. Mount it at `/app/staticfiles` in `web` and at `/srv/static` in `frontend`. `web` fills it on every start.
   4. Ingress: external, target port 80 (the frontend container).
   5. Scale: 1 to 1 replica to start with.
   6. Add your web address under Custom domains, with a free managed certificate. Container Apps gives the HTTPS, so Caddy is not used.
   7. Health probes: HTTP `GET /` on port 80 for `frontend`, and a TCP probe on port 8000 for `web`. (An HTTP probe straight to `web` would be refused, because the probe does not use your web address.)
2. App `trade-lc-worker`:
   1. The backend image, with the command `python manage.py qcluster`.
   2. No ingress.
   3. Scale: exactly 1 replica.
3. App `gotenberg`:
   1. Image `gotenberg/gotenberg:8`.
   2. Ingress: internal only, target port 3000, with insecure (HTTP) connections allowed.
   3. The other apps reach it at `http://gotenberg`.
4. Why `web` and `frontend` share one app: the screens and the API stay on one address with no extra settings, and the admin styles need no shared disk.
5. Another way for the screens is Azure Static Web Apps. It is not used here, because the screens image also passes `/api/` to the backend, and that would need a second address and extra settings.

### 6. Move the data from the AWS server

Do this before the Azure apps start for the first time, so they start on the copied data.

1. On the AWS server, stop the app so no data changes: `docker compose -f docker-compose.prod.yml stop web worker`.
2. Make the database backup and the files backup as in section b, step 17.
3. Restore the database into the empty Azure database, from a computer that the PostgreSQL firewall allows:

   ```
   PGSSLMODE=require pg_restore --no-owner --no-privileges -h myserver.postgres.database.azure.com -U USER -d trade_lc trade-lc-YYYYMMDD-HHMM.dump
   ```

4. Unpack the files backup and upload it to Blob Storage. The file names stay the same:

   ```
   mkdir media && tar xzf media-YYYYMMDD-HHMM.tgz -C media
   az storage blob upload-batch --destination trade-lc --source media --connection-string "<connection string>"
   ```

5. Start the Azure apps. `web` adds any newer database changes on start.
6. Sign in on the Azure address and open a trade and one of its documents to check.

### 7. Switch over

1. Point your web address to the Azure app (Custom domains page shows the DNS records to add).
2. Add the new redirect address to the Entra ID app registration if the web address changed.
3. Keep the AWS server for a few days, then take a last backup and delete it.

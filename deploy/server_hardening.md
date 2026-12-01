# Server hardening (do this first)

Owner: Member 1 (Naqi). For a new Ubuntu 24.04 VPS, before installing IdeaScope.
Commands run as root on the first login, unless they start with `sudo`.

## 1. Updates and a normal user

```bash
apt update && apt upgrade -y
adduser ideascope                 # choose a strong password
usermod -aG sudo ideascope
```

## 2. SSH key login (no passwords)

On the laptop (WSL), if there is no key yet:

```bash
ssh-keygen -t ed25519 -C "ideascope-server"
ssh-copy-id ideascope@203.0.113.10
ssh ideascope@203.0.113.10        # must work without the account password
```

Then on the server switch off root and password logins:

```bash
sudo nano /etc/ssh/sshd_config.d/99-ideascope.conf
```

```
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
```

```bash
sudo systemctl restart ssh
```

Keep the current session open and test a new `ssh ideascope@...` login in a second window
before closing it, so a mistake cannot lock you out.

## 3. Firewall

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 443/udp           # HTTP/3
sudo ufw enable
sudo ufw status
```

Docker writes its own firewall rules, and a port published in a compose file is reachable even
if ufw does not allow it. That is why `docker-compose.prod.yml` publishes only the web ports:
never add `ports:` to `db` or `api` on the server.

## 4. Automatic security updates and login protection

```bash
sudo apt install -y unattended-upgrades fail2ban
sudo dpkg-reconfigure -plow unattended-upgrades   # answer Yes
sudo systemctl enable --now fail2ban              # blocks repeated failed SSH logins
```

## 5. Secrets

- `.env` only on the server, with `chmod 600 .env`.
- A separate Claude API key for the server, with a monthly spend limit in the Console.
- Change the main admin's password after the first login.
- If a secret was ever pasted in a chat or committed, rotate it (new key, new password).

## 6. Checks

```bash
sudo ufw status                    # only 22, 80, 443 open
ss -tlnp                           # nothing listening on 5432 or 8000 to the outside
sudo fail2ban-client status sshd
```

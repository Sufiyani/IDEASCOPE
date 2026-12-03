# Server hardening (do this first)

Owner: Member 1 (Naqi). For a new Ubuntu 24.04 VPS, before installing IdeaScope.
Commands run as root on the first login, unless they start with `sudo`.

## 1. SSH key on the laptop, then onto the server

On the laptop (WSL), once:

```bash
ssh-keygen -t ed25519 -C "ideascope-server"          # private key stays on the laptop
ssh-copy-id -i ~/.ssh/id_ed25519.pub root@203.0.113.10  # asks for the root password one last time
```

Check the host key fingerprint shown on the first connection before answering `yes`.

## 2. Updates and a normal user

```bash
apt update && apt upgrade -y
apt install -y ufw fail2ban unattended-upgrades curl git
hostnamectl set-hostname ideascope
adduser --disabled-password --gecos "IdeaScope" ideascope   # no password: key login only
usermod -aG sudo ideascope
echo "ideascope ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/90-ideascope
chmod 440 /etc/sudoers.d/90-ideascope && visudo -cf /etc/sudoers.d/90-ideascope
install -d -m 700 -o ideascope -g ideascope /home/ideascope/.ssh
install -m 600 -o ideascope -g ideascope /root/.ssh/authorized_keys /home/ideascope/.ssh/
```

The user has no password, so `sudo` does not ask for one; the only way in is the SSH key.
Test from the laptop: `ssh ideascope@203.0.113.10` must work before going on.

Switch off root and password logins. **Name the file `01-…`:** Contabo's
`50-cloud-init.conf` sets `PasswordAuthentication yes`, and SSH uses the first value it
reads, so a file sorted after it (for example `99-…`) would have no effect.

```bash
sudo tee /etc/ssh/sshd_config.d/01-ideascope.conf <<'CONF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
X11Forwarding no
CONF
sudo sshd -t && sudo sshd -T | grep -E "^(passwordauthentication|permitrootlogin) "   # both "no"
sudo systemctl reload ssh
```

Keep the current session open and test a new `ssh ideascope@...` login in a second window
before closing it, so a mistake cannot lock you out. A root login must now be refused.

Laptop shortcut (`~/.ssh/config`), then `ssh ideascope` is enough:

```
Host ideascope
    HostName 203.0.113.10
    User ideascope
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
```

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
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' \
  | sudo tee /etc/apt/apt.conf.d/20auto-upgrades
printf '[sshd]\nenabled = true\nmaxretry = 5\nbantime = 1h\n' | sudo tee /etc/fail2ban/jail.d/ideascope.local
sudo systemctl enable --now fail2ban && sudo systemctl restart fail2ban   # blocks repeated failed logins
[ -f /var/run/reboot-required ] && sudo systemctl reboot                  # after a kernel update
```

Docker is installed next, as in [README_DEPLOY.md](README_DEPLOY.md) step 2.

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

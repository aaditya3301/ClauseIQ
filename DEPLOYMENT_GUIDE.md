# ClauseIQ on one EC2 instance

This configuration is for a private demo. A systemd service listens only on the VM's loopback interface. It starts on boot and restarts after a crash. Closing the SSH connection closes your tunnel while leaving the service running.

## 1. Prepare the instance

Launch Ubuntu Server 24.04 LTS x86_64 with an SSH key pair, a reachable public IPv4 address and outbound internet for package installation. A reasonable starting point for light use is t3.small with 16 GiB of disk. Choose a region near the audience. No GPU, AWS access keys on the server or instance role is required. Review compute, disk, traffic and IPv4 costs before launch.

Allow inbound TCP 22 only from your current IP /32. Leave port 8001 closed. Require IMDSv2. Keep your private key on your computer. See [AWS SSH instructions](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-linux-inst-ssh.html).

## 2. Connect from your laptop

In PowerShell or a terminal, replace the key path and PUBLIC_IP below. Verify the instance fingerprint before accepting it.

```sh
ssh -i "clauseiq.pem" -o ExitOnForwardFailure=yes -L 127.0.0.1:8001:127.0.0.1:8001 ubuntu@PUBLIC_IP
```

Run on the VM

```bash
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/aaditya3301/ClauseIQ.git
cd ClauseIQ
sudo bash deploy/install.sh
curl -fsS http://127.0.0.1:8001/health
sudo grep '^API_TOKEN=' /etc/clauseiq.env
```

Read the token privately before screen sharing. Copy only the value after the equals sign. Keep the SSH session open and visit http://127.0.0.1:8001 on the laptop. Use the same SSH command to reconnect later.

## 3. Optional AI mode

Run `sudoedit /etc/clauseiq.env`. Preserve API_TOKEN and add GEMINI_API_KEY as a separate KEY=value line. Optionally set GEMINI_MODEL (default gemini-3.1-flash-lite). Use a Vertex AI express key with access to the configured model. For the alternative Gemini Developer API set GEMINI_PROVIDER=developer and enable gemini-embedding-2 as well. Do not put provider credentials in the browser or in Git.

```bash
sudo systemctl restart clauseiq
curl -fsS http://127.0.0.1:8001/health
```

Confirm mode is ai and submit a short non-sensitive sample to check live generation. A 502 may indicate a network, model, key or quota problem. Remove GEMINI_API_KEY and restart to return to local search.

## 4. Operate

```bash
sudo systemctl status clauseiq --no-pager
sudo journalctl -u clauseiq -n 50 --no-pager
# Upgrade from the checkout after reviewing changes
git pull --ff-only
sudo bash deploy/install.sh
```

The installer builds a new environment, tests it and preserves the secrets file. If the new service fails readiness, the installer attempts to restore the previous code. For manual code rollback after a successful upgrade run

```bash
test -d /opt/clauseiq/previous && sudo ln -sfn "$(readlink /opt/clauseiq/previous)" /opt/clauseiq/current && sudo systemctl restart clauseiq
```

Keep the prior unit file if changing systemd settings. Review older release folders periodically to manage disk space. Rotate credentials with sudoedit and restart the service. Stop or terminate unused instances and review remaining storage and IP resources.

This is a single-user setup. Before public exposure, add HTTPS, per-user access, rate and spending limits, isolated document processing and egress controls. Leave document downloads disabled unless you control the allowed servers. Disable request URL logging on proxies because upload URLs include the question and filename.

## Lightsail with HTTPS

For a dedicated Ubuntu 24.04 VM with a public IPv4 address, allow TCP 80 for certificate challenges and 443 for HTTPS. Restrict SSH to Lightsail browser access. After installing the service, run `sudo bash deploy/lightsail.sh` on the fresh VM. This replaces the default nginx site. It obtains a short-lived IP certificate, schedules renewal twice daily and exposes only the UI, documentation, health and rate-limited upload route. URL retrieval stays private. This setup assumes a stable IP. After an IP change, reissue the certificate for the new IP before sharing the address.

Open the Lightsail browser terminal privately. Read the generated app token with `sudo grep '^API_TOKEN=' /etc/clauseiq.env` and enter its value in the HTTPS page. Never use the Gemini key as an access token. Use sudoedit as described above for the server-side Gemini key. Check `sudo cloud-init status --long` and `sudo systemctl status clauseiq nginx` if startup fails.

### Reproduce the Mumbai stack

The [CloudFormation template](deploy/lightsail.json) creates one dual-stack Lightsail Ubuntu server on the 1 GB micro_3_1 plan in ap-south-1b. Its boot script checks out a pinned commit. Change that revision deliberately for future installs. Use the template only for a fresh stack. Creating an instance incurs charges. The AWS account must have permission to use Lightsail in Mumbai.

```bash
aws cloudformation create-stack --stack-name ClauseIQ --region ap-south-1 --template-body file://deploy/lightsail.json
aws cloudformation wait stack-create-complete --stack-name ClauseIQ --region ap-south-1
aws cloudformation describe-stacks --stack-name ClauseIQ --region ap-south-1 --query 'Stacks[0].Outputs'
```

The stack output gives the public IPv4 address. A completed stack confirms infrastructure only. Allow startup to finish and check https://PUBLIC_IP/health with normal certificate verification. If startup fails, use the Lightsail browser terminal and review /var/log/cloud-init-output.log privately. Do not enter any credentials into an HTTP page or a page with a certificate warning.

Stopping and starting the instance may change its public IP. Stack deletion removes the instance, including its local configuration and data. Save any required data securely first.

### Optional DuckDNS hostname

Use a hostname in your own DuckDNS account. Update only that record to the VM's current public IPv4 address. Remove any stale IPv6 address on that same record. Verify DNS before requesting a certificate. On the dedicated server, from the checked-out source, run the following with your own hostname in place of the example.

```bash
sudo bash deploy/lightsail.sh example.duckdns.org
curl -fsS https://example.duckdns.org/health
```

The script requests a domain certificate via HTTP validation, leaves the validation route available on port 80, redirects other HTTP requests to HTTPS and schedules certificate renewal. No DuckDNS token is needed on the server. If the address changes, update the record before using the service again. Remove the DNS record before releasing the instance address.

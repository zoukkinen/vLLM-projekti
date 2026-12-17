# Enable software updates in the dashboard

The host updater installs compatible GPU Studio launcher releases from `zoukkinen/vLLM-projekti`. It runs independently of the dashboard on the Ubuntu Docker host. It uses the installation's existing port, credentials, Docker project, and volumes.

## Set up the first version

1. Install a GitHub CLI version that supports `gh release verify` and `gh release verify-asset`. Make a GitHub credential available to the service on the host. Use root's GitHub CLI login or a root-owned, mode-0600 `/etc/gpu-studio-updater.env` containing a `GH_TOKEN` entry. Keep this credential separate from the dashboard's `.env`. [GitHub release verification](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)
2. Verify and deploy a versioned GPU Studio package that includes the updater. For an existing installation, stop the active environment and follow the [manual upgrade procedure](operations.md#persistent-data-and-upgrades). Include the package's `release.json` in the installed source directory before rebuilding the launcher. Keep the existing `.env` and any customized model catalog.
3. Ensure the dashboard is running and that any model services are stopped. Enable the service from the installed project directory:

   ```bash
   cd /opt/gpu-starter
   sudo python3 scripts/update_host.py install --root /opt/gpu-starter --channel alpha
   ```

   For the CPU profile use `--root /opt/gpu-starter-cpu --cpu`. Use `--channel stable` with a stable installation if only stable releases should be offered.
4. Sign in, open **Software updates**, and select **Check for updates**. The first compatible update must be a newer immutable GitHub release with a verified release manifest and source archive.

## Install an update

Stop the active model in the dashboard and wait for any storage operation to finish. Check for an update, read the release notes, and confirm the version. The updater prepares the new image before replacing the launcher. The page reconnects at the same address during the switch. Start your preferred model after the update completes.

The updater preserves site settings and mounted data, leaves model and engine images in place, and retains the previous launcher image for automatic rollback. Keep the installation's files and Docker configuration fixed while the update runs. If a candidate requires changes to Compose, the storage format, or the host updater, use a manual release upgrade.

Release sources and versioned launcher images accumulate on the host. Include them in periodic disk maintenance and retain the current and previous launcher images recorded in the updater journal.

## Inspect or recover an update

The update job ID shown in the dashboard also appears in the host service log:

```bash
sudo systemctl status gpu-studio-updater.service
sudo journalctl -u gpu-studio-updater.service -n 100 --no-pager
```

If recovery failed, inspect the log and correct the cause before restarting the host service. Restarting it reconciles the recorded operation and retries recovery when applicable:

```bash
sudo systemctl restart gpu-studio-updater.service
```

For read-only Compose diagnostics on a managed GPU installation, include the host updater's image override:

```bash
cd /opt/gpu-starter
sudo docker compose -f compose.yaml -f /var/lib/gpu-studio-updater/compose.json ps
```

For the CPU profile use `compose.cpu.yaml` in its installation directory.

## Switch to a manual upgrade

Finish any active update or recover it first. During a maintenance window, stop the model and disable the host updater with `sudo systemctl disable --now gpu-studio-updater.service`. Back up the journal and unit by moving `/var/lib/gpu-studio-updater` and `/etc/systemd/system/gpu-studio-updater.service` to unique backup paths, then run `sudo systemctl daemon-reload`.

Apply the [manual upgrade procedure](operations.md#persistent-data-and-upgrades) with the normal Compose file and the new versioned source files. Keep `.env`, the catalog, and named volumes in place. Once the new launcher is running, repeat the host updater setup if you want to resume dashboard updates.

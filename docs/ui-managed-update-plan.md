# Update GPU Studio from the dashboard

## Proposed first version

Add a **Software updates** section to the authenticated dashboard. Show the installed version, the newest compatible GitHub release, its release notes, and the result of the last update. A signed-in administrator confirms the version before installation. The page reports download, verification, preparation, restart, and recovery. After a temporary connection loss it reconnects to the same address and retrieves the saved update status.

The first version updates the launcher application and its UI on an existing Ubuntu installation. Ubuntu, Docker, NVIDIA drivers, engine images, and the host updater follow the existing maintenance procedure. A release that requires changes to those components or to the host configuration uses the documented manual upgrade path. Existing installations need a one-time host setup for the updater. Subsequent compatible releases can be applied from the dashboard.

## Host updater and dashboard

- Install a root-owned systemd service on the Ubuntu host. It runs independently of the launcher so it can finish an update or roll back after the launcher container exits. Start with one service per installation and an explicitly configured install path, Compose project, release repository, and release channel.
- Connect the launcher to the service over a local Unix socket with restricted filesystem permissions. The dashboard routes require the admin session, and the update request also requires CSRF validation. The updater accepts a release tag and an operation to check, request, or read status. Installation paths, arguments, executable names, and download locations come from the host configuration and verified release metadata.
- Store the operation ID, target version, previous version and image ID, phase, timestamps, and a concise result in a root-owned directory outside the release directories. The dashboard receives structured status through the socket and renders it in the selected language. Guests receive no update details. The operator can inspect the host service log if the dashboard is unavailable.
- Reuse the launcher's operation guard when submitting an update. Reserve maintenance mode before passing the request to the updater, then record it durably before acknowledging. While an update is active, gate model and storage mutations on the maintenance state, including after a launcher restart. The host updater takes its own per-installation lock and checks again immediately before cutover that all managed model containers are stopped. Repeated submissions return the existing job or a conflict.

## Release and compatibility checks

- Read version metadata from the fixed GitHub repository. The administrator sees the installed version and the proposed version. Compare versions using prerelease-aware ordering. The existing alpha series needs an explicitly configured prerelease channel.
- Publish `gpu-starter.tar.gz` and a small compatibility manifest as uploaded release assets. The manifest identifies the version, commit, launcher runtime compatibility, and minimum updater version. Give the dashboard a machine-readable version and commit from the same package build.
- Use GitHub immutable releases with release attestations. Verify the uploaded archive and manifest against the configured repository and tag before trusting either. Keep SHA-256 for download integrity and the existing installer workflow. Releases without verifiable assets or compatible metadata remain available for manual installation. Validate that the project's publishing workflow can produce and verify these assets before making installation available in the dashboard. [GitHub release verification](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)
- Check disk space for the staged archive, new image, and retained previous image. Apply download size and time limits. Validate archive member paths and types before extraction, and stage the release outside the active installation. The updater rebuilds only the launcher using the verified release and a versioned image tag.
- Keep the installation's `.env`, Compose project name, port, network, named volumes, and custom model catalog. Compare release-managed files to the recorded baseline and stop if a conflicting local change needs operator attention. Keep site configuration outside versioned release directories. Test the default catalog update and locally customized catalog as separate cases.

## Cutover and recovery

1. Require the operator to stop the active environment and wait for any download or storage operation to finish. The current launcher calls `reconcile()` at startup, which stops managed GPU environments. The launcher also serves the model proxy, so replacing it interrupts connections through that proxy.
2. Before replacing the launcher, record the exact previous image, the previous release directory and Compose configuration, and the expected new version. Keep the existing URL and session settings. Recreate only the launcher service. [Docker Compose service deployment](https://docs.docker.com/compose/how-tos/production/#deploying-changes)
3. Wait for the Compose health check, then query the new launcher locally. Require the expected version, commit, and runtime mode. Check that the dashboard and its scripts are served before marking the update complete. The administrator can then start a model from the dashboard.
4. If preparation fails, record the failure and release maintenance mode with the existing launcher still serving. If cutover or verification fails, recreate the previous launcher from its retained image and configuration, and verify recovery before clearing maintenance mode. If recovery fails, publish the phase and the operation ID for host-side troubleshooting.
5. After a power loss or updater restart, read the saved operation and inspect the deployed container. Reconcile it with the recorded version and finish verification or rollback. Retain the previous verified release and image. Only allow releases with compatible state formats in the first version so the previous launcher can reopen existing data.

## Implementation and verification

1. Add release metadata, release verification, and the read-only version check. Build and verify a release in CI and confirm the launcher reports the expected version and commit.
2. Implement the host updater and status journal. Test offline GitHub, invalid or unsigned assets, conflicting local changes, low disk space, a busy model, repeated requests, and a process interruption before and after cutover.
3. Connect the localized dashboard controls. In a disposable Ubuntu VM using the CPU test profile, update from an older verified package and check that the browser reconnects and reads the saved result. Force a failed startup and check rollback, login, and persistence of configuration, volumes, and browser language.
4. Test a compatible update and rollback on a GPU installation during a maintenance window. Check that cached models, model catalog, API credentials, and stored ComfyUI data survive. Start a cached model and make an authenticated API request.

## Decisions for review

- Accept a short dashboard interruption and require the operator to stop the active model before updating. Keep model restart under operator control in the first version.
- Use the existing GitHub Releases repository as the source, with the prerelease channel configured for the current alpha installation.
- Limit the first version to compatible launcher releases and one-step automatic rollback. Keep the existing manual upgrade procedure for the initial bootstrap and host or engine changes.

# Publish a GitHub release

The source is public in [zoukkinen/vLLM-projekti](https://github.com/zoukkinen/vLLM-projekti). Publish the version referenced by the installer together with the matching source.

## Package and publish

Run these commands from a clean Git checkout after pushing the release commit to GitHub:

```bash
version=v0.1.0-alpha.7
repo=zoukkinen/vLLM-projekti
bash scripts/package.sh "$repo" "$version"
(cd dist && sha256sum --check gpu-starter.tar.gz.sha256)
stage=$(mktemp -d)
tar -xzf dist/gpu-starter.tar.gz -C "$stage"
python3 scripts/check_release.py "$stage"

gh release create "$version" --repo "$repo" --target "$(git rev-parse HEAD)" \
  --prerelease --title "GPU Studio $version" --notes-file docs/release-notes.md \
  dist/install.sh dist/gpu-starter.tar.gz dist/gpu-starter.tar.gz.sha256
```

If GitHub CLI asks you to sign in, run `gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web`.

After publication, check that all three assets can be downloaded, that the archive's SHA-256 checksum matches, and that `bash install.sh --help` shows the GPU default and `--from-cpu-test` option. On the target server, check `/healthz` and run the [first GPU model check](validation.md).

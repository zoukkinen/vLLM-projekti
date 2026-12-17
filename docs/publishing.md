# Publish a GitHub release

The source is public in [zoukkinen/vLLM-projekti](https://github.com/zoukkinen/vLLM-projekti). Publish the version referenced by the installer together with the matching source.

## Package and publish

Run these commands from a clean Git checkout after pushing the release commit to GitHub. Set `version` to the tag you intend to publish.

```bash
version=v0.1.0-alpha.8
repo=zoukkinen/vLLM-projekti
bash scripts/package.sh "$repo" "$version"
(cd dist && sha256sum --check gpu-starter.tar.gz.sha256)
stage=$(mktemp -d)
tar -xzf dist/gpu-starter.tar.gz -C "$stage"
python3 scripts/check_release.py "$stage"

cmp "$stage/release.json" dist/gpu-starter-release.json

gh release create "$version" --repo "$repo" --target "$(git rev-parse HEAD)" \
  --draft --prerelease --title "GPU Studio $version" --notes-file docs/release-notes.md \
  dist/install.sh dist/gpu-starter.tar.gz dist/gpu-starter.tar.gz.sha256 \
  dist/gpu-starter-release.json
gh release edit "$version" --repo "$repo" --draft=false
gh release verify "$version" --repo "$repo"
gh release verify-asset "$version" dist/gpu-starter-release.json --repo "$repo"
gh release verify-asset "$version" dist/gpu-starter.tar.gz --repo "$repo"
```

If GitHub CLI asks you to sign in, run `gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web`.

Enable [immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) in the repository before publishing releases for the dashboard updater. Upload all four assets before publishing the draft. The manifest inside the archive and the separately uploaded manifest must come from the same package build. Keep the compatibility schema unchanged only when the previous launcher can reopen the updated state.

After publication, check that all four assets can be downloaded, that the archive's SHA-256 checksum matches, and that `bash install.sh --help` shows the GPU default and `--from-cpu-test` option. On the target server, check `/healthz` and run the [first GPU model check](validation.md).

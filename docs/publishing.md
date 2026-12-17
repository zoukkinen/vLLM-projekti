# GitHub Releases -julkaisun tekeminen

Julkinen lähdekoodi on [zoukkinen/vLLM-projekti-repositoriossa](https://github.com/zoukkinen/vLLM-projekti). Julkaise lähdekoodin kanssa sama versio, johon asennin osoittaa.

## Pakettien muodostus ja julkaisu

Suorita julkaistavasta puhtaasta Git-tarkistuksesta sen jälkeen, kun sama commit on GitHubissa:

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

Jos GitHub CLI pyytää kirjautumaan, käytä komentoa `gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web`.

Tarkista julkaisun jälkeen, että kaikki kolme liitettä ovat ladattavissa, arkiston SHA-256 täsmää ja `bash install.sh --help` näyttää GPU-oletusasennuksen ja valinnan `--from-cpu-test`. Tarkista kohdepalvelimella `/healthz` ja [ensimmäinen GPU-malliajo](validation.md).

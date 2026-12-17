# GitHub Releases -julkaisun tekeminen

Lähdekoodi on julkaistu henkilökohtaisen tilin julkiseen [zoukkinen/vLLM-projekti-repositorioon](https://github.com/zoukkinen/vLLM-projekti). Erillistä Releases-julkaisua ei ollut vielä 17.12.2026 tehdyssä tarkistuksessa. Käyttäjän nykyinen asennustapa on [Git-klooni ja paikallinen asennin](../README.md#asennus-githubista).

Ensimmäisen Releases-version tunnisteeksi on valmisteltu `v0.1.0-alpha.1`, koska oikeat VM- ja GPU-ajot ovat vielä varmistamatta. Julkaisun rajaukset ovat [julkaisutekstissä](release-notes.md).

## Releases-julkaisu nykyiseen repositoryyn

Varmista ennen pakkaamista, että paikallinen lähdekoodi on sama kuin GitHubin `main`-haarassa. Aja projektihakemistossa:

```bash
gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web
bash scripts/package.sh zoukkinen/vLLM-projekti v0.1.0-alpha.1
(cd dist && sha256sum --check gpu-starter.tar.gz.sha256)
gh release create v0.1.0-alpha.1 \
  --repo zoukkinen/vLLM-projekti --target main --prerelease \
  --title "GPU Studio v0.1.0-alpha.1" \
  --notes-file docs/release-notes.md \
  dist/install.sh dist/gpu-starter.tar.gz dist/gpu-starter.tar.gz.sha256
```

Kirjautumiskomennon voi ohittaa, jos `gh` on jo kirjautunut oikeilla oikeuksilla. `scripts/publish.sh` ei sovellu tähän, koska se luo uuden repositorion ja keskeyttää olemassa olevan kohdalla.

## Jos haluat muodostaa vain tiedostot

```bash
bash scripts/package.sh zoukkinen/vLLM-projekti v0.1.0-alpha.1
cd dist
sha256sum --check gpu-starter.tar.gz.sha256
```

Julkaisutiedostot ovat `dist/`-hakemistossa. Repositorion lähdekoodiksi käytetään arkiston sisältöä, ei koko paikallista kansiota salaisine asetuksineen. Julkaisuteksti on [docs/release-notes.md](release-notes.md).

## Julkaisun jälkeen

Tarkista, että repository on julkinen, esijulkaisu löytyy Releases-sivulta ja kaikki kolme liitetiedostoa latautuvat. Kokeile ladattua `install.sh --cpu-test`-asenninta puhtaassa Ubuntu-VM:ssä. Oikeat NVIDIA-ajot ja teksti → kuva → 3D → Blender -ketju ovat edelleen erillisiä jatkovaiheita.

## Jos vienti onnistui mutta Releases-julkaisu keskeytyi

Julkaisuskriptin uusinta pysähtyy olemassa olevaan repositoryyn. Säilytä lähdekoodirepo ja alkuperäiset `dist/`-tiedostot. Tarkista julkaisun tila:

```bash
gh release view v0.1.0-alpha.1 --repo zoukkinen/vLLM-projekti
```

Jos julkaisua ei ole vielä olemassa, jatka projektihakemistosta:

```bash
gh release create v0.1.0-alpha.1 \
  --repo zoukkinen/vLLM-projekti --target main --prerelease \
  --title "GPU Studio v0.1.0-alpha.1" \
  --notes-file docs/release-notes.md \
  dist/install.sh dist/gpu-starter.tar.gz dist/gpu-starter.tar.gz.sha256
```

Jos GitHubiin syntyi jo julkaisuluonnos, täydennä sen puuttuvat liitetiedostot Releases-näkymässä ja julkaise sama luonnos. Älä tee toista samannimistä julkaisua.

# Ensimmäisen GitHub-julkaisun tekeminen

Kohde on henkilökohtaisen tilin julkinen `zoukkinen/vLLM-projekti`. Ensimmäinen versio on `v0.1.0-alpha.1`, koska oikeat VM- ja GPU-ajot ovat vielä varmistamatta. Julkaisu sisältää testausohjeet ja rajaukset.

## Julkaisu omasta terminaalista

Tarvitset Gitin, GitHub CLI:n (`gh`) ja Python 3:n. Projektihakemistossa:

```bash
gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web
bash scripts/publish.sh zoukkinen/vLLM-projekti
```

Jos CLI on jo kirjautunut oikealle tilille ja tarvittavat oikeudet ovat käytössä, jälkimmäinen komento riittää. Kirjautumistunnuksia ei tarvitse lähettää keskusteluun.

Julkaisuskripti:

1. Varmistaa GitHub-yhteyden ja sen, että kohde kuuluu kirjautuneelle henkilökohtaiselle tilille.
2. Keskeyttää, jos samanniminen repository on jo olemassa; se ei ylikirjoita vanhaa sisältöä.
3. Muodostaa lähdepaketin ja SHA-256:n sekä tarkistaa julkaisun tiedostot. Paikallinen `.env`, välimuistit, mallipainot ja riippuvuuskansiot eivät kuulu pakettiin.
4. Tekee `main`-haaran ensimmäisen commitin tilapäisessä Git-hakemistossa. Projektin nykyiseen `.git`:iin ei kirjoiteta.
5. Luo julkisen repositorion ja vie lähdekoodin GitHubiin.
6. Tekee alpha-esijulkaisun, johon liitetään `install.sh`, `gpu-starter.tar.gz` ja `gpu-starter.tar.gz.sha256`.

`dist/install.sh` sisältää tämän version latausosoitteen ja lähdepaketin SHA-256:n. GitHub Actions käynnistyy lähdekoodin viennistä; tarkista `test`- ja `browser`-työt julkaisun jälkeen.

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

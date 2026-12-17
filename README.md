# GPU Studio — vLLM-projekti

**Lähdekoodin versio v0.1.0-alpha.6.** vLLM:n kielimalli ja Omnin sekä ComfyUI:n kuvagenerointi on varmennettu ensimmäisellä Ubuntu GPU -palvelimella.

Ubuntu GPU -palvelimen aloituspaketti, jossa **vLLM, vLLM-Omni ja ComfyUI** ovat yhden hallintanäkymän takana. Käynnistä ympäristö, valitse malli ja ota API käyttöön. Uuden ympäristön käynnistys pysäyttää edellisen.

Tavoitteena on testata tekoälyn mahdollisuuksia ja myöhemmin toteuttaa **teksti → kuva → 3D → Blender**. Tämä versio asentaa kolme ajoympäristöä ja mallien hallinnan; TRELLIS.2 ja Blender-agentti ovat erillisiä jatkovaiheita.

## Mitä paketti tekee?

- Yksi `install.sh` asentaa Dockerin, Compose-liitännäisen ja NVIDIA Container Toolkitin, rakentaa ComfyUI:n ja luo kolme pysäytettyä GPU-ympäristöä.
- Suomenkielinen selainhallinta avautuu oletuksena osoitteessa `http://PALVELIMEN-IP:80`. Salasana ja asetukset ovat yhdessä `.env`-tiedostossa.
- Mallit ladataan Hugging Facesta vasta valittaessa. Mallitiedostot ja ComfyUI:n tuotokset säilyvät Docker-volumeissa.
- Levytilanäkymä näyttää tallennetut mallit ja keskeneräiset lataukset. Käynnistys tarkistaa uuden mallin tilantarpeen etukäteen. Mallit voi poistaa hallinnasta, ja vanhimpien käyttämättömien mallien automaattisen poiston voi ottaa käyttöön erikseen.
- Hallinta näyttää latauksen, käynnistyksen, virheet ja käyttövalmiuden sekä ympäristökohtaiset API-avaimet ja valmiit `curl`-esimerkit.
- ComfyUI avautuu samasta hallinnasta; sen HTTP- ja WebSocket-liikenne kulkee kirjautumisen läpi.

## Palvelimen vaatimukset

- Erillinen **Ubuntu Server 22.04, 24.04 tai 26.04 LTS / x86_64** -testipalvelin.
- NVIDIA-profiilissa GPU ja toimiva, konttien CUDA-versiolle sopiva ajuri. `nvidia-smi` toimii ennen asennusta. Asennin ei asenna GPU-ajuria.
- Root-/sudo-oikeudet, internetyhteys ja riittävä levytila Docker-imageille, mallipainoille ja latausvälimuistille. Suurilla malleilla varaa satoja gigatavuja; ComfyUI-mallista voi tulla myös erillinen kopio.
- Mallin edellyttämä GPU- ja keskusmuisti. Ensimmäiset GPU-testit ajettiin RTX PRO 6000 Blackwell 96 GB -kortilla.

## Asennus GitHubista

Aja Ubuntu-palvelimella tai Ubuntu-virtuaalikoneessa:

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates
git clone https://github.com/zoukkinen/vLLM-projekti.git
cd vLLM-projekti
```

NVIDIA GPU -asennus on oletus. Asennin asentaa muut tarvitsemansa työkalut itse. Jos lähdekoodi on jo koneella, siirry sen hakemistoon ja päivitä se komennolla `git pull --ff-only`.

### Ubuntu-palvelin NVIDIA-GPU:lla

Varmista ensin, että `nvidia-smi` toimii. Asennin käyttää palvelimella olevaa GPU-ajuria.

```bash
nvidia-smi
sudo bash install.sh
```

Asennuspolku on `/opt/gpu-starter`. Avaa hallinta ja katso sen salasana palvelimella komennolla `sudo nano /opt/gpu-starter/.env`.

Jos palvelimella on ennestään asennettu CPU-esikatselu, käytä komentoa `sudo bash install.sh --from-cpu-test`. Päivitys käyttää nykyisiä tunnuksia ja porttiasetuksia. Ohje ja palautuskomennot löytyvät [ylläpito-ohjeesta](docs/operations.md#päivitys-cpu-esikatselusta-nvidia-gpu-tilaan).

Asennin voi käynnistää Dockerin uudelleen, jos NVIDIA-runtime pitää ottaa käyttöön. Molemmissa asennustavoissa hallinnan oletusportti on 80. Asennin ei ylikirjoita toista, ei-tyhjää kohdekansiota. Lisävalinnat: `bash install.sh --help`.

### Ubuntu-VM ilman GPU:ta

```bash
sudo bash install.sh --cpu-test
```

Tämä asentaa Dockerin ja hallinnan hakemistoon `/opt/gpu-starter-cpu`. Kaikki kolme mallipalvelua ovat simuloituja: NVIDIA-ajuria, GPU:ta tai mallilatauksia ei tarvita. Tämä tila ei tee oikeita malliajoja CPU:lla. Hallintakontilla ei ole Docker-socketia.

Avaa **http://VM-IP**. Katso kirjautumissalasana `ADMIN_PASSWORD`-riviltä:

```bash
sudo nano /opt/gpu-starter-cpu/.env
```

Virtuaalikoneen verkko, portin vaihtaminen ja hyväksymiskriteerit: [docs/ubuntu-vm.md](docs/ubuntu-vm.md).

### Tunnukset ja paikalliset asetukset

Asennin luo vahvan satunnaisen salasanan ja muut puuttuvat salaisuudet. Tuore Git-klooni ei sisällä `.env`:iä. Jos haluat määritellä asetukset ennen asennusta, kopioi `.env.example` nimelle `.env` lähdekansiossa ja muokkaa sitä. Asennin kopioi nämä asetukset asennuskansioon.

Käytä salasanassa vähintään 16 merkkiä; tyhjä arvo generoidaan. Kirjoita asetukset `KEY=value`-muodossa ilman lainausmerkkejä, `$`-merkkiä tai shell-komentoja. `.env` ei kuulu GitHubiin.

Asennuskansio on rootin omistama ja sen oikeudet ovat `0700`. Ylläpidon komennot ja asetusten voimaantulo: [docs/operations.md](docs/operations.md).

## Paikallinen käyttöliittymäesikatselu ilman GPU:ta

Projektihakemistossa:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/dev.py
```

Avaa **http://127.0.0.1:8080** ja käytä käynnistysterminaalissa näkyvää esikatselusalasanaa. Jos `.venv` on jo asennettu, viimeinen komento riittää. Sulje `Ctrl+C`:llä.

Esikatselu ei tarvitse Dockeria eikä lataa malleja tai muuta `.env`:iä. Kirjautuminen ja hallinnan rajapinnat ovat oikeita, mutta GPU-palvelut simuloidaan. API-avaimet ovat testiarvoja ja ComfyUI-editori ei ole käytössä. Tarkka testausohje: [docs/ui-testing.md](docs/ui-testing.md).

## GitHub Releases -asennin

Lataa esijulkaisun [v0.1.0-alpha.6](https://github.com/zoukkinen/vLLM-projekti/releases/tag/v0.1.0-alpha.6) `install.sh` ja aja `sudo bash install.sh`. Päivitä aiempi CPU-esikatselu komennolla `sudo bash install.sh --from-cpu-test`. Julkaisuasennin lataa lähdepaketin ja tarkistaa sen SHA-256:n.

Ylläpitäjän pakkaus- ja julkaisuohje löytyy [julkaisuohjeesta](docs/publishing.md).

## Ensimmäinen käyttökerta

Seuraavat vaiheet koskevat NVIDIA-profiilia. CPU-testissä voit kokeilla hallinnan samoja valintoja simuloidusti; oikeat mallivastaukset ja ComfyUI-editori eivät ole käytössä.

1. Avaa hallinta ja kirjaudu `.env`:n `ADMIN_PASSWORD`-arvolla.
2. Valitse vLLM ja pieni **Qwen2.5 1.5B Instruct**. Käynnistä ja odota käyttövalmiutta.
3. Avaa **Näytä yhteystiedot**. Kopioi API-osoite, API-avain ja käynnissä olevan mallin **Model ID** OpenAI-yhteensopivaan sovellukseen, kuten Clineen tai Hermekseen. Jos sovellus pyytää kontekstirajaa, käytä yhteystiedoissa näkyvää arvoa.
4. Valitse Omni ja FLUX.1 schnell tai ComfyUI ja sen FLUX.1 schnell FP8 -paketti. Edellinen GPU-ympäristö pysähtyy ennen latausta.
5. ComfyUI:ssa avaa sopiva FLUX-työnkulku ja valitse ladattu checkpoint sen lataussolmussa. Hallinnan mallivalinta ei muokkaa avointa työnkulkua.

Yksi toiminto suoritetaan kerrallaan. Lataus voi kestää pitkään; uutta käynnistystä tai pysäytystä ei oteta vastaan kesken toiminnon. Mallien lataukset eivät poista vanhoja painoja levyltä. Rajoitetut mallit edellyttävät hyväksyttyjä Hugging Face -ehtoja ja `HF_TOKEN`-arvoa.

## Asetukset

| Asetus | Merkitys |
| --- | --- |
| `ADMIN_PASSWORD` | Hallinnan salasana; luodaan puuttuessa |
| `API_KEY` | Pääsalaisuus, josta johdetaan kolme eri API-avainta |
| `SESSION_SECRET` | Kirjautumisistunnon allekirjoitus; luodaan puuttuessa |
| `HF_TOKEN` | Oma Hugging Face read-token, tarvittaessa |
| `BIND_ADDRESS`, `HTTP_PORT` | Kuunteluosoite ja portti, oletus `0.0.0.0:80` |
| `SESSION_SECURE` | `true`, kun hallinta on HTTPS:n takana |
| `VLLM_IMAGE`, `OMNI_IMAGE` | Vaihdettavat virallisten mallipalvelujen image-versiot |
| `COMFY_REF`, `TORCH_*` | ComfyUI:n rakennuksessa käytettävät versiot |
| `MAX_MODEL_LEN`, `GPU_MEMORY_UTILIZATION` | Automaattinen konteksti `auto` ja GPU:n muistiosuus `0.90` oletuksena. Kokonaisluvulla voi lukita kontekstin. |
| `START_TIMEOUT` | Mallipalvelun käynnistyksen aikaraja sekunteina |

Mallivalinnat ja ComfyUI:n tiedostopaketit: [config/models.json](config/models.json). Lisäämisohje: [docs/models.md](docs/models.md).

**HTTP portissa 80 ei salaa tunnuksia.** Rajaa yhteys yksityisverkkoon tai käytä SSH-tunnelia/HTTPS:ää. Hallintakontin Docker-socket vastaa palvelimen root-valtuuksia; työkalu on tarkoitettu yhdelle luotetulle ylläpitäjälle. Tarkat ylläpito-, tunnus- ja verkkoyhteysohjeet: [docs/operations.md](docs/operations.md).

## Rakenne ja kehitys

```text
install.sh                  Ubuntu-asennin ja paketin lataus
compose.yaml                Hallinta, verkko ja build-profiili
containers/                 Hallinnan ja ComfyUI:n Dockerfilet
src/launcher/               Ohjain, API-välitys ja selainkäyttöliittymä
config/models.json          Malliluettelo ja tiedostojen kohdepolut
scripts/                    .env-alustus ja julkaisupaketin muodostus
tests/                      Ohjauslogiikan ja käyttöoikeuksien testit
docs/                       Mallit, ylläpito ja alkuperäinen projektialustus
```

Ohjain käyttää Python 3.12:ta ja FastAPI:a. Selainkäyttöliittymän ajaminen ei tarvitse Node-riippuvuuksia tai käännösvaihetta; DOM-testit käyttävät Node.js:ää ja jsdomia. Testit eivät lataa malleja tai tarvitse Docker-daemonia/GPU:ta:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
bash -n install.sh scripts/package.sh
shellcheck install.sh scripts/package.sh
node --check src/launcher/static/app.js
npm ci
npm run test:ui
```

Compose-määrityksen tarkistus: kopioi `.env.example` nimelle `.env` ja aja `docker compose --profile build config --quiet`. GitHub Actions ajaa testit ja muodostaa julkaisupaketin; se ei aja GPU-malleja.

## Varmennuksen tila

69 Python-, HTTP-, asennus- ja julkaisutestiä sekä 11 DOM-testiä läpäisty. Asennustesteissä simuloidaan Docker-komennot ja tarkistetaan, että päivitys säilyttää asetukset, palauttaa CPU-hallinnan käynnistysvirheestä ja sallii uuden yrityksen. Toistettava Chromium-testi on kuvattu [käyttöliittymän testausohjeessa](docs/ui-testing.md).

Ensimmäisellä Ubuntu GPU -palvelimella testattiin vLLM:n Qwen2.5 1.5B Instruct -keskustelupyyntö, vLLM-Omnin FLUX.2 Klein 4B -kuvapyyntö sekä ComfyUI:n FLUX.1 Schnell FP8 -kuvatyönkulku ja WebSocket-välitys. Mallien laitteisto- ja muistivaatimukset riippuvat mallista. Katso [GPU-testin tarkistukset](docs/validation.md).

Toteutuksen lähteet: [Dockerin Ubuntu-asennus](https://docs.docker.com/engine/install/ubuntu/), [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), [vLLM GPU](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/) ja [vLLM-Omni Docker](https://docs.vllm.ai/projects/vllm-omni/en/stable/getting_started/installation/gpu/). Alkuperäinen tavoite ja mallikeskustelu ovat [projektialustuksessa](docs/project-plan.md).

# Asennuksen ylläpito ja vianmääritys

Tämän sivun Docker-komennot koskevat NVIDIA-profiilia. GPU:ttoman testin komennot ja `compose.cpu.yaml`-profiili löytyvät [Ubuntu-VM-ohjeesta](ubuntu-vm.md).

## Päivitys CPU-esikatselusta NVIDIA GPU -tilaan

Varmista palvelimella, että `nvidia-smi` toimii. Lataa julkaisuasennin ja käynnistä päivitys uudessa hakemistossa:

```bash
mkdir -p ~/gpu-studio-alpha6
cd ~/gpu-studio-alpha6
curl -fsSLo install.sh https://github.com/zoukkinen/vLLM-projekti/releases/download/v0.1.0-alpha.6/install.sh
sudo bash install.sh --from-cpu-test
```

Asennin kopioi `/opt/gpu-starter-cpu/.env`-asetukset GPU-asennukseen `/opt/gpu-starter`. Salasana, API-avaimet ja hallinnan osoite säilyvät. CPU-hallintakontti pysäytetään vasta GPU-imagejen valmistelun jälkeen. Jos GPU-hallinta ei käynnisty terveeksi, asennin yrittää palauttaa aiemmin käynnissä olleen CPU-hallinnan. CPU-esikatselun kontti, tiedostot ja Docker-volume säilyvät.

Jos asennustiedostot ehdittiin kopioida ennen keskeytystä, toista päivitys komennolla `sudo bash /opt/gpu-starter/install.sh --from-cpu-test`. Asennin käyttää tällöin GPU-kansioon tallennettuja asetuksia.

Varmista hallinnan osoitteesta, että `/healthz` palauttaa `{"status":"ok","mode":"gpu"}`. Kokeile sen jälkeen pientä Qwen2.5 1.5B Instruct -mallia hallinnasta ja tee mallille API-pyyntö.

Jos palaat käsin CPU-esikatseluun, pysäytä ensin hallinnasta mahdollinen käynnissä oleva GPU-malli. Aja sitten:

```bash
sudo docker compose --project-directory /opt/gpu-starter stop launcher
sudo docker compose --project-directory /opt/gpu-starter-cpu -f /opt/gpu-starter-cpu/compose.cpu.yaml start launcher
```

## Mitä asennin muuttaa?

`install.sh` on tarkoitettu erilliselle Ubuntu LTS -testipalvelimelle. Se tarvitsee root-oikeudet. Se kopioi projektin oletuksena `/opt/gpu-starter`-hakemistoon, luo `.env`-tiedoston oikeuksin `0600`, asentaa puuttuvan Docker Enginen virallisesta apt-lähteestä sekä NVIDIA Container Toolkitin NVIDIA:n apt-lähteestä.

Olemassa olevaa Docker-asennusta käytetään, jos Engine ja Compose ovat toimivia. Ristiriitaisia paketteja ei poisteta automaattisesti. Jos NVIDIA-runtime ei ole käytössä, asennin varmuuskopioi olemassa olevan `/etc/docker/daemon.json`-tiedoston, määrittää runtimen ja käynnistää Dockerin uudelleen. Tämä voi vaikuttaa palvelimen muihin kontteihin. GPU-ajuria ei asenneta tai päivitetä.

Seuraavaksi asennin testaa GPU:n näkyvyyden CUDA-kontissa, rakentaa hallinnan ja ComfyUI:n, lataa vLLM- ja Omni-imaget sekä luo kolme GPU-konttia. GPU-kontit jäävät pysäytetyiksi. Vain hallintakontti käynnistyy automaattisesti palvelimen uudelleenkäynnistyksessä.

Asennuskansio on rootin omistama ja sen oikeudet ovat `0700`. Avaa `sudo -i` ennen `cd /opt/gpu-starter` -komentoa ja palaa lopuksi tavalliseen komentotulkkiin komennolla `exit`. Uudelleenajo asennuskansiosta säilyttää `.env`-asetukset. Jos hallinta on jo käynnissä, pysäytä ensin GPU-ympäristö käyttöliittymästä ja hallinta komennolla `docker compose stop launcher`; muutoin ohjaimen lukko estää valmistelevan prosessin. Asennin ei ylikirjoita toista, ei-tyhjää kohdekansiota.

## Portit ja tunnukset

Vain hallintakontin `8080` julkaistaan palvelimen porttiin `HTTP_PORT`, oletuksena 80. GPU-konteilla ei ole julkaistuja host-portteja. Sekä `/v1/` että `/comfy/` kulkevat hallinnan kautta.

- Hallinnan salasana: `.env` → `ADMIN_PASSWORD`.
- API-avainten pääsalaisuus: `API_KEY`. Hallinta johtaa tästä eri avaimet vLLM:lle, Omnille ja ComfyUI:lle.
- Istuntojen allekirjoitus: `SESSION_SECRET`; istunto kestää kahdeksan tuntia.
- Hugging Face -tunnus: `HF_TOKEN`, vain lataamiseen ja mallikontille, ei selaimelle.

Salasanan vaihtaminen mitätöi aiemmat kirjautumisistunnot. `API_KEY`-arvon vaihtaminen vaihtaa kaikki kolme API-avainta. Luo satunnainen arvo esimerkiksi `openssl rand -hex 32` -komennolla. Käynnistä hallinta uudelleen asetuksen muuttamisen jälkeen:

```bash
sudo -i
cd /opt/gpu-starter
docker compose up -d --force-recreate launcher
exit
```

Uudelleen käynnistyvä ohjain pysäyttää hallitsemansa GPU-kontit alkutilan varmistamiseksi. Se ei jatka viimeistä mallia automaattisesti. Salaisuuksia ei tallenneta `last-run.json`-tiedostoon eikä niitä tulosteta käyttöliittymän lokiin.

Portin 80 HTTP-yhteys ei salaa salasanaa, evästettä, API-avainta tai sisältöä. Käytä UpCloudin palomuurilla rajattua yksityisverkkoa, SSH-tunnelia tai HTTPS-välityspalvelinta. Dockerin julkaistu portti voi ohittaa UFW:n säännöt. HTTPS:n takana aseta `SESSION_SECURE=true`; säilytä Host-otsake ja välitä WebSocket-yhteydet.

SSH-käytössä aseta `BIND_ADDRESS=127.0.0.1`, luo kontti uudelleen ja avaa työasemalta:

```bash
ssh -L 8080:127.0.0.1:80 ubuntu@PALVELIMEN-IP
```

Hallinta avautuu osoitteessa `http://localhost:8080`. Tunnelin pitää olla auki myös sovelluksen API-pyyntöjen aikana.

## Mallinvaihto ja virhetilanteet

Uusissa asennuksissa `MAX_MODEL_LEN=auto` sovittaa kontekstin malliin ja GPU-muistiin. Jos aiemman asennuksen `.env` sisältää vanhan oletuksen `MAX_MODEL_LEN=8192`, vaihda arvoksi `auto` ja luo hallintakontti uudelleen. Käynnistä malli hallinnasta ja tarkista toteutunut kontekstiraja yhteystiedoista. Kiinteän arvon voi säilyttää, jos kontekstille on asetettu tarkoituksellinen raja.

Ohjain ottaa yhden toiminnon kerrallaan vastaan. Samanaikainen toinen käynnistys palauttaa HTTP 409:n. Se pysäyttää kaikki kolme hallitsemaansa GPU-konttia ennen latausta tai käynnistystä. Pysäytyksen epäonnistuessa vaihto keskeytyy. Vain hallinnan omalla labelilla merkityt kontit kelpaavat hallittaviksi.

Vaiheet ovat `stopping → downloading → starting → ready`. Käyttövalmius edellyttää mallipalvelun HTTP-tarkistuksen onnistumista. API palauttaa 503:n, kun sopivaa ympäristöä ei ole valmiina. Aikaraja koskee käynnistystä, ei edeltävää latausta. Epäonnistunut käynnistys pysäyttää uuden kontin; edellistä mallia ei palauteta automaattisesti.

Pitkän latauksen aikana uutta toimintoa tai peruutusta ei hyväksytä. Latauksen voi katkaista ylläpitotilanteessa pysäyttämällä hallintakontin. Sen jälkeen pysäytä myös GPU-kontit. Hugging Face -välimuisti mahdollistaa osittaisten latausten jatkamisen kirjaston tukemalla tavalla.

```bash
sudo -i
cd /opt/gpu-starter
docker compose logs --tail=100 launcher
docker logs --tail=100 gpu-starter-vllm
docker logs --tail=100 gpu-starter-omni
docker logs --tail=100 gpu-starter-comfyui
nvidia-smi
df -h
exit
```

Poikkeustilanteessa pysäytä kaikki ilman hallintaa:

```bash
sudo -i
cd /opt/gpu-starter
docker compose stop launcher
docker stop gpu-starter-vllm gpu-starter-omni gpu-starter-comfyui
exit
```

`docker compose down` pysäyttää vain Compose-hallinnan. SDK:lla luodut GPU-kontit täytyy pysäyttää erikseen. Älä käynnistä niitä käsin normaaliajossa, koska silloin ohjaimen sarjoitus voidaan ohittaa. Muut palvelimen GPU-prosessit eivät kuulu tähän hallintaan.

## Pysyvät tiedot ja päivitys

Docker-volumet ovat `gpu-starter-state`, `gpu-starter-hf`, `gpu-starter-comfy-models`, `gpu-starter-comfy-input`, `gpu-starter-comfy-output` ja `gpu-starter-comfy-user`. Mallivälimuisti ja ComfyUI-mallit voivat sisältää saman painotiedoston erillisinä kopioina. Hallinnan **Levytila ja mallit** -osio näyttää kummankin tilankäytön ja yhdistää vapaan tilan, kun volumet ovat samalla levyllä.

Arvioi uuden mallin tilantarve valitsemalla mallikortista **Arvioi lataustila**. Hallinta varaa uudelle lataukselle ja mahdolliselle ComfyUI-kopiolle tilan ennen ympäristön vaihtoa. Latauksen jälkeen levyä kohti jätetään 10 GiB vapaata. Arviossa lasketaan mukaan vain vielä puuttuvat tiedostot sekä tarvittava kopiointitila.

Poista tunnistetun Hugging Face -välimuistin tallennetut revisiot ja hallitut mallikopiot mallilistasta. Myös aiemman keskeytyneen latauksen tiedostot voi poistaa, kun lataus on pysähtynyt. Valinta **Säilytä aina** suojaa mallin. Valinnainen automaattinen poisto alkaa pisimpään käyttämättä olleesta varmennetusta mallista ja toimii vain uuden latauksen tilatarkistuksessa. Toiminto on oletuksena pois päältä. Käynnissä olevat, kesken jääneet ja tunnistamattomat mallit on suojattu automatiikalta. ComfyUI:n työnkulut ja tuotokset säilyvät. Aiemmin ladatut mallit näkyvät luettelossa, ja käyttöhistoria kertyy onnistuneista käynnistyksistä.

Varmuuskopioi `.env`, `config/models.json`, state ja ComfyUI:n input/output/user-volumet ennen päivitystä. Pysäytä ympäristöt, päivitä lähdetiedostot hallitusti ja säilytä paikallinen `.env`. Rakenna uudelleen:

```bash
sudo -i
cd /opt/gpu-starter
docker compose --profile build build
docker compose up -d --force-recreate launcher
exit
```

Mallipalveluimagejen muuttaminen `.env`:ssä vaikuttaa seuraavaan käynnistykseen; puuttuva image ladataan automaattisesti. Lukitse varmennettu image digestillä, kun GPU-testi onnistuu. Mallin todellinen Hugging Face -commit ja käytetty image-ID kirjautuvat viimeisestä onnistuneesta ajosta state-volumen `last-run.json`-tiedostoon. `main`-revisio voi vaihtua seuraavassa latauksessa; määritä luetteloon commit toistettavaa ajoa varten.

Hallintakontin Docker-socket antaa käytännössä root-valtuudet palvelimelle. Tämä on yhden ylläpitäjän testityökalu, ei monikäyttäjäpalvelu. Älä anna epäluotetuille käyttäjille hallinnan salasanaa tai oikeutta muokata malliluetteloa, kontti-imageja tai asennuspakettia.

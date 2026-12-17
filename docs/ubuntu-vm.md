# Ubuntu-virtuaalikone ilman GPU:ta

`--cpu-test` testaa oikean Ubuntu-asennuksen, Dockerin ja hallinnan ilman GPU:ta. Mallipalvelut ovat simuloituja. Tässä tilassa ei tehdä oikeaa kieli- tai kuvamallin CPU-laskentaa.

## Virtuaalikoneen valmistelu

Käytä Ubuntu Server 22.04-, 24.04- tai 26.04 LTS -versiota ja x86_64-arkkitehtuuria. Kevyen hallintatestin lähtöarvoiksi voi varata 2 virtuaalista CPU-ydintä, 4 GiB muistia ja 30 GiB levyä. Nämä ovat testin lähtöarvoja, eivät mitattuja minimivaatimuksia tai oikeiden malliajojen kapasiteettilupauksia.

Virtuaalikone tarvitsee internetyhteyden Dockerin ja Python-riippuvuuksien lataamiseen. Ota SSH käyttöön ja selvitä VM:n IP-osoite. GPU:n läpivientiä tai NVIDIA-ajuria ei tarvita.

## Asennus GitHubista virtuaalikoneeseen

Suorita seuraavat komennot Ubuntu-virtuaalikoneen terminaalissa tai SSH-yhteydellä siihen:

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates
git clone https://github.com/zoukkinen/vLLM-projekti.git
cd vLLM-projekti
sudo bash install.sh --cpu-test
```

Työasemalta ei tarvitse muodostaa tai siirtää pakettia. Git-klooni ei sisällä työaseman `.env`:iä tai sen salasanoja. Jos hakemisto on jo olemassa, käytä nykyistä lähdekansiota uuden kloonauksen sijaan.

Asennin kopioi tiedostot hakemistoon `/opt/gpu-starter-cpu`, luo omat satunnaiset tunnukset ja käynnistää vain hallintakontin. Compose-projekti `gpu-starter-cpu` ja state-volume `gpu-starter-cpu-state` ovat erillään GPU-asennuksesta.

Asennin ohittaa `nvidia-smi`-vaatimuksen, NVIDIA Container Toolkitin, CUDA-testikontin, ComfyUI:n rakentamisen ja vLLM-/Omni-imagejen lataamisen. CPU-testikontille ei liitetä Docker-socketia tai GPU-laitteita. Olemassa olevan Dockerin asetuksia ei muuteta NVIDIA-runtimea varten.

## Hallinnan avaaminen

Katso salasana virtuaalikoneessa:

```bash
sudo nano /opt/gpu-starter-cpu/.env
```

Avaa työaseman selaimessa `http://VM-IP` ja käytä `ADMIN_PASSWORD`-arvoa. Tämä on eri salasana kuin työaseman paikallisessa esikatselussa. Näkymän ESIKATSELU-ilmoitus kuuluu CPU-testitilaan.

Jos VM:n portti 80 on jo käytössä, vaihda sen `.env`:iin `HTTP_PORT=8080` ja luo hallinta uudelleen root-komentotulkissa:

```bash
sudo -i
cd /opt/gpu-starter-cpu
docker compose -f compose.cpu.yaml up -d --force-recreate launcher
exit
```

Silloin osoite on `http://VM-IP:8080`. NAT-verkko voi edellyttää VM-ohjelman porttiohjausta. Käytä yksityistä VM-verkkoa tai SSH-tunnelia; HTTP ei salaa tunnuksia.

## Testin hyväksymiskriteerit

- Asennus onnistuu ilman GPU:ta ja päätyy terveeseen hallintakonttiin.
- Kirjautuminen, väärä salasana ja uloskirjautuminen toimivat.
- vLLM → Omni → ComfyUI -valinnat etenevät simuloidusti latauksesta käyttövalmiuteen; vain yksi on kerrallaan aktiivinen.
- API-ohjeet ja testiavaimet näkyvät kirjautuneelle. Malli-API palauttaa esikatselussa 501:n.
- Oma vLLM-malli `demo/fail` tuottaa testivirheen, josta voi jatkaa toiseen malliin.
- VM:n uudelleenkäynnistyksen jälkeen hallinta käynnistyy ja simuloidut mallipalvelut odottavat uutta valintaa.
- `.env`-tunnukset säilyvät hallintakontin uudelleenluonnissa.

Asennuskansio on rootin omistama (`0700`), joten avaa ylläpitoa varten root-komentotulkki. Tarkista tila ja loki virtuaalikoneessa:

```bash
sudo -i
cd /opt/gpu-starter-cpu
docker compose -f compose.cpu.yaml ps
docker compose -f compose.cpu.yaml logs --tail=100 launcher
curl -fsS http://127.0.0.1/healthz
exit
```

Terveysvastauksessa pitää näkyä `"status":"ok"` ja `"mode":"demo"`. Käytä URL:ssa valitsemaasi porttia, jos muutit oletusta.

## Varmennuksen rajaus

Tämä testi ei varmista GPU-ajuria, mallipalveluimagejen yhteensopivuutta, oikeita mallilatauksia, ComfyUI-editoria tai generointia. NVIDIA-palvelimen asennus ja todellinen GPU-muistin vapautuminen tarkistetaan myöhemmin erikseen.

CPU-testitila tarkistetaan sovellus- ja määritystesteillä. Puhdasta VM-asennusta ei ole vielä ajettu tässä istunnossa: libvirt-yhteys estyi, koska `/run/user/1000/libvirt` ei ole kirjoitettavissa agentin ympäristössä.

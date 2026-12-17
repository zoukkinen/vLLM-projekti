# Ubuntu-virtuaalikone ilman GPU:ta

`--cpu-test` testaa oikean Ubuntu-asennuksen, Dockerin ja hallinnan ilman GPU:ta. Mallipalvelut ovat simuloituja. Tässä tilassa ei tehdä oikeaa kieli- tai kuvamallin CPU-laskentaa.

## Virtuaalikoneen valmistelu

Käytä Ubuntu Server 22.04-, 24.04- tai 26.04 LTS -versiota ja x86_64-arkkitehtuuria. Kevyen hallintatestin lähtöarvoiksi voi varata 2 virtuaalista CPU-ydintä, 4 GiB muistia ja 30 GiB levyä. Nämä ovat testin lähtöarvoja, eivät mitattuja minimivaatimuksia tai oikeiden malliajojen kapasiteettilupauksia.

Virtuaalikone tarvitsee internetyhteyden Dockerin ja Python-riippuvuuksien lataamiseen. Ota SSH käyttöön ja selvitä VM:n IP-osoite. GPU:n läpivientiä tai NVIDIA-ajuria ei tarvita.

## Paketin siirto ja asennus

Muodosta paketti työasemalla projektihakemistossa:

```bash
bash scripts/package.sh
scp dist/gpu-starter.tar.gz KAYTTAJA@VM-IP:~/
```

Korvaa `KAYTTAJA@VM-IP` VM:n SSH-kohteella. Paketti ei sisällä työaseman `.env`:iä tai sen salasanoja.

Suorita virtuaalikoneessa:

```bash
mkdir -p ~/gpu-starter-source
tar -xzf ~/gpu-starter.tar.gz -C ~/gpu-starter-source
cd ~/gpu-starter-source
sudo bash install.sh --cpu-test
```

Asennin kopioi tiedostot hakemistoon `/opt/gpu-starter-cpu`, luo omat satunnaiset tunnukset ja käynnistää vain hallintakontin. Compose-projekti `gpu-starter-cpu` ja state-volume `gpu-starter-cpu-state` ovat erillään GPU-asennuksesta.

Asennin ohittaa `nvidia-smi`-vaatimuksen, NVIDIA Container Toolkitin, CUDA-testikontin, ComfyUI:n rakentamisen ja vLLM-/Omni-imagejen lataamisen. CPU-testikontille ei liitetä Docker-socketia tai GPU-laitteita. Olemassa olevan Dockerin asetuksia ei muuteta NVIDIA-runtimea varten.

## Hallinnan avaaminen

Katso salasana virtuaalikoneessa:

```bash
sudo nano /opt/gpu-starter-cpu/.env
```

Avaa työaseman selaimessa `http://VM-IP` ja käytä `ADMIN_PASSWORD`-arvoa. Tämä on eri salasana kuin työaseman paikallisessa esikatselussa. Näkymän ESIKATSELU-ilmoitus kuuluu CPU-testitilaan.

Jos VM:n portti 80 on jo käytössä, vaihda sen `.env`:iin `HTTP_PORT=8080` ja luo hallinta uudelleen:

```bash
cd /opt/gpu-starter-cpu
sudo docker compose -f compose.cpu.yaml up -d --force-recreate launcher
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

Tarkista tila ja loki virtuaalikoneessa:

```bash
cd /opt/gpu-starter-cpu
sudo docker compose -f compose.cpu.yaml ps
sudo docker compose -f compose.cpu.yaml logs --tail=100 launcher
curl -fsS http://127.0.0.1/healthz
```

Terveysvastauksessa pitää näkyä `"status":"ok"` ja `"mode":"demo"`. Käytä URL:ssa valitsemaasi porttia, jos muutit oletusta.

## Varmennuksen rajaus

Tämä testi ei varmista GPU-ajuria, mallipalveluimagejen yhteensopivuutta, oikeita mallilatauksia, ComfyUI-editoria tai generointia. NVIDIA-palvelimen asennus ja todellinen GPU-muistin vapautuminen tarkistetaan myöhemmin erikseen.

CPU-testitila tarkistetaan sovellus- ja määritystesteillä. Puhdasta VM-asennusta ei ole vielä ajettu tässä istunnossa: libvirt-yhteys estyi, koska `/run/user/1000/libvirt` ei ole kirjoitettavissa agentin ympäristössä.

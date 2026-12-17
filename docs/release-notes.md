# GPU Studio v0.1.0-alpha.5

NVIDIA GPU -esijulkaisu Ubuntu-palvelimille. Oletusasennus valmistelee vLLM:n, vLLM-Omnin ja ComfyUI:n ja käynnistää salasanalla suojatun hallinnan. Mallipainot ladataan ensimmäisen mallivalinnan yhteydessä.

## Tässä versiossa

- Mallien levytilanäkymä näyttää vapaan tilan, välimuistissa olevat mallit ja keskeneräiset lataukset.
- Tilantarve tarkistetaan ennen aktiivisen ympäristön pysäyttämistä. Uuden mallin latauksen jälkeen levylle jätetään 10 GiB varatilaa.
- Mallin voi poistaa käsin tai merkitä säilytettäväksi. Valinnainen automatiikka aloittaa pisimpään käyttämättä olleesta poistokelpoisesta mallista ja on oletuksena pois päältä.

## Asennus

Lataa julkaisun `install.sh`. Varmista, että palvelimen `nvidia-smi` toimii, ja aja:

```bash
sudo bash install.sh
```

Jos palvelimella on GPU Studion CPU-esikatselu hakemistossa `/opt/gpu-starter-cpu`, päivitä komennolla:

```bash
sudo bash install.sh --from-cpu-test
```

Päivitys säilyttää tunnukset ja porttiasetukset. CPU-esikatselu pysäytetään GPU-imagejen valmistuttua, ja asennin yrittää käynnistää sen uudelleen, jos GPU-hallinnan käynnistys epäonnistuu. Lisätiedot ja palautuskomennot löytyvät [ylläpito-ohjeesta](https://github.com/zoukkinen/vLLM-projekti/blob/main/docs/operations.md#päivitys-cpu-esikatselusta-nvidia-gpu-tilaan).

`--cpu-test` on käytettävissä Ubuntu-koneilla ilman GPU:ta. Tilassa simuloidaan mallien käynnistys ja vaihdot.

Päivitä olemassa oleva GPU-asennus [ylläpito-ohjeen](https://github.com/zoukkinen/vLLM-projekti/blob/main/docs/operations.md#pysyvät-tiedot-ja-päivitys) mukaan. Tämän version muutoksiin riittää hallintaimagen uudelleenrakennus.

## Varmennuksen tila

Levytilatarkistus, poistosäännöt ja käyttöliittymä on testattu Pythonilla, DOM-testeillä ja Chromiumilla. Levytilatoimintojen varmennus GPU-palvelimella on vielä avoinna.

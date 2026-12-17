# GPU Studio v0.1.0-alpha.7

NVIDIA GPU -esijulkaisu Ubuntu-palvelimille. Oletusasennus valmistelee vLLM:n, vLLM-Omnin ja ComfyUI:n ja käynnistää salasanalla suojatun hallinnan. Mallipainot ladataan ensimmäisen mallivalinnan yhteydessä.

## Tässä versiossa

- vLLM sovittaa oletuksena kontekstin mallin tukemaan pituuteen ja käytettävissä olevaan GPU-muistiin. Qwen2.5 Coder 32B voi käyttää YaRN:n avulla mallikortissa kuvattua pitkää kontekstia.
- vLLM:n ja Omnin keskustelumallien automaattiset työkalukutsut ovat käytössä ilman erillistä asetusta.
- Qwen2:n työkalujäsennin tunnistaa sekä alaviivalla että yhdysmerkillä kirjoitetut työkalutunnisteet myös suoratoistossa.
- Toteutunut kontekstiraja näkyy Model ID:n yhteydessä, kun aktiivinen rajapinta ilmoittaa sen.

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

Päivitä olemassa oleva GPU-asennus [ylläpito-ohjeen](https://github.com/zoukkinen/vLLM-projekti/blob/main/docs/operations.md#pysyvät-tiedot-ja-päivitys) mukaan. Aseta vanhan oletuksen tilalle `MAX_MODEL_LEN=auto`. Rakenna hallintakontti uudelleen ja käynnistä malli hallinnasta.

## Varmennuksen tila

Kontekstiasetuksen oletusarvo, työkalukutsujen käynnistysasetukset, Qwen2:n tunnisteiden käsittely ja kontekstirajan näyttäminen on testattu paikallisesti.

# GPU Studio v0.1.0-alpha.4

NVIDIA GPU -esijulkaisu Ubuntu-palvelimille. Oletusasennus valmistelee vLLM:n, vLLM-Omnin ja ComfyUI:n ja käynnistää salasanalla suojatun hallinnan. Mallipainot ladataan ensimmäisen mallivalinnan yhteydessä.

## Tässä versiossa

- Yhteystiedoista voi kopioida käyttövalmiin vLLM- tai vLLM-Omni-mallin `Model ID` -arvon. Se on sama tunniste, jonka rajapinta odottaa `model`-kentässä.
- ComfyUI:n FLUX.1 Schnell FP8 -mallivalinta käyttää oikeaa Hugging Face -repositoriota.

## Asennus

Lataa julkaisun `install.sh`. Varmista, että palvelimen `nvidia-smi` toimii, ja aja:

```bash
sudo bash install.sh
```

Jos palvelimella on GPU Studion CPU-esikatselu hakemistossa `/opt/gpu-starter-cpu`, päivitä komennolla:

```bash
sudo bash install.sh --from-cpu-test
```

Päivitys säilyttää tunnukset ja porttiasetukset. CPU-esikatselu pysäytetään GPU-imagejen valmistuttua, ja asennin yrittää käynnistää sen uudelleen, jos GPU-hallinnan käynnistys epäonnistuu. Lisätiedot ja palautuskomennot löytyvät [ylläpito-ohjeesta](https://github.com/zoukkinen/vLLM-projekti/blob/v0.1.0-alpha.4/docs/operations.md#päivitys-cpu-esikatselusta-nvidia-gpu-tilaan).

`--cpu-test` on käytettävissä Ubuntu-koneilla ilman GPU:ta. Tilassa simuloidaan mallien käynnistys ja vaihdot.

Päivitä olemassa oleva GPU-asennus [ylläpito-ohjeen](https://github.com/zoukkinen/vLLM-projekti/blob/v0.1.0-alpha.4/docs/operations.md#pysyvät-tiedot-ja-päivitys) mukaan. Tämän version muutoksiin riittää hallintaimagen uudelleenrakennus.

## Varmennuksen tila

Ensimmäisellä Ubuntu-palvelimella RTX PRO 6000 Blackwellilla varmennettiin Qwen2.5 1.5B Instruct -keskustelupyyntö, Omnin FLUX.2 Klein 4B -kuvapyyntö sekä ComfyUI:n FLUX.1 Schnell FP8 -kuvatyönkulku ja WebSocket-tapahtumat. Omnin oletusmalli FLUX.1 Schnell vaatii Hugging Face -käyttöoikeuden.

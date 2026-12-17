# GPU Studio v0.1.0-alpha.1

Ensimmäinen julkiseen testaukseen tarkoitettu esijulkaisu Ubuntu-palvelimen mallien hallinnasta.

## Mukana

- Ubuntu-asennin Dockerille, NVIDIA Container Toolkitille ja kolmelle ajoympäristölle: vLLM, vLLM-Omni ja ComfyUI.
- Salasanalla suojattu selainhallinta, Hugging Face -mallivalinnat, ympäristökohtaiset API-avaimet, esimerkkipyynnöt ja lokit.
- Yhden ympäristön käynnistys kerrallaan; edellinen ympäristö pysäytetään ennen seuraavaa.
- `--cpu-test` Ubuntu-VM:n asennuskokeeseen ilman GPU:ta. Mallipalvelut ovat tässä tilassa simuloituja.
- Työaseman esikatselu `scripts/dev.py` ja automaattiset sovellus-, käyttöliittymä- ja selaintestit.
- Julkaisuasennin `install.sh`, joka lataa tämän version lähdepaketin ja tarkistaa sen SHA-256:n.

## Käyttöönotto

Lataa tämän julkaisun `install.sh` Ubuntu-palvelimelle ja suorita:

```bash
sudo bash install.sh --cpu-test
```

NVIDIA-palvelimen oletusasennus: `sudo bash install.sh`. Toimiva GPU-ajuri on ennakkoehto.

## Testauksen rajat

Sovelluslogiikka ja käyttöliittymän DOM-toiminnot on testattu simuloiduilla mallipalveluilla. Puhdas Ubuntu-VM-asennus, NVIDIA-/Blackwell-ajot, oikea malligenerointi ja ComfyUI-editorin välitys on vielä varmennettava kohdepalvelimella. Selaintestin suoritus CI:ssä on myös tarkistettava julkaisun jälkeen.

Julkaisun valmistelussa läpäistiin 46 Python-/HTTP- ja julkaisutestiä sekä 9 DOM-testiä. Julkaisuskripti tarkistettiin oikealla Gitillä ja simuloidulla GitHub CLI:llä; oikeaa julkaisua ei ajettu valmistelussa.

TRELLIS.2, kuvasta 3D:ksi -integraatio ja Blender-agentti eivät sisälly tähän versioon. Malliluettelon vaihtoehdot ovat kokeiluehdokkaita; niiden muisti- ja laitteistoyhteensopivuutta ei luvata.

Mallit eivät sisälly pakettiin. Niiden lataus- ja käyttöehdot hyväksytään mallien omissa lähteissä.

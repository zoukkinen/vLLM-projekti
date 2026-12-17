> Alkuperäinen projektialustus 6.11.2026. Kuvaa lähtötilanteen ennen aloituspaketin toteutusta. Nykyinen käyttöohje on [README.md](../README.md).

# vLLM-projekti

Kokeiluympäristö tekoälymallien ajamiseen Ubuntu-palvelimella ja tulosten hyödyntämiseen omalla työasemalla. Ensimmäinen tavoite on **teksti → kuva → teksturoitu 3D-malli → Blender**. Käyttö on tässä vaiheessa testausta, ei kaupallista tuotantoa.

## Nykytila ja lähtötiedot

Repositoriossa on projektin suunnitelma ja [avustajien työskentelyohje](../AGENTS.md). Asennuksia, konttimäärityksiä, integraatioita tai laitteistotestejä ei ole vielä toteutettu.

Asiakkaan ilmoittama tavoitelaitteisto on NVIDIA RTX PRO 6000 Blackwell, 96 GB GPU-muistia. Kokeilu on tarkoitus tehdä UpCloudissa. Palvelimen saatavuus, todellinen GPU-malli, Ubuntu-versio, keskusmuisti ja levytila on vielä varmistettava. Tässä dokumentissa kuvattu arkkitehtuuri on ehdotus.

## Ensimmäinen työnkulku

1. Kirjoitetaan prompti ComfyUI:ssa ja tuotetaan kuva FLUX-mallilla.
2. Tarkistetaan kuva ja korjataan sitä ennen seuraavaa vaihetta.
3. Vapautetaan kuvageneroinnin varaama GPU-muisti.
4. Tuotetaan kuvasta 3D-malli TRELLIS.2:lla.
5. Viedään tulos GLB-tiedostoksi, siirretään työasemalle ja avataan Blenderissä.

Ensimmäinen hyväksymiskriteeri on yksi tekstistä tuotettu, teksturoitu objekti, jonka geometria ja materiaalit näkyvät oikein Blenderissä. Topologia, mittakaava, materiaalien korjaukset ja mahdollinen riggaus arvioidaan erikseen. Tiedoston tuominen Blenderiin ei edellytä Blender-agenttia.

## Ajoympäristöt ja niiden roolit

| Ympäristö | Tehtävä kokeilussa | Toteutustapaehdotus |
| --- | --- | --- |
| vLLM | Kielimallien API, promptiavustus ja myöhemmät koodikokeilut | Oma Docker-kontti |
| vLLM-Omni | Kuvageneroinnin vertailu API:n kautta | Oma Docker-kontti ja sen edellyttämä vLLM-versio |
| ComfyUI | Kuvagenerointi ja visuaalinen työnkulku | Oma ympäristö |
| TRELLIS.2 | Kuvasta teksturoitu 3D-malli ja GLB-vienti | Aluksi erillinen ympäristö; ComfyUI-integraatio valitaan testien jälkeen |
| Blender työasemalla | Tuloksen tarkistus ja jatkotyöstö | GLB-tuonti |

vLLM:n [virallinen asennusohje](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/) kattaa Linuxin GPU-asennuksen ja Dockerin. vLLM-Omnin [asennusohje](https://docs.vllm.ai/projects/vllm-omni/en/latest/getting_started/installation/) määrittelee yhteensopivan riippuvuusympäristön. Versiot lukitaan ennen toteutusta.

Omnin [tuettujen mallien luettelossa](https://docs.vllm.ai/projects/vllm-omni/en/latest/models/supported_models/) ovat FLUX.1-dev ja FLUX.2-dev. Tämä ei vielä varmista tietyn kvantisoinnin tai konttiversion toimivuutta tavoitepalvelimella. Microsoftin [TRELLIS.2-toteutus](https://github.com/microsoft/TRELLIS.2) sisältää kuvasta 3D:ksi -esimerkin ja GLB-viennin; Blackwell-kokoonpanon toimivuus testataan erikseen.

AnythingLLM on mahdollinen myöhempi keskustelukäyttöliittymä. Ensimmäinen kuva–3D-ketju voidaan testata ilman kielimallipalvelua.

## Yhden GPU:n vuorottainen käyttö

Suunnitelmana on pitää yksi raskas ympäristö kerrallaan GPU:lla. vLLM:n ja vLLM-Omnin vuorottelu tehdään pysäyttämällä edellinen ympäristö ennen seuraavan käynnistystä. Myös ComfyUI ja TRELLIS.2 kuuluvat samaan muistinkäytön hallintaan.

- Pysäytä edellinen mallipalvelu ja varmista sen prosessien päättyminen.
- Tarkista `nvidia-smi`-komennolla prosessit ja jäljelle jäävä muistinkäyttö.
- Käynnistä seuraava ympäristö, odota mallin latautumista ja tee pieni toimivuustesti.
- Säilytä mallipainot pysyvällä levyllä; erottele ympäristökohtaiset välimuistit tarvittaessa.

Selaimen sulkeminen ei pysäytä mallipalvelua. Kontin eristys ei myöskään yksin ratkaise GPU-muistin jakamista. Palvelimen uudelleenkäynnistys ei ole suunniteltu osa normaalia vaihtoa.

## Malliehdokkaat ja muistibudjetti

Asiakkaan kielimalliehdokkaat ovat Qwen2.5 Coder 32B FP16, Qwen2.5 72B Instruct FP8 ja DeepSeek R1 Distill 70B FP8. Kuvamalliehdokkaat ovat FLUX.1-dev ja FLUX.2-dev; 3D-vaiheen ehdokas on TRELLIS.2.

Nämä ovat ehdokkaita, eivät vahvistettuja yhteensopivuuksia. Valinnassa kirjataan tarkka Hugging Face -mallitunniste, revisio, painomuoto, kvantisointi ja ajoympäristön versio. Pelkkä saatavuus Hugging Facessa ei takaa yhteensopivuutta.

Asiakkaan esittämiä muistiarvioita ei käytetä kapasiteettilupauksina. Mitataan koko vaiheen huippukulutus: painot, kielimallin KV-välimuisti, välitulokset ja muu ajonaikainen muisti. Kontekstipituus, resoluutio, rinnakkaisuus ja mahdollinen CPU-offload kirjataan tulosten yhteyteen. Yhden suuren ja usean pienen mallin vertailu tehdään tehtäväkohtaisesti myöhemmin.

## Yhteys työasemalta

ComfyUI:n selainliittymää ja mallipalvelujen API:a käytetään ehdotuksen mukaan SSH-tunnelin tai yksityisverkon kautta. Palveluja ei julkaista kokeilussa avoimesti internetiin. Blenderiin siirretään aluksi valmis GLB-tiedosto; Blenderin tekoälyohjaus on myöhempi integraatio.

## Eteneminen ja testitulokset

1. Varmista palvelimen laitteisto, tallennustila ja Blackwellille sopiva ajuri-/CUDA-/PyTorch-kokonaisuus.
2. Testaa TRELLIS.2 valmiilla kuvalla aina GLB-vientiin ja Blender-tuontiin asti.
3. Testaa FLUX erikseen ja tallenna kuva, asetukset, generointiaika sekä GPU-muistin huippukulutus.
4. Yhdistä vaiheet ComfyUI-työnkuluksi, kun molemmat toimivat erikseen.
5. Testaa vLLM yhdellä kielimallilla sekä vLLM-Omni erillisenä kuvagenerointivaihtoehtona.
6. Varmista ympäristöjen vaihto molempiin suuntiin ilman muistia varaavia jäännösprosesseja.

Tallenna tulokset myöhemmin hakemistoon `docs/`: ohjelmisto- ja malliversiot, syötteet, asetukset, ajat, muistinkulutus ja havaitut virheet. Erottele onnistunut käynnistys, onnistunut generointi ja tarkistettu lopputulos. Tarkista valittujen mallien lataus- ja käyttöehdot myös testikäyttöä varten.

## Ennen asennusta ratkaistavat asiat

- UpCloud-palvelimen tiedot ja hallintayhteys.
- Ensimmäinen FLUX-versio ja sen tarkka painojulkaisu.
- TRELLIS.2:n riippuvuuksien ja GLB-viennin toimivuus Blackwellilla.
- ComfyUI-lisäosan valinta tai erillisen TRELLIS-palvelun liittäminen työnkulkuun.
- Työaseman käyttöjärjestelmä, Blender-versio ja tiedostonsiirtotapa.

Asennus- ja käynnistyskomennot lisätään vasta, kun ensimmäinen kokoonpano on valittu. Tässä vaiheessa ei ole testattua käyttöönottomenettelyä.

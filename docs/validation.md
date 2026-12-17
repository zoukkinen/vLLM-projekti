# Varmennus 6.11.2026

Päivitys 9.11.2026: paikallinen esikatselu sekä uudet HTTP- ja DOM-testit on lisätty. Yhteensä 36 Python-testiä ja 9 DOM-testiä läpäisty. Varsinainen selainajo on edelleen varmistamatta; tarkat tulokset ovat [käyttöliittymän testausohjeessa](ui-testing.md).

## Suoritetut tarkistukset

- 26 testiä läpäisty Python 3.12:lla. Docker-asiakas, mallilataukset ja upstream-HTTP ovat testissä simuloituja; mallit eivät käy GPU:lla.
- Testit kattavat vanhan ympäristön pysäytyksen ennen uuden latausta, rinnakkaisen pyynnön hylkäämisen, pysäytysvirheen, käynnistysvirheen siivouksen, konttien omistuksen, ohjaimen prosessilukon ja kolme pysäytettyä ympäristöä ilman host-portteja.
- HTTP-testit kattavat kirjautumisen, CSRF-tarkistuksen, kirjautumisyritysten rajoituksen, ympäristökohtaiset avaimet, epäaktiivisen API:n, ComfyUI:n alkuperätarkistuksen, luvattoman WebSocket-yhteyden sekä vastauksen suoratoiston ja tunnusten poistamisen upstream-pyynnöstä.
- `.env`-testit kattavat satunnaiset tunnukset, oikeudet `0600`, asetusten säilymisen ja shell-lausekkeiden hylkäämisen.
- `shellcheck install.sh scripts/package.sh`, `bash -n`, `node --check` ja `docker compose --profile build config --quiet` läpäisty.
- Julkaisupaketin muodostus, SHA-256 ja tiedostoluettelo tarkistettu. Julkaisuasentimen muodostus testattu esimerkkiosoitteella; GitHubiin ei ole julkaistu mitään.
- Virallisten Docker Hub -repojen tagit `vllm/vllm-openai:v0.30.0` ja `vllm/vllm-omni:v0.30.0` löytyivät amd64-alustalle. PyTorchin virallinen ohje sisältää käytetyn torch 2.10.0 / torchvision 0.25.0 / CUDA 12.8 -yhdistelmän.

Istunnon sandboxissa asyncio-silmukan herääminen säikeestä jumittui myös pienessä sovelluksesta riippumattomassa kokeessa. Testiajossa selector-odotus rajattiin väliaikaisella, repositorion ulkopuolisella ajurilla 20 millisekuntiin. Sovelluskoodia tai testien odotuksia ei muutettu tämän vuoksi. Testit pitää ajaa myös tavallisessa GitHub Actions -ympäristössä.

## Vielä varmistamatta

Tässä istunnossa Docker-socketin käyttö estyi käyttöoikeuksiin. Ubuntu-asenninta ei ajettu järjestelmää muuttavassa tilassa, eikä kontteja rakennettu tai käynnistetty. Chromiumin käynnistys estyi sandboxin `Operation not permitted` -virheeseen, joten selaimen visuaalinen ja oikean ComfyUI:n käyttötesti puuttuvat.

Ensimmäisellä Ubuntu GPU -palvelimella varmista:

1. Puhdas asennus ja GPU:n näkyvyys kontissa.
2. Kirjautuminen, väärä salasana sekä kirjautumattoman käyttäjän estetty pääsy hallintaan, ComfyUI:hin ja API:hin.
3. Pieni Qwen-malli: lataus, valmius ja käyttöliittymän API-esimerkin vastaus.
4. Vaihto Qwen → Omni → ComfyUI → Qwen. Tarkista `nvidia-smi`-komennolla, ettei edellinen malliprosessi jää varaamaan GPU:ta.
5. ComfyUI:n staattiset tiedostot, tiedoston lataus, WebSocket-etenemä ja yksi FLUX-kuva `/comfy/`-osoitteessa.
6. Mallilatausvirhe, puuttuva HF-lupa, liian suuri malli ja käynnistyksen aikaraja.
7. Palvelimen uudelleenkäynnistys: vain hallinta käynnistyy; mallivalinta tehdään uudelleen.
8. Mallien ja ComfyUI-tuotosten säilyminen sekä nykyisen `.env`:n säilyminen uudelleenasennuksessa.

TRELLIS.2:n asennus ja kuvasta 3D:ksi -vienti eivät sisälly tämän version varmennukseen tai automaattiasennukseen.

## GPU:ton Ubuntu-testitila 9.11.2026

Asentimeen on lisätty `--cpu-test` ja erillinen `compose.cpu.yaml`. Kaksi uutta testiä varmistavat eristetyn Compose-projektin, Docker-socketin ja GPU-laitteiden puuttumisen sekä sovelluksen käynnistyksen simulaatiotilaan ilman Docker- tai mallilatauskutsuja. Molempien Compose-määritysten jäsennys tarkistettu, samoin asentimen bash-syntaksi ja ShellCheck. Yhteensä 36 Python-testiä ja 9 DOM-testiä läpäisty.

Puhdasta Ubuntu-VM-asennusta ei ole ajettu. Libvirt-yhteys paikalliselta agentilta estyi kirjoitussuojattuun runtime-hakemistoon. Asennus- ja hyväksymisohje on [docs/ubuntu-vm.md](ubuntu-vm.md). GPU-asennus säilyy erillisenä testaamattomana vaiheena.

## Julkaisuvalmistelu 17.12.2026

- 46 Python-/HTTP- ja julkaisutestiä sekä 9 DOM-testiä läpäisty. Python-testi käytti istunnon rajattujen selector-herätysten vuoksi aiemmin kuvattua väliaikaista ajuria; sovelluskoodi ja testien odotukset pysyivät normaaleina.
- Molemmat Compose-määritykset, shell-syntaksi, ShellCheck ja JavaScriptin syntaksi tarkistettu.
- Korjattu asentimen `grep -q` / `pipefail` -kilpajuoksu ja tarkistussummatiedoston polku, jotta lataaja voi tarkistaa paketin suoraan julkaisutiedostojen hakemistossa.
- Lisätty julkaisuskripti, joka tekee Git-työn väliaikaisessa hakemistossa, sekä lähdepaketin sisältötarkistin. Tarkistin estää paikallisen `.env`:n, mallipainot, yksityiset avaimet, tunnetut tokenmuodot ja paikallisesti määritellyt salaisuudet.
- Kaksi subagenttia tarkisti julkaisupolun ja CI:n. Julkaisuskripti ajoi onnistuneesti oikealla Gitillä ja mockatulla GitHub CLI:llä ilman etämuutoksia.
- Selaintestin assertioille asetettiin sama 20 sekunnin aikaraja kuin selainoperaatioille. Varsinainen Chromium-ajo, puhdas VM-asennus ja GPU-ajot ovat yhä varmistamatta.
- Valmisteltu henkilökohtaiselle `zoukkinen/vLLM-projekti`-tilille alpha-esijulkaisu `v0.1.0-alpha.1`. Käyttäjä tekee varsinaisen GitHub-julkaisun.

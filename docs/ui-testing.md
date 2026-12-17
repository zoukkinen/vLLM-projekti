# Paikallinen käyttöliittymätesti

## Esikatselun käynnistys

Esikatselu käyttää oikeaa kirjautumista ja hallinnan HTTP-rajapintoja. Kolme mallipalvelua ovat muistissa simuloituja: Dockeria, NVIDIA-ajuria tai Hugging Face -tunnusta ei tarvita, eikä mallipainoja ladata. Olemassa olevaa `.env`-tiedostoa ei lueta tai muuteta.

Projektin juuressa:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/dev.py
```

Jos virtuaaliympäristö on jo asennettu, viimeinen komento riittää. Avaa **http://127.0.0.1:8080** ja käytä terminaalissa näkyvää esikatselusalasanaa. Lopeta `Ctrl+C`:llä. Portin voi vaihtaa: `scripts/dev.py --port 8081`.

Palvelu kuuntelee vain osoitteessa `127.0.0.1`. Jokainen käynnistys saa uuden salasanan ja testikäyttöön tarkoitetut avaimet; tilatiedot ovat väliaikaisessa hakemistossa. Voit asettaa oman vähintään 16 merkin esikatselusalasanan ympäristömuuttujalla `DEMO_PASSWORD`. Tämä ei ole tuotantoympäristön `ADMIN_PASSWORD`.

## Mitä esikatselussa kokeillaan?

1. Syötä väärä salasana ja sitten oikea. Tarkista uloskirjautuminen ja sivun päivitys.
2. Tarkista kaikkien kolmen ympäristön mallivalinnat sekä oman Hugging Face -tunnisteen kenttä. Tyhjä oma malli ei saa käynnistää toimintoa.
3. Käynnistä malli ja tarkista latauksen, käynnistyksen ja käyttövalmiuden tilat. Käynnistyksen aikana muut käynnistys- ja pysäytyspainikkeet ovat pois käytöstä.
4. Vaihda ympäristöä. Vain yksi kortti saa näkyä käynnissä olevana.
5. Näytä kunkin ympäristön API-osoite, eri avain ja esimerkkipyyntö. Esikatselun avaimet eivät anna oikeita mallivastauksia; API palauttaa 501:n.
6. Avaa ja päivitä palveluloki. Uloskirjautumisen pitää tyhjentää yhteystiedot ja loki.
7. Valitse vLLM:n omaksi malliksi `demo/fail`. Simuloitu latausvirhe näkyy käyttöliittymässä, ja sen jälkeen voi käynnistää toisen mallin.
8. Tarkista työpöytä sekä leveydet 375, 390 ja 768 pikseliä: tekstit, painikkeet, fokus, vieritys ja sivuttaisen ylivuodon puuttuminen.

ComfyUI-editori ei käynnisty esikatselussa. Hallinta näyttää tämän selvästi; varsinainen `/comfy/`-välitys testataan GPU-palvelimella erikseen.

## Automaattiset testit

Python-/HTTP-testit ja selaimen DOM-toiminnot (Node.js 22.8+):

```bash
.venv/bin/python -m pytest -q
npm ci
npm run test:ui
```

DOM-testit käyttävät jsdomia. Ne suorittavat oikean `app.js`-tiedoston ja testaavat tapahtumakäsittelijät, tilat, mallivalinnat, virheet, yhteystiedot ja uloskirjautumisen. Verkkovastaukset simuloidaan. Ne eivät mittaa CSS-asettelua tai korvaa oikeaa selainta.

Oikea Chromium-testi käynnistää oman esikatselupalvelimen satunnaiseen paikalliseen porttiin, käyttää oikeita hallinnan HTTP-vastauksia ja pysäyttää palvelimen lopuksi:

```bash
.venv/bin/pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/check_browser.py
```

Kuvakaappaukset ja palvelinloki tallentuvat hakemistoon `test-results/browser/`, joka on Gitin ulkopuolella. Linuxissa selain voi tarvita järjestelmäkirjastoja; Ubuntu-CI asentaa ne Playwrightin `--with-deps`-valinnalla. Käytä Bluefinissä sen omia paketointi- ja kehitysympäristökäytäntöjä. GitHub Actionsissa on erillinen selaintestityö.

## Varmennus 9.11.2026

- 36 Python-/HTTP-testiä ja 9 DOM-testiä läpäisty.
- Korjattu käynnistyspainikkeiden palautuminen verkkovirheestä, keskeneräisen pyynnön aikainen painikkeiden lukitus, tyhjän oman mallin tarkistus sekä tietojen tyhjentyminen uloskirjautuessa.
- Myöhässä saapuva yhteystietovastaus ei saa palauttaa API-avaimia uloskirjautumisen jälkeen; tämä katetaan regressiotestillä.
- Chromiumin käynnistys estyi istunnon sandboxissa virheeseen `Operation not permitted`. Myös paikallisen TCP-socketin luonti estyi `PermissionError: [Errno 1]` -virheeseen. Esikatselu ei siksi jäänyt tässä istunnossa käyntiin.
- Oikean selaimen testi, kuvakaappaukset, mobiiliasettelu ja GitHub Actions -ajo ovat edelleen varmistamatta. Selaintesti on toteutettu toistettavaksi tavallisessa paikallisessa ympäristössä tai CI:ssä.

Python-testiajossa tarvittiin aiemman varmennuksen tapaan repositorion ulkopuolinen ajuri, joka rajaa sandboxin selector-odotuksen. Sovellus ja testien odotukset pysyivät normaaleina.

## Kirjautumisrajan korjaus 9.11.2026

Onnistunut kirjautuminen nollaa aiemmat virheelliset yritykset, rinnakkaiset yritykset lasketaan lukon suojassa ja selain lähettää vain yhden kirjautumispyynnön kerrallaan. Kahdeksan virheellistä yritystä samasta osoitteesta rajataan edelleen; vastaus sisältää todellisen odotusajan ja `Retry-After`-otsakkeen. Lukituksen aikaiset pyynnöt eivät pidennä odotusaikaa.

Käynnissä olevan paikallisen hallinnan kirjautuminen osoitteessa `http://127.0.0.1:8080` tarkistettiin erikseen: konfiguroidulla salasanalla tuli HTTP 200 ja kelvollinen kirjautumisvastaus. Salasanaa tai istuntotunnuksia ei tallennettu dokumentaatioon. Lähdekoodimuutokset tarvitsevat palveluprosessin uudelleenkäynnistyksen; Docker-asennuksessa myös hallintaimagen uudelleenrakennuksen.

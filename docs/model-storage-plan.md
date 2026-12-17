# Mallien levytilan hallinta

Hyväksytty lähtökohta on 10 GiB:n varatila ja poistamisen aloittaminen pisimpään käyttämättömänä olleesta mallista. Toteutus tehdään omassa Git-haarassa.

## Miksi tätä tarvitaan

Qwen Coder 32B:n lataus keskeytettiin ensimmäisellä GPU-palvelimella, koska noin 65,5 Gt:n mallipainot eivät mahtuneet levylle. Keskeytyksen jälkeen mallia oli välimuistissa 41,9 Gt ja palvelimella oli vapaana 5,9 Gt. Luvut ovat päivityshetkeltä. Hallinnan pitäisi havaita tällainen tilanne ennen latauksen aloittamista ja auttaa päättämään, mitä tallennetaan.

Hugging Face -lataukset ovat `/hf/hub`-välimuistissa. ComfyUI:n valmistelemasta mallipainosta tehdään lisäksi kopio `/comfy-models`-hakemistoon. Nämä Docker-volumet voivat olla samalla levyllä tai eri levyillä. Mallin tilantarve riippuu siis sekä ladattavista tiedostoista että mahdollisista paikallisista kopioista. [Nykyinen ylläpito-ohje](operations.md#pysyvät-tiedot-ja-päivitys)

## Käyttöliittymä

Hallintaan lisätään **Levytila ja mallit** -osio. Siinä näkyvät:

- Mallilevyn vapaa ja kokonaiskapasiteetti sekä mallien käyttämä tila. Jos välimuisti ja ComfyUI:n mallihakemisto ovat eri levyillä, niiden luvut näytetään erikseen. Samalla levyllä olevaa vapaata tilaa ei lasketa kahteen kertaan.
- Mallin nimi tai Hugging Face -tunniste, levyltä varattu tila, viimeisin käyttö ja tila. Tilat ovat **käytössä**, **valmis**, **keskeneräinen** ja **tunnistamatta**. Mallin tiedoissa voi nähdä, paljonko tilaa on latausvälimuistissa ja paljonko ComfyUI:n mallikopiossa.
- Valitun mallin jäljellä oleva arvioitu lataus- ja kopiointitarve. Jos mallille ei ole riittävästi tilaa, hallinta näyttää paljonko tilaa puuttuu ja mitkä tallennetut mallit voisivat vapauttaa sitä.

Esimerkiksi aiemman Qwen-latauksen kohdalla hallinta olisi näyttänyt mallista noin 42 Gt olevan jo levyllä, noin 24 Gt olevan jäljellä ja vapaata tilaa olevan noin 6 Gt. Osittain ladattu malli näkyisi luettelossa omalla tilallaan.

## Latauksen tilatarkistus

1. Selvitä valitun mallirevision tiedostot ja koot Hugging Facesta ennen latausta. Arvioi jäljellä oleva tila levyltä löytyvien tiedostojen ja jatkettavien latausten perusteella. Laske ComfyUI:n mahdollinen toinen kopio ja kopioinnin aikainen huipputarve mukaan.
2. Vertaa tarvetta sen levyn vapaaseen tilaan, jolle tiedostot kirjoitetaan. Ehdotettu lähtöarvo on **10 GiB:n varatila** mallilevyä kohti. Jo valmiiksi ladatun mallin voi käynnistää ilman varatilan täyttymistä, jos käynnistys ei edellytä uutta mallilatausta.
3. Tee tarkistus ennen nykyisen ympäristön pysäytystä, jotta riittämätön levytila ei keskeytä käynnissä olevaa käyttöä. Tarkista tila uudelleen juuri ennen suurten tiedostojen lataamista ja kopiointia. Jos arviota ei pystytä laskemaan luotettavasti, näytä tiedon puute ja jätä automaattinen poisto väliin. Käsittele kirjoituksen aikana ilmenevä levytilavirhe niin, että latausta voi jatkaa myöhemmin.

## Poiston säännöt

Ehdotus on aloittaa **käsin tehtävällä poistolla**, jossa hallinta näyttää mallin ja vapautuvan tilan arvion ennen vahvistusta. Keskeneräisen latauksen voi tarvittaessa poistaa erikseen, kun lataus on pysähtynyt. Valmiiden mallien **automaattinen poisto** lisätään valinnaiseksi asetukseksi. Se on oletuksena pois päältä ja toimii vain uuden latauksen tilatarkistuksen yhteydessä.

- **Vanhin** tarkoittaa ehdotuksessa mallia, jonka viimeisimmästä onnistuneesta käyttöönotosta on kulunut pisin aika. Näin paljon käytetty vanha malli säilyy. Kirjaa käyttöönottoaika mallikohtaisesti. Merkitse aiemmat mallit, joiden historiaa ei tunneta, ja jätä ne automatiikan ulkopuolelle, kunnes niiden tila ja käyttö on selvitetty.
- Automaattinen poisto koskee vain varmasti tunnistettuja hallinnan lataamia valmiita malleja. Käytössä oleva malli, juuri valittu malli ja keskeneräiset lataukset suojataan. Käyttäjä voi lisäksi valita mallille **Säilytä aina**. Käyttäjän itse kopioimat painot sekä ComfyUI:n työnkulut, syötteet ja tuotokset säilyvät.
- Poista vain sen verran vanhimpia kelvollisia malleja kuin lataus ja varatila edellyttävät. Laske ensin, riittäisivätkö poistot kyseisellä levyllä. Jos tila ei riittäisi edes kaikkien kelvollisten mallien poistolla, jätä kaikki paikalleen ja näytä jäljelle jäävä tilantarve.
- Pidä yhteiset painot, jos toinen jäljelle jäävä revisio tai malli viittaa niihin. Poista ComfyUI:n kopio vain, jos se voidaan yhdistää hallinnan latausmerkintään ja se vapauttaa tilaa tarvittavalta levyltä. Tarkista todellinen vapaa tila jokaisen poiston jälkeen ja näytä käyttäjälle, mitä poistettiin.

## Toteutusjärjestys

1. **Näkymä ja tilatarkistus.** Hallinnan taustapalvelu lukee levytilan ja olemassa olevan välimuistin. Tiedot tarjotaan kirjautuneelle käyttöliittymälle. Mallin käynnistys näyttää arviot ja pysähtyy ajoissa, jos tila ei riitä.
2. **Käsin tehtävä poisto.** Toteuta poisto samoilla tunnistus- ja suojaussäännöillä kuin tuleva automatiikka. Käytä mallien käynnistyksen ja pysäytyksen nykyistä toimintolukkoa, jotta poisto ja mallinvaihto eivät voi muuttaa samoja tiedostoja samanaikaisesti.
3. **Valinnainen automatiikka.** Lisää säilytettävien mallien merkintä, käyttöhistoria ja poistotapahtumat. Käytä samaa poistotoimintoa kuin käsin poistettaessa. Säilytä asetukset ja käyttöhistoria hallinnan nykyisessä state-volumessa.

## Hyväksymistestit

- Olemassa olevat mallit ja osittaiset lataukset näkyvät päivityksen jälkeen. Jaetun levyn vapaa tila näkyy kerran. Eri levyillä lataus- ja kopiointitarve kohdistetaan oikein.
- Aiemman Qwen-tapauksen kaltainen lataus torjutaan ennen kuin se täyttää levyn tai pysäyttää käytössä olevan mallin. Osittaisen latauksen voi jatkaa, kun tilaa on riittävästi.
- Automaattinen poisto on oletuksena pois päältä. Käytössä ollessaan se valitsee vanhimman kelvollisen mallin ja lopettaa heti, kun tilaa on riittävästi. Jos poistot eivät riittäisi, yksikään malli ei poistu.
- Käynnissä oleva, säilytettävä, keskeneräinen tai tunnistamaton malli ei poistu automaattisesti. Jaetut tiedostot, käyttäjän omat painot ja ComfyUI:n tuotokset säilyvät. Keskeytyneen poiston jälkeen näkymä vastaa levyn todellista sisältöä.
- Testaa ilmenevät poisto- ja levytilavirheet ensin keinotekoisella välimuistilla ja testilevyllä. GPU-palvelimella aloitetaan levytilan ja malliluettelon lukutarkistuksesta.

Valinnainen automatiikka sisältyy samaan toteutukseen käsin tehtävän poiston kanssa. Se otetaan käyttöön hallinnasta erikseen.

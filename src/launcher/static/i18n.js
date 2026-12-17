"use strict";

// Use English snake_case keys. Translation columns are English, Swedish, German, and Finnish.
const languageColumns = { en: 0, sv: 1, de: 2, fi: 3 };
const messages = {
  "language": ["Language", "Språk", "Sprache", "Kieli"],
  "title": ["GPU Studio · Model management", "GPU Studio · Modellhantering", "GPU Studio · Modellverwaltung", "GPU Studio · Mallien hallinta"],
  "logout": ["Sign out", "Logga ut", "Abmelden", "Kirjaudu ulos"],
  "login_title": ["Sign in to GPU Studio", "Logga in i GPU Studio", "Bei GPU Studio anmelden", "Kirjaudu GPU Studioon"],
  "login_description": ["Manage language models, image generation, and visual workflows.", "Hantera språkmodeller, bildgenerering och visuella arbetsflöden.", "Sprachmodelle, Bildgenerierung und visuelle Workflows verwalten.", "Hallitse kielimalleja, kuvagenerointia ja visuaalisia työnkulkuja."],
  "admin_password": ["Administrator password", "Administratörslösenord", "Administratorpasswort", "Hallinnan salasana"],
  "login": ["Sign in", "Logga in", "Anmelden", "Kirjaudu sisään"],
  "password_location": ["The password is in the server’s .env file. The local preview prints its password in the terminal at startup.", "Lösenordet finns i serverns .env-fil. Den lokala förhandsvisningen visar sitt lösenord i terminalen vid start.", "Das Passwort steht in der .env-Datei des Servers. Die lokale Vorschau zeigt ihr Passwort beim Start im Terminal an.", "Salasana löytyy palvelimen .env-tiedostosta. Paikallinen esikatselu näyttää salasanansa käynnistysterminaalissa."],
  "demo_notice": ["PREVIEW: Starts and model downloads are simulated. API keys are for testing. Model services and the ComfyUI editor are unavailable.", "FÖRHANDSVISNING: Starter och modellhämtningar simuleras. API-nycklarna är testvärden. Modelltjänsterna och ComfyUI-redigeraren är inte tillgängliga.", "VORSCHAU: Starts und Modelldownloads werden simuliert. Die API-Schlüssel dienen nur zum Testen. Modelldienste und der ComfyUI-Editor sind nicht verfügbar.", "ESIKATSELU: Käynnistykset ja mallilataukset simuloidaan. API-avaimet ovat testiarvoja. Mallipalvelut ja ComfyUI-editori eivät ole käytössä."],
  "studio_title": ["Model environments", "Modellmiljöer", "Modellumgebungen", "Malliympäristöt"],
  "studio_description": ["Select an environment and a model to download and start it.", "Välj en miljö och en modell för att hämta och starta den.", "Wählen Sie eine Umgebung und ein Modell aus, um es herunterzuladen und zu starten.", "Valitse ympäristö ja malli. Malli ladataan ja käynnistetään valitussa ympäristössä."],
  "single_environment": ["One environment at a time", "En miljö i taget", "Eine Umgebung gleichzeitig", "Yksi ympäristö kerrallaan"],
  "checking": ["Checking", "Kontrollerar", "Wird geprüft", "Tarkistetaan"],
  "connecting": ["Connecting to the server…", "Ansluter till servern…", "Verbindung zum Server wird hergestellt…", "Yhdistetään palvelimeen…"],
  "wait": ["Please wait.", "Vänta en stund.", "Bitte warten.", "Odota hetki."],
  "stop": ["Stop environment", "Stoppa miljön", "Umgebung stoppen", "Pysäytä ympäristö"],
  "demo_comfy": ["ComfyUI startup is simulated. The editor is available when running with a GPU.", "ComfyUI simuleras vid start. Redigeraren är tillgänglig vid körning med en GPU.", "Der Start von ComfyUI wird simuliert. Der Editor ist bei Betrieb mit einer GPU verfügbar.", "ComfyUI:n käynnistys simuloidaan. Editori on käytettävissä GPU-ympäristössä."],
  "hf_warning": ["Hugging Face token missing. You can download public models. For restricted models, accept their terms and set HF_TOKEN.", "Hugging Face-token saknas. Offentliga modeller kan hämtas. För begränsade modeller behöver du godkänna villkoren och ange HF_TOKEN.", "Hugging-Face-Token fehlt. Öffentliche Modelle können heruntergeladen werden. Akzeptieren Sie für zugriffsbeschränkte Modelle die Bedingungen und setzen Sie HF_TOKEN.", "Hugging Face -token puuttuu. Julkisia malleja voi ladata. Rajoitettuja malleja varten hyväksy niiden käyttöehdot ja aseta HF_TOKEN."],
  "storage_heading": ["Disk space and models", "Diskutrymme och modeller", "Speicherplatz und Modelle", "Levytila ja mallit"],
  "refresh_storage": ["Refresh disk space", "Uppdatera diskutrymme", "Speicherplatz aktualisieren", "Päivitä levytila"],
  "stored_models": ["Stored models", "Lagrade modeller", "Gespeicherte Modelle", "Tallennetut mallit"],
  "eviction_label": ["Automatically remove least recently used models to make room for new downloads", "Ta automatiskt bort de modeller som inte använts på längst tid för att frigöra plats för nya hämtningar", "Am längsten nicht verwendete Modelle automatisch entfernen, um Platz für neue Downloads zu schaffen", "Poista tarvittaessa automaattisesti pisimpään käyttämättä olleita malleja uusien latausten tieltä"],
  "reserve": ["Downloads leave 10 GiB free. Pinned models are protected from deletion.", "Hämtningar lämnar 10 GiB ledigt. Fästa modeller är skyddade mot radering.", "Downloads lassen 10 GiB frei. Angeheftete Modelle sind vor dem Löschen geschützt.", "Latausten jälkeen levylle jätetään 10 GiB vapaata tilaa. Säilytettäviksi merkityt mallit on suojattu poistamiselta."],
  "environments": ["Environments", "Miljöer", "Umgebungen", "Ympäristöt"],
  "text_category": ["TEXT", "TEXT", "TEXT", "TEKSTI"],
  "vllm_desc": ["Run a language model for prompts, coding, or chat in your apps.", "Kör en språkmodell för prompter, kod eller chatt i dina appar.", "Führen Sie in Ihren Anwendungen ein Sprachmodell für Prompts, Code oder Chats aus.", "Käytä kielimallia omissa sovelluksissasi esimerkiksi kehotteisiin, koodaukseen ja keskusteluun."],
  "language_model": ["Language model", "Språkmodell", "Sprachmodell", "Kielimalli"],
  "custom_vllm": ["Custom vLLM model", "Egen vLLM-modell", "Benutzerdefiniertes vLLM-Modell", "Oma vLLM-malli"],
  "repo_placeholder": ["organization/model", "organisation/modell", "organisation/modell", "organisaatio/malli"],
  "start_vllm": ["Start vLLM", "Starta vLLM", "vLLM starten", "Käynnistä vLLM"],
  "omni_category": ["IMAGE API", "BILD-API", "BILD-API", "KUVA-API"],
  "omni_desc": ["Generate images with FLUX models through an API.", "Generera bilder med FLUX-modeller via ett API.", "Erzeugen Sie Bilder mit FLUX-Modellen über eine API.", "Luo kuvia FLUX-malleilla rajapinnan kautta."],
  "image_model": ["Image model", "Bildmodell", "Bildmodell", "Kuvamalli"],
  "custom_omni": ["Custom Omni model", "Egen Omni-modell", "Benutzerdefiniertes Omni-Modell", "Oma Omni-malli"],
  "start_omni": ["Start Omni", "Starta Omni", "Omni starten", "Käynnistä Omni"],
  "comfy_category": ["WORKFLOWS", "ARBETSFLÖDEN", "WORKFLOWS", "TYÖNKULUT"],
  "comfy_desc": ["Build and run image generation workflows in your browser.", "Bygg och kör arbetsflöden för bildgenerering i webbläsaren.", "Erstellen und starten Sie Workflows zur Bildgenerierung direkt im Browser.", "Rakenna ja suorita kuvageneroinnin työnkulkuja selaimessa."],
  "model_bundle": ["Model bundle", "Modellpaket", "Modellpaket", "Mallipaketti"],
  "start_comfy": ["Start ComfyUI", "Starta ComfyUI", "ComfyUI starten", "Käynnistä ComfyUI"],
  "open_comfy": ["Open ComfyUI ↗", "Öppna ComfyUI ↗", "ComfyUI öffnen ↗", "Avaa ComfyUI ↗"],
  "connection_title": ["API connection details", "API-anslutning", "API-Verbindungsdaten", "API-yhteystiedot"],
  "show_connections": ["Show connection details", "Visa anslutningsuppgifter", "Verbindungsdaten anzeigen", "Näytä yhteystiedot"],
  "environment": ["Environment", "Miljö", "Umgebung", "Ympäristö"],
  "chat_connection": ["vLLM · chat", "vLLM · chatt", "vLLM · Chat", "vLLM · keskustelu"],
  "image_connection": ["vLLM-Omni · images", "vLLM-Omni · bilder", "vLLM-Omni · Bilder", "vLLM-Omni · kuvat"],
  "comfy_connection": ["ComfyUI · workflows", "ComfyUI · arbetsflöden", "ComfyUI · Workflows", "ComfyUI · työnkulut"],
  "api_url": ["API URL", "API-adress", "API-URL", "API-osoite"],
  "api_key": ["API key", "API-nyckel", "API-Schlüssel", "API-avain"],
  "start_first": ["Start a model first", "Starta en modell först", "Starten Sie zuerst ein Modell", "Käynnistä ensin malli"],
  "copy_model_id": ["Copy Model ID", "Kopiera modell-ID", "Modell-ID kopieren", "Kopioi mallin tunniste"],
  "model_id": ["Model ID", "Modell-ID", "Modell-ID", "Mallin tunniste"],
  "copy_example": ["Copy example", "Kopiera exempel", "Beispiel kopieren", "Kopioi esimerkki"],
  "safe_keys": ["Only the running environment responds. Keys are specific to each environment. Share them only with trusted apps.", "Bara den miljö som körs svarar. Varje miljö har en egen nyckel. Dela den bara med betrodda appar.", "Nur die laufende Umgebung antwortet. Jede Umgebung hat einen eigenen Schlüssel. Teilen Sie ihn nur mit vertrauenswürdigen Anwendungen.", "Vain käynnissä oleva ympäristö vastaa pyyntöihin. Avaimet ovat ympäristökohtaisia. Jaa ne vain luotetuille sovelluksille."],
  "service_logs": ["Service logs and diagnostics", "Tjänsteloggar och felsökning", "Dienstprotokolle und Diagnose", "Palvelulokit ja vianmääritys"],
  "refresh_logs": ["Refresh logs", "Uppdatera loggen", "Protokolle aktualisieren", "Päivitä loki"],
  "log_prompt": ["Select an environment and refresh the logs.", "Välj en miljö och uppdatera loggen.", "Wählen Sie eine Umgebung aus und aktualisieren Sie die Protokolle.", "Valitse ympäristö ja päivitä loki."],
  "download_footnote": ["The first download may take a while. Stored models start from the cache. Wait for the current operation to finish before starting another.", "Den första hämtningen kan ta tid. Lagrade modeller startas från cachen. Vänta tills den pågående åtgärden är klar innan du startar en ny.", "Der erste Download kann eine Weile dauern. Gespeicherte Modelle starten aus dem Zwischenspeicher. Warten Sie auf den Abschluss des aktuellen Vorgangs, bevor Sie einen neuen starten.", "Ensimmäinen lataus voi kestää pitkään. Tallennetut mallit käynnistyvät välimuistista. Odota toiminnon valmistumista ennen seuraavan aloittamista."],
  "invalid_response": ["The server returned an invalid response.", "Servern returnerade ett ogiltigt svar.", "Der Server hat eine ungültige Antwort zurückgegeben.", "Palvelin palautti virheellisen vastauksen."],
  "request_failed": ["Request failed.", "Begäran misslyckades.", "Die Anfrage ist fehlgeschlagen.", "Pyyntö epäonnistui."],
  "network_error": ["Could not connect to GPU Studio.", "Det gick inte att ansluta till GPU Studio.", "Die Verbindung zu GPU Studio konnte nicht hergestellt werden.", "GPU Studioon ei saatu yhteyttä."],
  "custom_model": ["Custom Hugging Face model…", "Egen Hugging Face-modell…", "Benutzerdefiniertes Hugging-Face-Modell…", "Oma Hugging Face -malli…"],
  "custom_note": ["Use a safetensors release supported by this environment. Compatibility and memory use are not checked in advance.", "Använd en safetensors-utgåva som stöds av miljön. Kompatibilitet och minnesanvändning kontrolleras inte i förväg.", "Verwenden Sie eine von dieser Umgebung unterstützte Safetensors-Version. Kompatibilität und Speicherbedarf werden nicht vorab geprüft.", "Käytä tämän ympäristön tukemaa safetensors-julkaisua. Yhteensopivuutta ja muistinkulutusta ei tarkisteta etukäteen."],
  "phase_idle": ["Idle", "Viloläge", "Leerlauf", "Odottaa"],
  "phase_checking": ["Checking disk space", "Kontrollerar diskutrymme", "Speicherplatz wird geprüft", "Tarkistetaan levytilaa"],
  "phase_stopping": ["Stopping", "Stoppar", "Wird gestoppt", "Pysäytetään"],
  "phase_downloading": ["Downloading", "Hämtar", "Wird heruntergeladen", "Ladataan"],
  "phase_starting": ["Starting", "Startar", "Wird gestartet", "Käynnistetään"],
  "phase_ready": ["Ready", "Klar", "Bereit", "Käyttövalmis"],
  "phase_error": ["Needs attention", "Behöver åtgärdas", "Überprüfung erforderlich", "Vaatii huomiota"],
  "container_running": ["Running", "Körs", "Läuft", "Käynnissä"],
  "container_exited": ["Stopped", "Stoppad", "Gestoppt", "Pysäytetty"],
  "container_created": ["Created", "Skapad", "Erstellt", "Luotu"],
  "container_missing": ["Created on start", "Skapas vid start", "Wird beim Start erstellt", "Luodaan käynnistettäessä"],
  "container_paused": ["Paused", "Pausad", "Pausiert", "Tauolla"],
  "container_restarting": ["Restarting", "Startar om", "Wird neu gestartet", "Käynnistyy uudelleen"],
  "container_unknown": ["Unknown", "Okänd", "Unbekannt", "Tuntematon"],
  "waiting_for_model": ["No active environment", "Ingen aktiv miljö", "Keine aktive Umgebung", "Ei aktiivista ympäristöä"],
  "estimate": ["Estimate download space", "Beräkna utrymme för hämtning", "Download-Speicherbedarf schätzen", "Arvioi latauksen tilantarve"],
  "checking_files": ["Checking file sizes…", "Kontrollerar filstorlekar…", "Dateigrößen werden geprüft…", "Tarkistetaan tiedostokokoja…"],
  "estimated_copy": ["ComfyUI copy {size}", "ComfyUI-kopia {size}", "ComfyUI-Kopie {size}", "ComfyUI-kopio {size}"],
  "estimated_shortage": ["{size} more space needed.", "{size} ytterligare utrymme behövs.", "Es fehlen {size} Speicherplatz.", "Tarvitaan {size} lisää vapaata tilaa."],
  "estimated_enough": ["Enough disk space is available.", "Det finns tillräckligt med diskutrymme.", "Es ist genügend Speicherplatz verfügbar.", "Levytilaa on riittävästi."],
  "estimated_candidates": ["You can free up space by removing {models}.", "Du kan frigöra utrymme genom att ta bort {models}.", "Sie können Speicherplatz freigeben, indem Sie {models} entfernen.", "Voit vapauttaa tilaa poistamalla seuraavat mallit: {models}."],
  "estimate_download": ["Download: {size}", "Hämtning: {size}", "Download: {size}", "Lataus: {size}"],
  "disk_summary": ["{labels}: {free} free / {total} · models {models}", "{labels}: {free} ledigt / {total} · modeller {models}", "{labels}: {free} frei / {total} · Modelle {models}", "{labels}: {free} vapaana / {total} · mallit {models}"],
  "stored_active": ["In use", "Används", "In Verwendung", "Käytössä"],
  "stored_ready": ["Ready", "Klar", "Bereit", "Valmis"],
  "stored_partial": ["Partial", "Ofullständig", "Unvollständig", "Keskeneräinen"],
  "stored_unknown": ["Unchecked", "Inte kontrollerad", "Ungeprüft", "Tarkistamatta"],
  "used_on": ["Last used {date}", "Senast använd {date}", "Zuletzt verwendet: {date}", "Viimeksi käytetty {date}"],
  "protected": ["Protected", "Skyddad", "Geschützt", "Suojattu"],
  "cache_size": ["Cache {size}", "Cache {size}", "Cache {size}", "Välimuisti {size}"],
  "unpin": ["Unpin", "Lossa", "Anheftung lösen", "Poista säilytysmerkintä"],
  "pin": ["Keep model", "Behåll modellen", "Modell behalten", "Säilytä malli"],
  "delete_weights": ["Delete model weights", "Ta bort modellvikter", "Modellgewichte löschen", "Poista mallipainot"],
  "confirm_delete": ["Delete downloaded revisions and managed copies of {repo}? About {size} will be freed.", "Ta bort hämtade versioner och hanterade kopior av {repo}? Ungefär {size} frigörs.", "Heruntergeladene Revisionen und verwaltete Kopien von {repo} löschen? Dadurch werden etwa {size} frei.", "Poistetaanko mallin {repo} ladatut revisiot ja hallinnan mallikopiot? Levytilaa vapautuu arviolta {size}."],
  "empty_cache": ["There are no models in the cache.", "Det finns inga modeller i cachen.", "Im Cache sind keine Modelle vorhanden.", "Välimuistissa ei ole malleja."],
  "other_comfy": ["Other ComfyUI models take up {size}.", "Andra ComfyUI-modeller tar upp {size}.", "Andere ComfyUI-Modelle belegen {size}.", "Muut ComfyUI-mallit vievät {size} levytilaa."],
  "last_removed": ["Last removed: {repo}.", "Senast borttagen: {repo}.", "Zuletzt entfernt: {repo}.", "Viimeksi poistettu: {repo}."],
  "last_evicted": ["Last removed automatically: {repo}.", "Senast automatiskt borttagen: {repo}.", "Zuletzt automatisch entfernt: {repo}.", "Viimeksi poistettu automaattisesti: {repo}."],
  "context_limit": ["Context limit: {tokens} tokens", "Kontextgräns: {tokens} token", "Kontextlimit: {tokens} Tokens", "Kontekstiraja: {tokens} tokenia"],
  "chat_example": ["Hello! Write a short greeting.", "Hej! Skriv en kort hälsning.", "Hallo! Schreibe eine kurze Begrüßung.", "Hei! Kirjoita lyhyt tervehdys."],
  "image_example": ["A small wooden cabin in a forest", "En liten trästuga i en skog", "Eine kleine Holzhütte in einem Wald", "Pieni puumökki metsässä"],
  "chat_help": ["In Cline, for example, select the OpenAI-compatible provider and enter the API URL, API key, and Model ID shown above.", "Välj exempelvis en OpenAI-kompatibel leverantör i Cline och ange API-adressen, API-nyckeln och modell-ID:t ovan.", "Wählen Sie beispielsweise in Cline den OpenAI-kompatiblen Anbieter aus und tragen Sie die oben angezeigten Werte für API-URL, API-Schlüssel und Modell-ID ein.", "Valitse esimerkiksi Clinessa OpenAI-yhteensopiva palveluntarjoaja ja syötä yllä näkyvä API-osoite, API-avain ja mallin tunniste (Model ID)."],
  "image_help": ["Image generation uses the images/generations endpoint. Your client must support this endpoint.", "Bildgenerering använder slutpunkten images/generations. Din klient måste stödja den slutpunkten.", "Die Bildgenerierung verwendet den Endpunkt images/generations. Ihr Client muss diesen Endpunkt unterstützen.", "Kuvagenerointi käyttää images/generations-rajapintaa. Asiakasohjelman on tuettava tätä rajapintaa."],
  "comfy_help": ["Open ComfyUI using the link above. Select the downloaded model in your workflow’s loader node. Submit API workflows to /comfy/prompt.", "Öppna ComfyUI via länken ovan. Välj den hämtade modellen i arbetsflödets laddningsnod. Skicka API-arbetsflöden till /comfy/prompt.", "Öffnen Sie ComfyUI über den obigen Link. Wählen Sie das heruntergeladene Modell im Ladeknoten Ihres Workflows aus. Senden Sie API-Workflows an /comfy/prompt.", "Avaa ComfyUI yllä olevasta linkistä. Valitse ladattu malli työnkulun lataussolmussa. Lähetä API-työnkulut osoitteeseen /comfy/prompt."],
  "hide_connections": ["Hide connection details", "Dölj anslutningsuppgifter", "Verbindungsdaten ausblenden", "Piilota yhteystiedot"],
  "model_id_selected": ["Model ID selected. Copy with Ctrl+C / Cmd+C.", "Modell-ID markerat. Kopiera med Ctrl+C / Cmd+C.", "Modell-ID ausgewählt. Kopieren Sie sie mit Strg+C / Cmd+C.", "Mallin tunniste valittu. Kopioi näppäinyhdistelmällä Ctrl+C tai Cmd+C."],
  "model_id_copied": ["Model ID copied.", "Modell-ID kopierat.", "Modell-ID kopiert.", "Mallin tunniste kopioitu."],
  "example_selected": ["Example selected. Copy with Ctrl+C / Cmd+C.", "Exemplet markerat. Kopiera med Ctrl+C / Cmd+C.", "Beispiel ausgewählt. Kopieren Sie es mit Strg+C / Cmd+C.", "Esimerkki valittu. Kopioi näppäinyhdistelmällä Ctrl+C tai Cmd+C."],
  "model_qwen_small": ["Qwen2.5 1.5B Instruct · first test", "Qwen2.5 1.5B Instruct · första testet", "Qwen2.5 1.5B Instruct · erster Test", "Qwen2.5 1.5B Instruct · ensimmäinen testi"],
  "model_flux2_dev": ["FLUX.2 dev · memory-intensive", "FLUX.2 dev · högt minnesbehov", "FLUX.2 dev · hoher Speicherbedarf", "FLUX.2 dev · suuri muistintarve"],
  "note_qwen_small": ["Small model for testing API connections and environment switching.", "Liten modell för att testa API-anslutningar och byte av miljö.", "Kleines Modell zum Testen der API-Verbindung und des Umgebungswechsels.", "Pieni malli API-yhteyksien ja ympäristöjen vaihdon testaamiseen."],
  "note_qwen_coder": ["Large coding model. vLLM adjusts the long YaRN context to fit GPU memory.", "Stor kodmodell. vLLM anpassar den långa YaRN-kontexten till GPU-minnet.", "Großes Modell für Programmieraufgaben. vLLM passt den langen YaRN-Kontext an den GPU-Speicher an.", "Suuri koodausmalli. vLLM sovittaa pitkän YaRN-kontekstin GPU-muistiin."],
  "note_flux_schnell": ["Text to image. Use this model for your first Omni test.", "Text till bild. Använd modellen för ditt första Omni-test.", "Text zu Bild. Verwenden Sie dieses Modell für Ihren ersten Omni-Test.", "Luo kuvia tekstistä. Käytä tätä mallia ensimmäiseen Omni-testiin."],
  "note_flux_dev": ["Accept the model terms on Hugging Face and set HF_TOKEN.", "Godkänn modellvillkoren på Hugging Face och ange HF_TOKEN.", "Akzeptieren Sie die Modellbedingungen auf Hugging Face und setzen Sie HF_TOKEN.", "Hyväksy mallin käyttöehdot Hugging Facessa ja aseta HF_TOKEN."],
  "note_flux2_dev": ["High memory requirements; operation on a 96 GB GPU is unverified. A custom offloading configuration may be needed.", "Högt minnesbehov. Användning på en GPU med 96 GB har inte verifierats. En egen avlastningskonfiguration kan behövas.", "Hoher Speicherbedarf. Der Betrieb auf einer GPU mit 96 GB wurde bisher nicht verifiziert. Eine angepasste Offloading-Konfiguration kann erforderlich sein.", "Malli tarvitsee paljon muistia. Toimivuutta 96 Gt:n GPU:lla ei ole varmistettu. Osa mallista saatetaan joutua siirtämään keskusmuistiin erillisillä asetuksilla."],
  "note_flux_schnell_fp8": ["Select flux1-schnell-fp8.safetensors in ComfyUI’s Load Checkpoint node. Encoders and VAE are included.", "Välj flux1-schnell-fp8.safetensors i noden Load Checkpoint i ComfyUI. Kodare och VAE ingår.", "Wählen Sie flux1-schnell-fp8.safetensors im Knoten Load Checkpoint von ComfyUI aus. Encoder und VAE sind enthalten.", "Valitse ComfyUI:n Load Checkpoint -solmussa flux1-schnell-fp8.safetensors. Enkooderit ja VAE sisältyvät pakettiin."],
  "note_flux_dev_fp8": ["Select flux1-dev-fp8.safetensors in the Load Checkpoint node. The model terms also apply to this version.", "Välj flux1-dev-fp8.safetensors i noden Load Checkpoint. Modellvillkoren gäller även denna version.", "Wählen Sie flux1-dev-fp8.safetensors im Knoten Load Checkpoint aus. Die Modellbedingungen gelten auch für diese Version.", "Valitse Load Checkpoint -solmussa flux1-dev-fp8.safetensors. Mallin käyttöehdot koskevat myös tätä versiota."],
  "select_environment": ["Select an environment and model.", "Välj en miljö och modell.", "Wählen Sie eine Umgebung und ein Modell aus.", "Valitse ympäristö ja malli."],
  "checking_disk_space": ["Checking the disk space required by the model…", "Kontrollerar hur mycket diskutrymme modellen behöver…", "Der Speicherbedarf des Modells wird geprüft…", "Tarkistetaan mallin tarvitsemaa levytilaa…"],
  "stopping_environment": ["Stopping the previous environment…", "Stoppar den föregående miljön…", "Die vorherige Umgebung wird gestoppt…", "Pysäytetään edellinen ympäristö…"],
  "initial_check_failed": ["Could not check the initial container state.", "Det gick inte att kontrollera containrarnas ursprungliga tillstånd.", "Der Ausgangszustand der Container konnte nicht geprüft werden.", "Konttien alkutilan tarkistus epäonnistui."],
  "environments_stopped": ["All environments stopped.", "Alla miljöer är stoppade.", "Alle Umgebungen sind gestoppt.", "Kaikki ympäristöt on pysäytetty."],
  "preparing_download": ["Preparing the environment and model download…", "Förbereder miljön och modellhämtningen…", "Die Umgebung und der Modelldownload werden vorbereitet…", "Valmistellaan ympäristöä ja mallin latausta…"],
  "starting_model": ["Loading the model onto the GPU and waiting for the service…", "Laddar modellen på grafikprocessorn. Väntar på tjänsten…", "Das Modell wird auf die GPU geladen. Der Dienst wird erwartet…", "Ladataan malli GPU:lle ja odotetaan palvelun vastausta…"],
  "environment_ready": ["The environment is ready.", "Miljön är klar.", "Die Umgebung ist bereit.", "Ympäristö on käyttövalmis."],
  "operation_failed": ["The operation failed. Check the error and service log.", "Åtgärden misslyckades. Kontrollera felet och tjänsteloggarna.", "Der Vorgang ist fehlgeschlagen. Prüfen Sie die Fehlermeldung und die Dienstprotokolle.", "Toiminto epäonnistui. Tarkista virhe ja palveluloki."],
  "downloading_image": ["Downloading Docker image {image}…", "Hämtar Docker-avbildningen {image}…", "Docker-Image {image} wird heruntergeladen…", "Ladataan Docker-levykuvaa {image}…"],
  "downloading_file": ["Downloading file {current}/{total}: {name}…", "Hämtar fil {current}/{total}: {name}…", "Datei {current}/{total} wird heruntergeladen: {name}…", "Ladataan tiedostoa {current}/{total}: {name}…"],
  "demo_download": ["Preview: simulating a model download. No files are downloaded.", "Förhandsvisning: Modellhämtningen simuleras. Inga filer hämtas.", "Vorschau: Der Modelldownload wird simuliert. Es werden keine Dateien heruntergeladen.", "Esikatselu simuloi mallin latausta. Tiedostoja ei ladata."],
  "environment_stopped": ["The model service stopped. Check the log.", "Modelltjänsten har stoppats. Kontrollera loggen.", "Der Modelldienst wurde gestoppt. Prüfen Sie das Protokoll.", "Mallipalvelu pysähtyi. Tarkista loki."],
  "multiple_environments": ["Several environments are running. Stop them all before continuing.", "Flera miljöer körs samtidigt. Stoppa alla innan du fortsätter.", "Mehrere Umgebungen laufen gleichzeitig. Stoppen Sie sie alle, bevor Sie fortfahren.", "Useita ympäristöjä on käynnissä. Pysäytä ne kaikki ennen jatkamista."],
  "unknown_environment": ["Unknown environment.", "Okänd miljö.", "Unbekannte Umgebung.", "Tuntematon ympäristö."],
  "comfy_uses_packages": ["ComfyUI uses model packages.", "ComfyUI använder fördefinierade modellpaket.", "ComfyUI verwendet vordefinierte Modellpakete.", "ComfyUI käyttää mallipaketteja."],
  "select_model": ["Select a model from the list.", "Välj en modell i listan.", "Wählen Sie ein Modell aus der Liste aus.", "Valitse malli luettelosta."],
  "operation_busy": ["The previous operation is still in progress.", "Vänta tills den pågående åtgärden är klar.", "Warten Sie, bis der laufende Vorgang abgeschlossen ist.", "Edellinen toiminto on vielä kesken."],
  "storage_unavailable": ["Model storage management is available in GPU installations.", "Modellagring kan hanteras i GPU-installationer.", "Die Verwaltung des Modellspeichers steht in GPU-Installationen zur Verfügung.", "Mallien levytilanhallinta on käytettävissä GPU-asennuksessa."],
  "stop_failed": ["Could not switch environments because {project} did not stop.", "Det gick inte att byta miljö eftersom {project} inte stoppades.", "Die Umgebung konnte nicht gewechselt werden, da {project} nicht gestoppt wurde.", "Ympäristöä ei voitu vaihtaa, koska {project} ei pysähtynyt."],
  "missing_comfy_image": ["The ComfyUI image is missing. Complete the installation.", "ComfyUI:s containeravbildning saknas. Slutför installationen.", "Das ComfyUI-Container-Image fehlt. Schließen Sie die Installation ab.", "ComfyUI:n Docker-levykuva puuttuu. Viimeistele asennus."],
  "model_metadata_unavailable": ["Could not retrieve file metadata for {repo}.", "Det gick inte att läsa filinformationen för {repo}.", "Die Dateimetadaten für {repo} konnten nicht gelesen werden.", "Mallin {repo} tiedostotietoja ei saatu."],
  "invalid_repo_path": ["Repository {repo} contains an invalid file path.", "Ogiltig sökväg i modellagret {repo}.", "Ungültiger Pfad im Modell-Repository {repo}.", "Repositoriossa {repo} on virheellinen tiedostopolku."],
  "file_size_unavailable": ["Could not determine the size of {name}. The download was skipped.", "Det gick inte att fastställa storleken på {name}. Hämtningen avbröts.", "Die Größe von {name} konnte nicht ermittelt werden. Der Download wurde übersprungen.", "Tiedoston {name} kokoa ei saatu selville. Latausta ei aloitettu."],
  "model_file_missing": ["Model file {name} was missing from {repo}.", "Filen {name} saknas i {repo}.", "Die Datei {name} fehlt in {repo}.", "Mallitiedostoa {name} ei löytynyt repositoriosta {repo}."],
  "empty_comfy_package": ["The ComfyUI package has no model files.", "ComfyUI-paketet är tomt.", "Das ComfyUI-Paket ist leer.", "ComfyUI-paketissa ei ole mallitiedostoja."],
  "missing_weights": ["The model has no safetensors weights. Select a supported release.", "Modellen har inga Safetensors-vikter. Välj en utgåva som stöds.", "Das Modell enthält keine Safetensors-Gewichte. Wählen Sie eine unterstützte Version aus.", "Mallissa ei ole safetensors-painoja. Valitse tuettu julkaisu."],
  "invalid_comfy_temp_path": ["The temporary path for the ComfyUI model is invalid.", "Ogiltig temporär hämtningssökväg för ComfyUI.", "Ungültiger temporärer Download-Pfad für ComfyUI.", "ComfyUI-mallin väliaikainen polku on virheellinen."],
  "invalid_comfy_download_marker": ["The ComfyUI model download marker is invalid.", "Ogiltig hämtningsmarkör för ComfyUI.", "Ungültige Download-Markierung für ComfyUI.", "ComfyUI-mallin latausmerkintä on virheellinen."],
  "model_exit": ["The model process stopped during startup. Check the log.", "Modellprocessen avslutades under starten. Kontrollera loggen.", "Der Modellprozess wurde beim Start beendet. Prüfen Sie das Protokoll.", "Malliprosessi pysähtyi käynnistyksen aikana. Tarkista loki."],
  "startup_timeout": ["Startup timed out. Check the log and START_TIMEOUT.", "Starten tog för lång tid. Kontrollera loggen och START_TIMEOUT.", "Der Start hat zu lange gedauert. Prüfen Sie das Protokoll und START_TIMEOUT.", "Käynnistyksen aikaraja ylittyi. Tarkista loki ja START_TIMEOUT-asetus."],
  "demo_download_failed": ["Preview test error: the model download failed.", "Testfel i förhandsvisningen: modellhämtningen misslyckades.", "Testfehler in der Vorschau: Der Modelldownload ist fehlgeschlagen.", "Esikatselun testivirhe: mallin lataus epäonnistui."],
  "invalid_repo": ["Enter a Hugging Face model as organization/model.", "Ange ett Hugging Face-modell-ID i formatet organisation/modell.", "Geben Sie eine Hugging-Face-Modell-ID im Format Organisation/Modell ein.", "Anna Hugging Face -mallin tunniste muodossa organisaatio/malli."],
  "invalid_model_id": ["Invalid model ID.", "Ogiltigt modell-ID.", "Ungültige Modell-ID.", "Virheellinen mallin tunniste."],
  "model_not_cached": ["The model was not found in the cache.", "Modellen finns inte i cachen.", "Das Modell befindet sich nicht im Cache.", "Mallia ei löytynyt välimuistista."],
  "invalid_comfy_target": ["The destination path for the ComfyUI model is invalid.", "Ogiltig målsökväg för ComfyUI.", "Ungültiger Zielpfad für ComfyUI.", "ComfyUI-mallin kohdepolku on virheellinen."],
  "model_cannot_delete": ["The model cannot be deleted. Check its status and whether it is pinned.", "Modellen kan inte tas bort. Kontrollera dess status och om den är fäst.", "Das Modell kann nicht gelöscht werden. Prüfen Sie seinen Status und ob es angeheftet ist.", "Mallia ei voi poistaa. Tarkista mallin tila ja säilytysmerkintä."],
  "model_cannot_evict": ["Automatic deletion requires a recognized, complete model.", "Automatisk borttagning kräver en identifierad och fullständigt hämtad modell.", "Zum automatischen Entfernen muss das Modell erkannt und vollständig heruntergeladen sein.", "Vain tunnistetun ja kokonaan ladatun mallin voi poistaa automaattisesti."],
  "disk_full": ["Insufficient disk space. The download needs {shortage} GiB more (including the 10 GiB reserve).", "Det finns inte tillräckligt med diskutrymme. Hämtningen behöver {shortage} GiB till (inklusive reserven på 10 GiB).", "Nicht genug Speicherplatz. Für den Download fehlen {shortage} GiB (einschließlich der Reserve von 10 GiB).", "Levytila ei riitä. Lataus tarvitsee {shortage} GiB lisää tilaa, mukaan lukien 10 GiB varatilaa."],
  "login_required": ["Sign in.", "Logga in för att fortsätta.", "Melden Sie sich an, um fortzufahren.", "Kirjaudu sisään."],
  "invalid_csrf": ["Invalid CSRF token. Refresh the page.", "Ogiltig säkerhetstoken. Ladda om sidan.", "Das Sicherheitstoken ist ungültig. Laden Sie die Seite neu.", "Virheellinen CSRF-tunniste. Päivitä sivu."],
  "login_rate_limit": ["Too many sign-in attempts. Try again in {seconds} seconds.", "För många inloggningsförsök. Försök igen om {seconds} s.", "Zu viele Anmeldeversuche. Versuchen Sie es in {seconds} s erneut.", "Liian monta kirjautumisyritystä. Yritä uudelleen {seconds} sekunnin kuluttua."],
  "login_overloaded": ["Sign-in is busy. Try again in a moment.", "Inloggningen är överbelastad. Försök igen om en stund.", "Der Anmeldedienst ist ausgelastet. Versuchen Sie es in Kürze erneut.", "Kirjautuminen on ruuhkautunut. Yritä hetken kuluttua uudelleen."],
  "invalid_password": ["Incorrect password.", "Fel lösenord.", "Falsches Passwort.", "Virheellinen salasana."],
  "demo_service_unavailable": ["The preview has no live model service or ComfyUI editor.", "Modelltjänsterna och ComfyUI-redigeraren är inte tillgängliga i förhandsvisningen.", "Modelldienste und der ComfyUI-Editor sind in der Vorschau nicht verfügbar.", "Esikatselussa ei ole toimivaa mallipalvelua eikä ComfyUI-editoria."],
  "environment_not_ready": ["The selected environment is still preparing.", "Den valda miljön är inte klar än.", "Die ausgewählte Umgebung ist noch nicht bereit.", "Valittu ympäristö on vielä käynnistymässä."],
  "upstream_unreachable": ["Could not connect to the model service.", "Det gick inte att ansluta till modelltjänsten.", "Der Modelldienst ist nicht erreichbar.", "Mallipalveluun ei saatu yhteyttä."],
  "invalid_api_key": ["Invalid API key.", "Ogiltig API-nyckel.", "Ungültiger API-Schlüssel.", "Virheellinen API-avain."],
  "same_origin_required": ["Only same-origin requests are allowed.", "Endast förfrågningar från samma ursprung är tillåtna.", "Nur Anfragen vom selben Ursprung sind zulässig.", "Pyynnöt sallitaan vain samasta alkuperästä."],
};

const languageStorageKey = "gpu-studio-language";
let language = "en";

function translate(key, params = {}, fallback = key) {
  const template = Object.hasOwn(messages, key) ? messages[key][languageColumns[language]] : null;
  if (!template) return fallback;
  return template.replace(/\{(\w+)\}/g, (match, name) => {
    const value = params?.[name];
    return typeof value === "number" ? value.toLocaleString(language) : value ?? match;
  });
}

function setLanguage(value) {
  language = Object.hasOwn(languageColumns, value) ? value : "en";
  document.documentElement.lang = language;
  document.querySelector("#language").value = language;
  for (const element of document.querySelectorAll("[data-i18n]")) {
    element.textContent = translate(element.dataset.i18n);
  }
  for (const attribute of ["aria-label", "placeholder"]) {
    for (const element of document.querySelectorAll(`[data-i18n-${attribute}]`)) {
      element.setAttribute(attribute, translate(element.getAttribute(`data-i18n-${attribute}`)));
    }
  }
}

function storedLanguage() {
  try { return localStorage.getItem(languageStorageKey); }
  catch { return "en"; }
}

function saveLanguage(value) {
  setLanguage(value);
  try { localStorage.setItem(languageStorageKey, language); }
  catch { /* The preference remains active when storage is disabled. */ }
}

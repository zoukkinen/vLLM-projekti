# Mallien valinta ja laajentaminen

Malliluettelo on tiedostossa `config/models.json`. Käyttöliittymä antaa vLLM:lle ja Omnille myös vapaan `organisaatio/malli`-kentän. Se hyväksyy vain Hugging Face -mallitunnisteen, ei komentoriviargumentteja, paikallispolkuja tai mielivaltaista latausosoitetta.

Vapaa tunniste ei takaa yhteensopivuutta. Tässä aloituspaketissa ladataan safetensors-painot ja tavalliset konfiguraatio-/tokenizer-tiedostot. GGUF-julkaisut, pelkät `.bin`-painot ja `trust_remote_code`-mallit eivät kuulu automaattiseen latauspolkuun. Käytä ensin luettelon pieniä malleja ja laajenna vasta toimivan peruskokeen jälkeen.

## vLLM

Ensimmäinen malli on `Qwen/Qwen2.5-1.5B-Instruct`; toinen valinta on `Qwen/Qwen2.5-Coder-32B-Instruct`. Malli ladataan kiinteään Hugging Face -snapshotiin, jonka polku annetaan vLLM:lle. Asiakasohjelman `model`-kenttään tulee silti alkuperäinen repo-tunniste.

Oletuskonteksti on `MAX_MODEL_LEN=8192` ja muistiosuus `GPU_MEMORY_UTILIZATION=0.90`. Muistiosuus ei varmista, että painot mahtuvat GPU:lle. Mallikohtainen kvantisointimuoto ja arkkitehtuuri on tarkistettava käytetyn vLLM-version [tuettujen mallien](https://docs.vllm.ai/en/stable/models/supported_models/) ja [kvantisointiohjeiden](https://docs.vllm.ai/en/stable/features/quantization/) avulla.

Asiakkaan 72B- ja 70B-FP8-ehdotuksille ei ole vielä valittu tarkkaa painojulkaisua. Niitä ei esitetä luettelossa varmennettuina valintoina. Myöskään mallin painojen koko ei sisällä KV-välimuistia ja muita ajonaikaisia varauksia.

## vLLM-Omni

Luettelossa ovat FLUX.1 schnell, FLUX.1 dev ja FLUX.2 dev. Käynnistys on `vllm serve <snapshot> --omni ...`, omassa virallisessa Omni-imagessa. [Asennusohje](https://docs.vllm.ai/projects/vllm-omni/en/stable/getting_started/installation/gpu/) määrittelee imagen ja sen CLI:n; [malliluettelo](https://docs.vllm.ai/projects/vllm-omni/en/latest/models/supported_models/) kertoo tuetuista toteutuksista.

FLUX.2 dev on raskas kokeilu. Tässä paketissa ei ole automaattista CPU-offloadia, kvantisointia tai mallikohtaisia deploy-konfiguraatioita. Käynnistys voi epäonnistua 96 GB:n GPU:lla. Käyttöliittymä näyttää virheen ja pysäyttää epäonnistuneen kontin.

Rajoitetun repositorion käyttö edellyttää, että hyväksyt ehdot mallin Hugging Face -sivulla omalla tunnuksellasi ja asetat saman tunnuksen read-tokenin `.env`:n `HF_TOKEN`-kenttään. Hallinta ei hyväksy ehtoja puolestasi. Tarkista myös kuvageneroinnin API:n parametrit käytetyn mallin ohjeista.

## ComfyUI

Paketit lataavat Comfy-Org:n FP8-checkpointit [Schnell-repositoriosta](https://huggingface.co/Comfy-Org/Flux-1-Schnell) ja [Dev-repositoriosta](https://huggingface.co/Comfy-Org/Flux-1-Dev). Painot asennetaan `models/checkpoints`-hakemistoon. Valitse vastaava tiedosto ComfyUI:n `Load Checkpoint` -solmussa ja käytä sille sopivaa FLUX-työnkulkua. Hallinnan valinta valmistelee tiedoston; se ei muokkaa avoinna olevaa työnkulkua.

Uuden paketin esimerkki:

```json
{
  "id": "oma-paketti",
  "name": "Oma ComfyUI-mallipaketti",
  "note": "Kerro sopiva työnkulku ja lataussolmut.",
  "files": [
    {
      "repo": "organisaatio/malli",
      "revision": "HUGGING_FACE_COMMIT",
      "file": "split_files/diffusion_models/model.safetensors",
      "target": "diffusion_models/model.safetensors"
    }
  ]
}
```

Listaa samalla tavalla kaikki tarvittavat tekstienkooderit ja VAE. `target` on suhteellinen polku ComfyUI:n mallihakemiston sisällä. Luettelon muutos vaatii hallintakontin uudelleenrakennuksen. FLUX.2-paketti lisätään, kun tarkka malliosien yhdistelmä ja työnkulku on testattu.

TRELLIS.2:ta tai sen ComfyUI-lisäosaa ei vielä asenneta tähän imageen. Sen [virallinen toteutus](https://github.com/microsoft/TRELLIS.2) ja Blackwellin riippuvuudet testataan erillisessä jatkovaiheessa. Ensimmäinen teksti → kuva → 3D → Blender -kokonaisuus ei siten ole vielä valmis tällä aloituspaketilla.

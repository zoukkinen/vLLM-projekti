#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

usage() {
    cat <<'EOF'
GPU Studio — Ubuntu 22.04/24.04/26.04 LTS, x86_64

Paikallinen paketti: sudo bash install.sh
Ilman GPU:ta:        sudo bash install.sh --cpu-test
CPU-testistä GPU:lle: sudo bash install.sh --from-cpu-test
Paketti verkosta:   sudo bash install.sh --source HTTPS_TAR_GZ --sha256 SHA256

  --source URL       Lataa julkinen lähdepaketti (HTTPS, tar.gz).
  --sha256 HASH      Lähdepaketin SHA-256; pakollinen --source-valinnalle.
  --cpu-test         Hallinta simuloiduilla mallipalveluilla; ei GPU:ta tai malliajoa.
  --from-cpu-test    Siirrä /opt/gpu-starter-cpu:n asetukset GPU-asennukseen.
  --directory PATH   Asennuskansio (/opt/gpu-starter tai /opt/gpu-starter-cpu).
  --help             Näytä tämä ohje. Ei muuta järjestelmää.

Asentaa Docker Enginen, Compose-liitännäisen ja NVIDIA Container Toolkitin.
Rakentaa ComfyUI:n, lataa kaksi mallipalveluimagea ja luo kolme pysäytettyä
GPU-ympäristöä. Käynnistää vain salasanalla suojatun hallinnan porttiin 80.
Toimiva NVIDIA-ajuri on ennakkoehto. Skripti ei asenna ajuria tai käynnistä
palvelinta uudelleen. Dockerin runtime-asetus voi vaatia Dockerin restartin.
CPU-testitila asentaa vain Dockerin ja hallinnan. Se ei asenna NVIDIA-työkaluja,
lataa mallipainoja tai rakenna oikeita vLLM-, Omni- ja ComfyUI-ympäristöjä.
EOF
}

source_url=""
checksum=""
install_dir=""
cpu_test=false
from_cpu_test=false
cpu_dir=/opt/gpu-starter-cpu
while (($#)); do
    case "$1" in
        --source|--sha256|--directory)
            (($# >= 2)) || { echo "Puuttuva arvo: $1" >&2; exit 1; }
            case "$1" in
                --source) source_url=$2 ;;
                --sha256) checksum=$2 ;;
                --directory) install_dir=$2 ;;
            esac
            shift 2 ;;
        --help|-h) usage; exit 0 ;;
        --cpu-test) cpu_test=true; shift ;;
        --from-cpu-test) from_cpu_test=true; shift ;;
        *) echo "Tuntematon valinta: $1" >&2; exit 1 ;;
    esac
done
if [[ -z $install_dir ]]; then
    if $cpu_test; then
        install_dir=/opt/gpu-starter-cpu
    else
        install_dir=/opt/gpu-starter
    fi
fi

[[ $EUID -eq 0 ]] || { echo "Suorita sudo bash install.sh" >&2; exit 1; }
[[ -f /etc/os-release ]] || exit 1
# Ubuntu toimittaa tämän tiedoston osana käyttöjärjestelmää.
# shellcheck disable=SC1091
. /etc/os-release
[[ $ID == ubuntu && ${VERSION_ID} =~ ^(22.04|24.04|26.04)$ ]] || {
    echo "Tämä asennin tukee Ubuntu 22.04/24.04/26.04 LTS -palvelinta." >&2; exit 1;
}
[[ $(uname -m) == x86_64 ]] || { echo "Tämä paketti on tarkoitettu x86_64-palvelimelle." >&2; exit 1; }
[[ $install_dir =~ ^/[a-zA-Z0-9/_-]+$ && $install_dir != / ]] || { echo "Virheellinen asennuspolku." >&2; exit 1; }
install_dir=$(realpath -m -- "$install_dir")
[[ $install_dir != / ]] || { echo "Virheellinen asennuspolku." >&2; exit 1; }
if $from_cpu_test; then
    if $cpu_test || [[ $install_dir == "$(realpath -m -- "$cpu_dir")" ]]; then
        echo "--from-cpu-test tarvitsee erillisen GPU-asennuskansion." >&2
        exit 1
    fi
    if [[ ! -f $cpu_dir/compose.cpu.yaml || ! -f $cpu_dir/.env || -L $cpu_dir/.env ]]; then
        echo "CPU-testiasennuksen määritykset puuttuvat: $cpu_dir" >&2
        exit 1
    fi
    exec 9<"$cpu_dir/compose.cpu.yaml"
    flock -n 9 || { echo "CPU-testiasennuksen päivitys on jo käynnissä." >&2; exit 1; }
fi
if [[ -n $source_url ]]; then
    [[ $source_url == https://* && $checksum =~ ^[a-fA-F0-9]{64}$ ]] || {
        echo "Verkkopaketti tarvitsee HTTPS-osoitteen ja --sha256-tarkistussumman." >&2; exit 1;
    }
fi
if ! $cpu_test && { ! command -v nvidia-smi >/dev/null || ! nvidia-smi >/dev/null; }; then
    echo "Toimiva NVIDIA-ajuri puuttuu. Asenna GPU:lle sopiva ajuri palveluntarjoajan ohjeella ja aja asennin uudelleen." >&2
    exit 1
fi

echo "[1/7] Esitarkistus ja asennustiedostot"
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl gnupg python3 tar
work_dir=$(mktemp -d)
cutover=false
cpu_was_running=false
cpu_compose=(docker compose --project-directory "$cpu_dir" --env-file "$cpu_dir/.env" -f "$cpu_dir/compose.cpu.yaml")
cleanup() {
    local status=$?
    if ((status != 0)) && $cutover; then
        echo "GPU-hallinnan käynnistys epäonnistui. Palautetaan aiempi tila." >&2
        if ! "${compose[@]}" stop launcher; then
            echo "GPU-hallinnan pysäytys epäonnistui. Tarkista konttien tila." >&2
        fi
        if $cpu_was_running && ! "${cpu_compose[@]}" start launcher; then
            echo "CPU-testihallinnan palautus epäonnistui. Tarkista konttien tila." >&2
        fi
    fi
    rm -rf "$work_dir"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if [[ -n $source_url ]]; then
    curl --proto '=https' --proto-redir '=https' -fSL --retry 3 "$source_url" -o "$work_dir/package.tar.gz"
    printf '%s  %s\n' "$checksum" "$work_dir/package.tar.gz" | sha256sum --check --status || {
        echo "Paketin SHA-256 ei täsmää." >&2; exit 1;
    }
    # Python 3.10/3.12/3.14: hyväksytään vain tiedostot ja hakemistot, ei linkkejä.
    python3 - "$work_dir/package.tar.gz" "$work_dir/source" <<'PY'
import pathlib, sys, tarfile
root = pathlib.Path(sys.argv[2])
root.mkdir()
with tarfile.open(sys.argv[1]) as archive:
    for member in archive.getmembers():
        path = pathlib.PurePosixPath(member.name)
        if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):
            raise SystemExit('Paketissa on kielletty polku tai linkki.')
    archive.extractall(root, filter='data') if sys.version_info >= (3, 12) else archive.extractall(root)
PY
    mapfile -t roots < <(find "$work_dir/source" -name compose.yaml -type f)
    [[ ${#roots[@]} -eq 1 ]] || { echo "Paketista ei löytynyt yksikäsitteistä projektia." >&2; exit 1; }
    package_dir=$(dirname "${roots[0]}")
else
    package_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
    [[ -f $package_dir/compose.yaml ]] || { echo "Lataa koko projekti tai käytä --source-valintaa." >&2; exit 1; }
fi
if [[ -d $install_dir && $package_dir != "$install_dir" ]] && [[ -n $(ls -A "$install_dir") ]]; then
    echo "Kohdekansio ei ole tyhjä. Päivitys: katso docs/operations.md. Asennin ei ylikirjoita nykyistä asennusta." >&2
    exit 1
fi
install -d -m 0700 "$install_dir"
if [[ $package_dir != "$install_dir" ]]; then
    # Julkiseen pakettiin kuuluvat vain luetellut lähdetiedostot.
    for entry in compose.yaml compose.cpu.yaml requirements.txt requirements-dev.txt containers src config scripts docs README.md .env.example .dockerignore .gitignore; do
        cp -R "$package_dir/$entry" "$install_dir/"
    done
    cp "$package_dir/install.sh" "$install_dir/"
    # Olemassa olevan paikallisen .env:n asetukset säilytetään, tiedostoa ei tulosteta.
    if ! $from_cpu_test && [[ -f $package_dir/.env && -z $source_url ]]; then
        install -m 0600 "$package_dir/.env" "$install_dir/.env"
    fi
fi
cd "$install_dir"
if $from_cpu_test && [[ ! -e .env && ! -L .env ]]; then
    install -m 0600 "$cpu_dir/.env" .env
fi
python3 scripts/init_env.py .
compose=(docker compose)
if $cpu_test; then
    compose+=(-f compose.cpu.yaml)
fi

echo "[2/7] Docker Engine ja Compose"
if ! command -v docker >/dev/null; then
    for conflict in docker.io docker-compose docker-compose-v2 podman-docker containerd runc; do
        if [[ $(dpkg-query -W -f='${Status}' "$conflict" 2>/dev/null || true) == 'install ok installed' ]]; then
            echo "Ristiriitainen paketti $conflict. Selvitä olemassa oleva konttiympäristö ennen asennusta." >&2; exit 1
        fi
    done
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
    apt-get update
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker
docker info >/dev/null
docker compose version --short | python3 -c 'import re,sys; v=tuple(map(int,re.search(r"(\d+)\.(\d+)",sys.stdin.read()).groups())); assert v >= (2,30), "Docker Compose >= 2.30 tarvitaan"'

if ! $cpu_test; then
    echo "[3/7] NVIDIA Container Toolkit"
    if ! command -v nvidia-ctk >/dev/null; then
        curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey -o "$work_dir/nvidia-key"
        gpg --batch --yes --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg "$work_dir/nvidia-key"
        curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list -o "$work_dir/nvidia.list"
        sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' "$work_dir/nvidia.list" > /etc/apt/sources.list.d/nvidia-container-toolkit.list
        apt-get update
        apt-get install -y nvidia-container-toolkit
    fi
    if ! docker info --format '{{json .Runtimes}}' | python3 -c 'import json,sys; sys.exit(0 if "nvidia" in json.load(sys.stdin) else 1)'; then
        if [[ -f /etc/docker/daemon.json ]]; then
            cp /etc/docker/daemon.json "/etc/docker/daemon.json.gpu-starter.$(date +%s).bak"
        fi
        nvidia-ctk runtime configure --runtime=docker
        echo "Docker käynnistetään uudelleen uuden NVIDIA-runtime-asetuksen vuoksi."
        systemctl restart docker
    fi
    echo "[4/7] GPU:n näkyvyys kontissa"
    docker run --rm --gpus '"device=0"' nvidia/cuda:12.8.1-base-ubuntu24.04 nvidia-smi
else
    echo "[3/7] CPU-testitila: NVIDIA-työkaluja ei asenneta"
    echo "[4/7] CPU-testitila: GPU-tarkistusta ei tarvita"
fi

if $cpu_test; then
    echo "[5/7] Hallintaimagen rakentaminen"
    "${compose[@]}" build launcher
    echo "[6/7] Kolme mallipalvelua simuloidaan; malleja tai GPU-imageja ei ladata"
else
    echo "[5/7] Hallinta ja ComfyUI-image (voi kestää pitkään)"
    "${compose[@]}" --profile build build
    echo "[6/7] Kolmen pysäytetyn ympäristön luonti ja palveluimagejen lataus"
    # Valmisteleva prosessi käyttää samaa lukkoa kuin hallinta.
    "${compose[@]}" run --rm --no-deps launcher python -m launcher.prepare
fi
echo "[7/7] Hallinnan käynnistys"
if $from_cpu_test; then
    running_cpu=$("${cpu_compose[@]}" ps --status running -q launcher)
    if [[ -n $running_cpu ]]; then
        cpu_was_running=true
    fi
    cutover=true
    if $cpu_was_running; then
        echo "Vaihdetaan CPU-testihallinnasta GPU-hallintaan."
        "${cpu_compose[@]}" stop launcher
    fi
fi
if ! "${compose[@]}" up -d --wait --wait-timeout 120 launcher; then
    echo "Hallinnan käynnistys epäonnistui. Tarkista: cd $install_dir && ${compose[*]} logs launcher" >&2
    exit 1
fi
cutover=false
echo "Valmis. Hallinta: http://PALVELIMEN-IP:80 (tai .env-tiedoston HTTP_PORT)."
echo "Salasana ja muut asetukset: $install_dir/.env (vain root)."
if $cpu_test; then
    echo "CPU-testitila: kirjautuminen toimii, mutta malliajot ja vaihdot ovat simuloituja."
fi
echo "Käytä yksityisverkkoa, SSH-tunnelia tai HTTPS-välityspalvelinta. HTTP ei salaa salasanaa."

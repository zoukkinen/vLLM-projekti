#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    cat <<'EOF'
Käyttö: bash scripts/publish.sh OWNER/REPO [v0.1.0-alpha.1]

Luo uuden julkisen GitHub-repositorion omalle kirjautuneelle tilille, vie
tarkistetun lähdepaketin main-haaraan ja julkaisee esijulkaisun asennustiedostoineen.
Git-työ tehdään tilapäishakemistossa; projektin olemassa olevaan .git:iin ei kirjoiteta.
Edellyttää GitHub CLI -kirjautumista: gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web
EOF
    exit 0
fi

[[ $# -ge 1 && $# -le 2 && $1 =~ ^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$ ]] || {
    echo "Käyttö: bash scripts/publish.sh OWNER/REPO [v0.1.0-alpha.1]" >&2; exit 1;
}
repository=$1
version=${2:-v0.1.0-alpha.1}
[[ $version =~ ^v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+$ ]] || {
    echo "Tämä julkaisupolku on alpha-esijulkaisulle (v0.1.0-alpha.1)." >&2; exit 1;
}
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
project_dir=$PWD
for dependency in gh git python3 tar sha256sum; do
    command -v "$dependency" >/dev/null || { echo "Puuttuva ohjelma: $dependency" >&2; exit 1; }
done
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
    echo "GitHub CLI -kirjautuminen puuttuu. Suorita gh auth login --hostname github.com --git-protocol https --scopes repo,workflow --web" >&2
    exit 1
fi
account=$(gh api user --jq '.login')
account_id=$(gh api user --jq '.id')
[[ ${repository%%/*} == "$account" ]] || {
    echo "Kohteen omistaja ei vastaa kirjautunutta henkilökohtaista GitHub-tiliä." >&2; exit 1;
}
if gh repo view "$repository" >/dev/null 2>&1; then
    echo "Repositorio on jo olemassa. Keskeytetään, jotta aiempaa sisältöä ei ylikirjoiteta." >&2
    exit 1
fi

bash scripts/package.sh "$repository" "$version"
(
    cd dist
    sha256sum --check gpu-starter.tar.gz.sha256
)
work_dir=$(mktemp -d)
trap 'rm -rf "$work_dir"' EXIT
stage=$work_dir/source
mkdir "$stage"
tar -xzf dist/gpu-starter.tar.gz -C "$stage"
python3 scripts/check_release.py "$stage"

git -C "$stage" init --initial-branch=main
git -C "$stage" config user.name "$account"
git -C "$stage" config user.email "$account_id+$account@users.noreply.github.com"
git -C "$stage" config credential.https://github.com.helper ''
git -C "$stage" config --add credential.https://github.com.helper '!gh auth git-credential'
git -C "$stage" add --all
git -C "$stage" commit -m "Publish GPU Studio initial alpha"
gh repo create "$repository" --public \
    --description "GPU Studio: Ubuntu setup and web control for vLLM, vLLM-Omni and ComfyUI" \
    --source "$stage" --remote origin --push
commit=$(git -C "$stage" rev-parse HEAD)
gh release create "$version" --repo "$repository" --target "$commit" --prerelease \
    --title "GPU Studio $version" --notes-file "$stage/docs/release-notes.md" \
    "$project_dir/dist/install.sh" "$project_dir/dist/gpu-starter.tar.gz" \
    "$project_dir/dist/gpu-starter.tar.gz.sha256"
gh repo view "$repository" --json nameWithOwner,visibility,url
gh release view "$version" --repo "$repository" --json url,isPrerelease,tagName

#!/usr/bin/env bash
# Baut das Docker-Image des Page-Plugins und laedt es (ausser mit --no-push) auf Docker Hub hoch.
# Image-Name: Umgebungsvariable PLUGIN_IMAGE, sonst fittner/letto-plugin-page.
set -euo pipefail

no_push=false
for arg in "$@"; do
    case "$arg" in
        --no-push) no_push=true ;;
        *) echo 'Usage: bash build.sh [--no-push]' >&2; exit 1 ;;
    esac
done

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
image="${PLUGIN_IMAGE:-fittner/letto-plugin-page}"
hash=unknown
tags=()
if [[ -e "$root/.git" ]] && command -v git >/dev/null 2>&1; then
    hash="$(git -C "$root" rev-parse --short HEAD)"
    tag_output="$(git -C "$root" tag --points-at HEAD)"
    [[ -n "$tag_output" ]] && mapfile -t tags <<< "$tag_output"
fi
if (( ${#tags[@]} )) && [[ "$no_push" == false ]] && [[ -n "$(git -C "$root" status --porcelain --untracked-files=normal)" ]]; then
    echo 'Zum Veroeffentlichen mit Tag muss alles committet sein. Oder --no-push verwenden.' >&2
    exit 1
fi

echo "Baue $image:latest (Build-Hash $hash)"
docker build --build-arg "PLUGIN_BUILD_HASH=$hash" -t "$image:latest" -f "$root/Dockerfile" "$root"
for tag in "${tags[@]}"; do docker tag "$image:latest" "$image:$tag"; done
if [[ "$no_push" == true ]]; then
    echo 'Image lokal gebaut; Upload uebersprungen.'
    exit 0
fi
docker push "$image:latest"
for tag in "${tags[@]}"; do docker push "$image:$tag"; done

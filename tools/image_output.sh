#!/usr/bin/env bash
# Shared output layout for image builders.

oneui_new_image_dir() {
    local parent=$1 label=$2 stamp dir attempt
    [[ "$label" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || {
        printf 'Invalid image label: %s\n' "$label" >&2
        return 1
    }
    mkdir -p -- "$parent" || return
    parent=$(cd -- "$parent" && pwd -P) || return
    for attempt in 1 2 3 4 5; do
        # Git Bash can lack IANA tzdata. TRT is UTC+03:00 year-round.
        stamp=$(TZ=TRT-3 date '+%Y-%m-%d_%H-%M_%S') || return
        dir="$parent/${stamp}_$label"
        if mkdir -- "$dir" 2>/dev/null; then
            : >"$dir/.incomplete" || return
            printf '%s\n' "$dir"
            return
        fi
        [[ -d "$dir" || -e "$dir" || -L "$dir" ]] || {
            printf 'Cannot create image directory: %s\n' "$dir" >&2
            return 1
        }
        sleep 1
    done
    printf 'No unused image directory for %s\n' "$label" >&2
    return 1
}

oneui_check_image_dir() {
    local dir=$1
    [[ -f "$dir/.incomplete" && ! -L "$dir/.incomplete" &&
       ! -e "$dir/SHA256SUMS" && "${dir##*/}" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}_[0-9]{2}_[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || {
        printf 'Expected an open, timestamped image directory: %s\n' "$dir" >&2
        return 1
    }
}

oneui_finish_image_dir() {
    local dir=$1 image
    shift
    oneui_check_image_dir "$dir" || return
    (( $# > 0 )) || return 1
    (
        cd -- "$dir" || exit
        for image in "$@"; do
            [[ "$image" =~ ^[a-zA-Z0-9_-]+\.img$ && -s "$image" && ! -L "$image" ]] || exit 1
        done
        sha256sum -- "$@" >SHA256SUMS.partial &&
            mv -- SHA256SUMS.partial SHA256SUMS &&
            rm -- .incomplete
    )
}

#!/usr/bin/env bash
# check-key-permissions.sh
# Checks whether PrivateNess key files on this machine can be read by other accounts.
#
# Usage:
#   bash check-key-permissions.sh [--fix] [PATH ...]
#
#   With no PATH it checks ~/.privateness-keys (the folder PrivatenessTools uses).
#   A PATH can be a key file or a folder. In ~/.privateness-keys it checks every
#   *.json file and the folder itself; in any other folder, every *.key.json file.
#   Add the folder you run ./keygen in: node.key.json and faucet keys are written there.
#
#   --fix   tightens what it finds: folders to 0700, key files to 0600,
#           only for files and folders owned by the account running the check.
#
# Exit code: 0 = nothing readable by others, 1 = something is (or was, before --fix),
#            2 = a path could not be checked.
#
# Works on Linux and macOS. On Windows (Git Bash) POSIX (Portable Operating System
# Interface) modes are not real, so it shows each file's Windows ACL (Access Control
# List) through icacls and flags entries that give read access to broad groups.

set -u

FIX=0
PATHS=()
for arg in "$@"; do
    case "$arg" in
        --fix) FIX=1 ;;
        -h|--help) sed -n '2,23p' "$0"; exit 0 ;;
        *) PATHS+=("$arg") ;;
    esac
done
[ ${#PATHS[@]} -eq 0 ] && PATHS=("$HOME/.privateness-keys")

OS="$(uname -s 2>/dev/null || echo unknown)"
case "$OS" in
    MINGW*|MSYS*|CYGWIN*) PLATFORM=windows ;;
    Darwin*)              PLATFORM=mac ;;
    *)                    PLATFORM=linux ;;
esac

ME="$(id -un 2>/dev/null || echo "${USER:-unknown}")"
FOUND=0
ERRORS=0
CHECKED=0

# mode (octal, like 644) and owner of a path
mode_of()  { if [ "$PLATFORM" = mac ]; then stat -f '%Lp' "$1"; else stat -c '%a' "$1"; fi; }
owner_of() { if [ "$PLATFORM" = mac ]; then stat -f '%Su' "$1"; else stat -c '%U' "$1"; fi; }

# the PrivatenessTools keys folder holds only key files, so it must be 0700 itself
is_keys_folder() { [ "$(basename "$1")" = ".privateness-keys" ]; }

# true when group or others have any permission bit set in the given mask
has_bits() { [ $(( 8#$1 & 8#$2 )) -ne 0 ]; }

fix_mode() {
    local path="$1" want="$2"
    if [ "$FIX" -ne 1 ]; then return; fi
    if [ "$(owner_of "$path")" != "$ME" ]; then
        echo "      not fixed: owned by $(owner_of "$path"), not by $ME"
        return
    fi
    if chmod "$want" "$path"; then
        echo "      fixed: now $(mode_of "$path")"
    else
        echo "      could not change the mode"
        ERRORS=$((ERRORS + 1))
    fi
}

check_posix_dir() {
    local dir="$1" mode
    mode="$(mode_of "$dir")" || { ERRORS=$((ERRORS + 1)); return; }
    if ! is_keys_folder "$dir"; then
        echo "  folder        $dir  mode $mode (only its key files are checked)"
        return
    fi
    if has_bits "$mode" 077; then
        echo "  FOLDER OPEN   $dir  mode $mode, owner $(owner_of "$dir")"
        echo "      other accounts can enter this folder; it should be 700"
        FOUND=1
        fix_mode "$dir" 700
    else
        echo "  ok folder     $dir  mode $mode"
    fi
}

check_posix_file() {
    local file="$1" dirmode="$2" mode
    mode="$(mode_of "$file")" || { ERRORS=$((ERRORS + 1)); return; }
    CHECKED=$((CHECKED + 1))
    if has_bits "$mode" 044; then
        if [ -n "$dirmode" ] && ! has_bits "$dirmode" 011; then
            echo "  LOOSE FILE    $file  mode $mode (others are kept out only by its folder)"
        else
            echo "  READABLE      $file  mode $mode, owner $(owner_of "$file")"
            echo "      other accounts on this machine (its group or everyone) can read this key file"
        fi
        FOUND=1
        fix_mode "$file" 600
    elif has_bits "$mode" 033; then
        echo "  WRITABLE      $file  mode $mode (others can change it)"
        FOUND=1
        fix_mode "$file" 600
    else
        echo "  ok            $file  mode $mode"
    fi
}

check_windows_file() {
    local file="$1" winpath acl
    CHECKED=$((CHECKED + 1))
    winpath="$(cygpath -w "$file" 2>/dev/null || echo "$file")"
    acl="$(icacls "$winpath" 2>&1)" || { echo "  ERROR         $file: icacls failed"; ERRORS=$((ERRORS + 1)); return; }
    if printf '%s\n' "$acl" | grep -Eiq '(Everyone|\\Users|Authenticated Users|BUILTIN\\Users):\((I\))?(\([A-Z]+\))*\(?(F|M|RX|R)\)'; then
        echo "  READABLE      $file"
        printf '%s\n' "$acl" | sed 's/^/      /'
        FOUND=1
        if [ "$FIX" -eq 1 ]; then
            if icacls "$winpath" /inheritance:r /grant:r "${USERNAME:-$ME}:(F)" >/dev/null 2>&1; then
                echo "      fixed: inheritance removed, only ${USERNAME:-$ME} has access"
            else
                echo "      could not change the ACL"; ERRORS=$((ERRORS + 1))
            fi
        fi
    else
        echo "  ok            $file"
    fi
}

check_path() {
    local p="$1" dirmode="" f
    if [ -d "$p" ]; then
        if [ "$PLATFORM" != windows ]; then
            check_posix_dir "$p"
            dirmode="$(mode_of "$p")"
        fi
        shopt -s nullglob
        local files
        if is_keys_folder "$p"; then files=("$p"/*.json); else files=("$p"/*.key.json); fi
        shopt -u nullglob
        [ ${#files[@]} -eq 0 ] && echo "  (no key files in $p)"
        for f in "${files[@]}"; do
            if [ "$PLATFORM" = windows ]; then check_windows_file "$f"; else check_posix_file "$f" "$dirmode"; fi
        done
    elif [ -f "$p" ]; then
        if [ "$PLATFORM" = windows ]; then check_windows_file "$p"
        else
            dirmode="$(mode_of "$(dirname "$p")")"
            check_posix_file "$p" "$dirmode"
        fi
    elif stat "$p" 2>&1 | grep -qi "permission denied"; then
        echo "  NO ACCESS     $p (this account can't reach it; run the check as its owner)"
        ERRORS=$((ERRORS + 1))
    else
        echo "  MISSING       $p (no such file or folder)"
        ERRORS=$((ERRORS + 1))
    fi
}

echo "PrivateNess key file check on $(hostname 2>/dev/null || echo this machine) ($PLATFORM), as $ME"
[ "$FIX" -eq 1 ] && echo "Fix mode: modes will be tightened"
for p in "${PATHS[@]}"; do check_path "$p"; done

echo
if [ "$FOUND" -ne 0 ]; then
    if [ "$FIX" -eq 1 ]; then
        echo "RESULT: key files were readable by other accounts; the lines above say which ones were fixed."
    else
        echo "RESULT: key files are readable by other accounts. Run again with --fix to tighten them."
    fi
    echo "If other people have accounts on this machine, treat those private keys as possibly copied."
    exit 1
elif [ "$ERRORS" -ne 0 ]; then
    echo "RESULT: $ERRORS path(s) could not be checked."
    exit 2
else
    echo "RESULT: $CHECKED key file(s) checked, none readable by other accounts."
    exit 0
fi

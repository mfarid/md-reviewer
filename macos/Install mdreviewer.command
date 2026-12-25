#!/bin/bash
set -eu
source_file="$(dirname "$0")/Command Line/mdreviewer"
bin="$HOME/.local/bin"
target="$bin/mdreviewer"
mkdir -p "$bin"
if [[ -L "$target" || -e "$target" ]] && ! cmp -s "$source_file" "$target"; then
    read -r -p "Replace $target? [y/N] " answer
    [[ "$answer" == y || "$answer" == Y ]] || exit 1
fi
tmp=$(mktemp "$bin/.mdreviewer.XXXXXXXX")
trap 'rm -f "$tmp"' EXIT
install -m 755 "$source_file" "$tmp"
mv -f "$tmp" "$target"
echo "Installed $target"
case ":$PATH:" in
    *":$bin:"*) ;;
    *)
        case "${SHELL##*/}" in
            zsh) profile="${ZDOTDIR:-$HOME}/.zshrc" ;;
            bash)
                profile="$HOME/.bash_profile"
                for candidate in .bash_profile .bash_login .profile; do
                    if [[ -f "$HOME/$candidate" ]]; then profile="$HOME/$candidate"; break; fi
                done ;;
            *) profile="" ;;
        esac
        line='export PATH="$HOME/.local/bin:$PATH"'
        if [[ -z "$profile" ]]; then
            echo "Add $bin to your shell's PATH."
        elif ! grep -Fxq "$line" "$profile" 2>/dev/null; then
            read -r -p "Add $bin to PATH in $profile? [Y/n] " answer
            case "$answer" in
                y|Y|'') printf '\n%s\n' "$line" >> "$profile" ;;
                *) echo "To finish setup, add this line to $profile: $line" ;;
            esac
        fi ;;
esac
echo 'Open a new Terminal window and run mdreviewer README.md in your project.'

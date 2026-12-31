# Concat Flatpak — dépôt personnel, mise à jour automatique

Ce dépôt empaquette **Concat** (`jub0t/Concat`, AGPL-3.0), éditeur vidéo open
source local-first, en **Flatpak** à partir du paquet `.deb` officiel publié
sur GitHub Releases, et le publie comme dépôt Flatpak personnel signé sur
GitHub Pages.

Il n'est **pas officiel** et n'est **pas publié sur Flathub**.

## Pourquoi ce dépôt existe

- Concat ne publie pas de Flatpak officiel (seulement AppImage, `.deb`, `.rpm`,
  `pkg.tar.zst`, Windows, macOS, Android).
- Un Flatpak tiers existe sur Flatpark (`app.concat.editor`), mais son
  packaging est contrôlé par un dépôt tiers ; ce dépôt-ci construit le Flatpak
  à partir du **`.deb` officiel** avec vérification SHA-256, comme pour
  CrealityPrint / Chipload / InkCut.
- Objectif : installation `--user`, données confinées dans
  `~/.var/app/io.github.ysolo.Concat/`, **mise à jour automatique via `uupd`**,
  et compatibilité **OpenCode via MCP**.

## Installation

```bash
flatpak remote-add --user --if-not-exists concat \
  https://y-solo.github.io/concat-flatpak/concat.flatpakrepo
flatpak install --user concat io.github.ysolo.Concat
```

Le Flatpak utilise `extra-data` : le `.deb` officiel (~161 Mo) est téléchargé
depuis la release GitHub de Concat à l'installation/mise à jour, avec URL,
SHA-256 et taille épinglés dans le manifeste.

## Utilisation

- Lancer **Concat** depuis le menu des applications, ou
  `flatpak run io.github.ysolo.Concat`.
- Données / config / modèles : `~/.var/app/io.github.ysolo.Concat/`.
- Mise à jour manuelle : `flatpak update --user io.github.ysolo.Concat`.

## Concat + OpenCode (MCP)

Concat embarque un serveur **MCP** (`concat --mcp`). Depuis un terminal hôte :

```bash
flatpak run --user --command=concat io.github.ysolo.Concat --mcp
```

Pour **OpenCode Flatpak** (OpenCode V2 : les serveurs MCP sont sous
`mcp.servers`), ajouter dans la config d'OpenCode
(`~/.var/app/io.github.ysolo.OpenCode/config/opencode/opencode.jsonc` ou la
config projet `opencode.jsonc`) un serveur local qui passe par l'hôte :

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "concat": {
        "type": "local",
        "command": [
          "/usr/bin/flatpak-spawn",
          "--host",
          "/usr/bin/flatpak",
          "run",
          "--user",
          "--command=concat",
          "io.github.ysolo.Concat",
          "--mcp",
          "headless"
        ]
      }
    }
  }
}
```

(En OpenCode V1, les serveurs étaient directement sous `mcp` : `"mcp": {"concat": {...}}`.)

- Par défaut `concat --mcp` fonctionne en mode **headless** (l'agent pilote le
  moteur Concat sans fenêtre) ; pour le mode **window** (via la fenêtre
  ouverte), activer **Settings > Automation > Scripts and apps** dans Concat.
- `concat --mcp window` force le mode fenêtre, `concat --mcp headless` force le
  mode autonome.
- L'agent peut créer/importer des projets, couper, ajouter titres/sous-titres,
  keyframes/effets, lire des images de prévisualisation et exporter.

## Permissions du Flatpak

```yaml
finish-args:
  - --share=ipc
  - --socket=wayland
  - --socket=fallback-x11
  - --socket=pulseaudio
  - --device=dri
  - --share=network            # téléchargement des modèles IA locaux
  - --filesystem=xdg-videos
  - --filesystem=xdg-download
  - --filesystem=xdg-documents
  - --filesystem=xdg-pictures
  - --filesystem=xdg-desktop
  - --filesystem=xdg-music
  - --filesystem=/run/media    # clés USB / disques externes
  - --filesystem=~/.local/share/fonts:ro
  - --filesystem=~/.fonts:ro
```

- Pas de `--filesystem=home`, pas de `--talk-name=org.freedesktop.Flatpak` :
  l'app ne voit que ses propres données et tes dossiers médias XDG.
- Vérifiable avec : `flatpak info --user --show-permissions io.github.ysolo.Concat`.

## Mise à jour automatique

- Workflow GitHub Actions quotidien (`23 5 * * *` UTC) :
  `scripts/resolve-release.py` interroge l'API GitHub `jub0t/Concat/releases/latest`,
  récupère la version et les URL/SHA-256/tailles des `.deb` `linux-x86_64` et
  `linux-aarch64` (digest de l'asset ou `SHA256SUMS` officiel).
  - si version + manifeste sont déjà à jour → rien à faire ;
  - sinon le manifeste, `VERSION` et la version AppStream sont mis à jour, le
    Flatpak est construit, signé GPG, déployé sur Pages, puis commité après
    déploiement réussi.
- `uupd` sur Bluefin exécute `flatpak update --user` : mise à jour automatique
  de l'app installée.
- Mise à jour manuelle : `flatpak update --user io.github.ysolo.Concat`.

## Chaîne de confiance

| Élément | Qui le contrôle / ce qui est vérifié |
|---|---|
| Code applicatif | `.deb` officiels `Concat-<version>-linux-x86_64.deb` / `linux-aarch64.deb` depuis `github.com/jub0t/Concat/releases`, SHA-256 épinglé dans le manifeste (asset digest / `SHA256SUMS`). |
| Packaging Flatpak | Fichiers de ce dépôt (`concat`, `apply_extra.sh`, `.desktop`, metainfo, icône 512 officielle du dépôt), construits par GitHub Actions. |
| Signature du dépôt | Clé GPG dédiée, clé privée uniquement dans les secrets Actions (`GPG_PRIVATE_KEY`, `GPG_KEY_ID`) ; clé publique dans `concat.flatpakrepo`. |
| Hébergement | GitHub Pages (métadonnées + petit Flatpak) ; le `.deb` est téléchargé directement depuis GitHub Releases. |

Ce que cela **ne garantit pas** :

- Concat n'est pas affilié à ce dépôt ; seul le compte GitHub propriétaire de
  ce dépôt et de ses secrets contrôle ce qui est publié ici ;
- le projet Concat est encore en beta : une version upstream peut casser (le
  workflow échoue avant publication et l'ancienne version reste servie) ;
- l'empreinte du `.deb` repose sur la release GitHub officielle et HTTPS.

## Réparer / revenir en arrière

1. **Relancer le workflow** : *Actions* → *Build and publish Concat Flatpak*
   → *Run workflow* avec `force` pour reconstruire même si `VERSION` est à jour.
2. **Revenir à une version antérieure** : `git log` pour retrouver l'ancien
   manifeste/`VERSION`, `git checkout <commit> -- io.github.ysolo.Concat.yml io.github.ysolo.Concat.metainfo.xml VERSION`,
   puis relancer le workflow avec `force` et committer.
3. **Vérifier / réparer localement** :
   ```bash
   flatpak run --user --command=concat io.github.ysolo.Concat --version
   flatpak update --user io.github.ysolo.Concat
   flatpak reinstall --user io.github.ysolo.Concat
   ```
4. **Reconstruire en local** (nécessite `flatpak-builder`,
   `org.gnome.Sdk//51`) :
   ```bash
   flatpak-builder --user --force-clean --disable-rofiles-fuse --install \
     build-dir io.github.ysolo.Concat.yml
   ```

## Désinstallation

```bash
flatpak uninstall --user --delete-data io.github.ysolo.Concat
flatpak remote-delete --user concat
```

## Notes de version

- Version épinglée actuelle : **0.2.15** (27 décembre 2026).

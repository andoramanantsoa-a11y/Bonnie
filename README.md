# Bonnie — Desktop Pet Connecté

Bonnie est une petite compagne de bureau en pixel art (Python / PyQt6, Windows).
Elle se balade sur la barre des tâches, tombe et rebondit quand on la lance, répond
à tes questions via Claude, et affiche un mini-lecteur Spotify quand on la survole.
À terme, elle réagira aussi à Asana et Gmail.

---

## Avancement

| Étape du guide | État | Détail |
|---|---|---|
| **Setup** | ✅ Fait | Structure, dépendances, `.env` |
| **1. Moteur UI** | ✅ Fait | Fenêtre transparente, toujours au premier plan, hors barre des tâches, drag & drop, boucle 60 FPS, sprite animé |
| **2. Physique & écran** | ✅ Fait | Gravité, atterrissage sur la barre des tâches, lancer à la souris, rebonds (sol, bords, plafond), balade aléatoire, multi-écran |
| **3. Détection des fenêtres** | 🟠 Commencé | `get_visible_windows()` écrite mais pas encore utilisée par la physique |
| **4. Asana** | 🟠 Worker écrit | Récupération des tâches du jour / en retard ; rien n'est encore branché sur Bonnie |
| **5. Spotify** | 🟡 En grande partie | Mini-lecteur au survol fonctionnel (pochette, titre, progression, ⏮ ⏯ ⏭) ; casque sur Bonnie à faire |
| **6. Claude (Bonnie)** | ✅ Fait | Double-clic → question → réponse en Markdown → copier ; personnalité « Bonnie » |
| **7. Gmail** | 🟠 Worker écrit | Connexion + détection des mails importants non lus ; rien n'est encore branché sur Bonnie |

### Ce qui marche aujourd'hui

- **Glisser-déposer** : attrape Bonnie, lance-la d'un geste vif : elle garde l'élan, rebondit puis se pose.
- **Balade** : au repos, elle part de temps en temps se promener et fait demi-tour au bord de l'écran.
- **Double-clic** : bulle « Demander à Bonnie » (Entrée pour envoyer, Maj+Entrée pour une nouvelle ligne, Échap pour fermer).
- **Survol** : mini-lecteur Spotify au-dessus d'elle. Elle s'arrête de marcher pour que tu puisses viser les boutons.

---

## Reste à faire (du plus simple au plus difficile)

### 1. Asana — moyen
- [ ] Brancher `AsanaWorker` dans `main.py` (même modèle que Spotify)
- [ ] Humeur `STRESSED` quand des tâches sont en retard (le pack n'a pas d'animation « stressée » : réutiliser une attaque ou dessiner un « ! » au-dessus de la tête)
- [ ] Bulle d'alerte (`ui/bubble.py`) listant les tâches
- [ ] Clic sur une tâche → la marquer terminée, via `worker.submit(...)` pour ne pas figer l'interface

Prérequis : `ASANA_TOKEN` et `ASANA_WORKSPACE_GID` dans `.env`.

### 2. Gmail — moyen (surtout la configuration Google)
- [ ] Projet Google Cloud + API Gmail activée + écran de consentement en mode test (ton adresse en testeur)
- [ ] Télécharger `credentials.json` dans `credentials/`
- [ ] Brancher `GmailWorker` dans `main.py`
- [ ] Animation « facteur » (à dessiner ou improviser) + bulle avec expéditeur / objet
- [ ] Résumé en une phrase via le client Claude

### 3. Spotify — finitions
- [ ] Casque sur Bonnie quand la musique joue : petit PNG superposé, avec la position de la tête notée **image par image** (elle bouge pendant la course)
- [ ] (Optionnel) Bouton pour ouvrir Spotify si aucun appareil n'est actif
- ~~BPM / danse en rythme~~ : abandonné, `audio_features` renvoie 403 pour les apps créées après le 27/11/2024

### 4. Détection des fenêtres (étape 3) — le plus difficile
- [ ] Utiliser `get_visible_windows()` dans `physics.bounds()` pour que Bonnie se pose sur le haut des fenêtres
- [ ] Convertir pixels physiques Win32 → pixels logiques Qt (mise à l'échelle 125 % / 150 %)
- [ ] Ignorer les fenêtres « cloaked » (fantômes UWP) via `DwmGetWindowAttribute(DWMWA_CLOAKED)`
- [ ] Ignorer les fenêtres masquées par d'autres (ordre Z)
- [ ] Retomber si la fenêtre sous ses pieds est déplacée, réduite ou fermée
- [ ] Mettre la liste des fenêtres en cache (pas d'`EnumWindows` 60 fois par seconde)

### Idées pour plus tard
- [ ] Conversation suivie avec Bonnie (`claude -p --continue`)
- [ ] Icône dans la zone de notification (quitter, mettre en pause, réglages)
- [ ] Lancement au démarrage de Windows / exécutable avec PyInstaller

### Tests du guide

| Test | État |
|---|---|
| T01 — Drag & drop | Testable |
| T02 — Chute | Partiel : barre des tâches ✅, haut des fenêtres ❌ (étape 3) |
| T03 — Asana | En attente du branchement |
| T04 — Spotify | Mini-lecteur ✅, casque ❌ |

---

## Installation (Windows, PowerShell)

```powershell
cd DesktopCompagnon
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
# si PowerShell bloque l'activation :
# Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

python -m pip install --upgrade pip
pip install -r requirements.txt

Copy-Item .env.example .env   # puis remplir .env (jamais .env.example)
python main.py
```

## Configuration (`.env`)

`.env.example` est un **modèle versionné** : il doit rester sans valeurs.
Tes identifiants vont uniquement dans `.env` (ignoré par git).

| Service | À faire | Variables |
|---|---|---|
| Claude | Claude Code installé et connecté (`claude -p "bonjour"` doit répondre) | `CLAUDE_CLI_PATH` si `claude` n'est pas dans le PATH, `CLAUDE_TIMEOUT_SECONDS` |
| Spotify | App sur le Developer Dashboard, Redirect URI **exacte** `http://127.0.0.1:8888/callback` | `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REDIRECT_URI` |
| Asana | Personal Access Token + GID du workspace | `ASANA_TOKEN`, `ASANA_WORKSPACE_GID` |
| Gmail | `credentials.json` dans `credentials/` | `GMAIL_CREDENTIALS_PATH`, `GMAIL_QUERY` |
| Bonnie | — | `PET_NAME`, `PET_PERSONA_FILE`, `PET_SCALE`, `PET_WALK_SPEED`, `PET_BOUNCE`, `PET_MAX_THROW_SPEED` |

Récupérer le GID du workspace Asana :

```powershell
curl.exe -H "Authorization: Bearer TON_TOKEN" https://app.asana.com/api/1.0/workspaces
```

### Points d'attention

- **Ne mets pas `ANTHROPIC_API_KEY` dans `.env`** tant que Bonnie passe par `claude -p` : si
  cette variable existe, Claude Code l'utilise à la place de ton abonnement et chaque question
  est facturée à l'usage.
- **Spotify** : la première fois, le navigateur s'ouvre pour autoriser l'app ; le jeton est
  gardé dans `.cache-spotify`. Les boutons de lecture nécessitent un compte **Premium** et un
  appareil Spotify actif.
- **Secrets** : ne partage jamais de capture où le Client Secret est visible (« Hide client
  secret ») ; en cas de doute, « Rotate client secret » et mets la nouvelle valeur dans `.env`.

---

## Architecture

Une boucle à ~60 FPS dans `PetWindow.tick()` : comportement → physique → animation → rendu.
Les services réseau tournent dans des threads (`QThread`) et ne parlent à l'interface que
par signaux ; l'interface leur envoie des actions avec `worker.submit(...)`.
Claude tourne dans un processus séparé (`QProcess`), sans bloquer l'interface.

```
DesktopCompagnon/
├── main.py                      # point d'entrée, démarre les workers configurés
├── requirements.txt
├── .env.example                 # modèle de config (sans valeurs)
├── pet/
│   ├── config.py                # lecture du .env -> settings
│   ├── states.py                # IDLE / WALKING / FALLING / DRAGGED / ALERT
│   ├── window.py                # fenêtre de Bonnie : boucle, souris, survol, bulles
│   ├── physics.py               # gravité, lancer, rebonds, marche
│   ├── animation.py             # spritesheet + animations.json, retournement gauche/droite
│   └── os_windows.py            # détection des fenêtres Win32 (étape 3, pas encore branché)
├── workers/
│   ├── base_worker.py           # QThread commun : poll() régulier + file de commandes
│   ├── spotify_worker.py        # lecture en cours, pochette, commandes
│   ├── asana_worker.py          # tâches du jour / en retard
│   └── gmail_worker.py          # mails importants non lus
├── services/
│   └── claude_client.py         # `claude -p` + personnalité via --system-prompt-file
├── ui/
│   ├── claude_prompt.py         # bulle de question / réponse
│   ├── spotify_overlay.py       # mini-lecteur au survol
│   └── bubble.py                # bulle de texte simple (alertes à venir)
├── assets/
│   ├── persona/bonnie.md        # personnalité de Bonnie (modifiable librement)
│   └── sprites/character/       # sheet.png + animations.json + CREDITS.md
├── credentials/                 # fichiers Google (ignorés par git)
└── tests/
```

### Changer de personnage ou de personnalité

- **Sprite** : nouveau dossier dans `assets/sprites/` avec `sheet.png` + `animations.json`
  (taille des frames, `pivot_x`, `body_width`, `foot_offset`, animations et correspondance
  avec les états), puis `PET_CHARACTER=<dossier>`.
- **Personnalité** : modifier `assets/persona/bonnie.md` (aucun code à toucher).

## Crédits

- Personnage : « Animated Pixel Character » par fatberry — https://fatberry.itch.io/free-pixel-character
  (usage commercial et personnel autorisé par l'auteur)
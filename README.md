# Desktop Pet Connecté

Compagnon de bureau en Python / PyQt6 (Windows), connecté à Asana, Spotify, Gmail et Claude.

## Structure

```
desktop-pet/
├── main.py                  # point d'entrée
├── requirements.txt
├── .env.example             # modèle de config (copier en .env)
├── pet/
│   ├── config.py            # lecture du .env
│   ├── states.py            # IDLE / WALKING / FALLING / DRAGGED / ALERT
│   ├── animation.py         # lecture spritesheet + animations.json
│   ├── window.py            # Étape 1 : fenêtre transparente + drag & drop
│   ├── physics.py           # Étape 2 : gravité, sol = barre des tâches
│   └── os_windows.py        # Étape 3 : détection des fenêtres Win32
├── workers/
│   ├── base_worker.py       # QThread de polling commun
│   ├── asana_worker.py      # Étape 4
│   ├── spotify_worker.py    # Étape 5
│   └── gmail_worker.py      # Étape 7
├── services/
│   └── claude_client.py     # Étape 6 (QProcess `claude -p` ou API)
├── ui/
│   ├── bubble.py            # bulle de dialogue
│   ├── claude_prompt.py     # champ de saisie Claude
│   └── spotify_overlay.py   # mini-lecteur
├── assets/sprites/
│   └── character/           # sheet.png + animations.json (+ CREDITS.md)
├── credentials/             # credentials.json + token.json Gmail (ignorés par git)
└── tests/
```

## Installation (Windows, PowerShell)

```powershell
cd desktop-pet
git init

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
# Si PowerShell bloque le script :
# Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

python -m pip install --upgrade pip
pip install -r requirements.txt

copy .env.example .env
```

Installation paquet par paquet, si tu préfères :

```powershell
pip install PyQt6 pywin32 python-dotenv requests spotipy
pip install google-api-python-client google-auth-oauthlib google-auth-httplib2
pip install anthropic   # seulement pour CLAUDE_MODE=api
```

Mode CLI de Claude (`CLAUDE_MODE=cli`) : la commande `claude` doit être installée et accessible dans le PATH.

## Lancer

```powershell
python main.py
```

## Configuration des services

| Service | À faire | Variable .env |
|---|---|---|
| Asana | Créer un Personal Access Token + récupérer le GID du workspace | `ASANA_TOKEN`, `ASANA_WORKSPACE_GID` |
| Spotify | Créer une app sur le Developer Dashboard, redirect URI `http://127.0.0.1:8888/callback` | `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` |
| Gmail | Projet Google Cloud + API Gmail activée, télécharger `credentials.json` dans `credentials/` | `GMAIL_CREDENTIALS_PATH` |
| Claude | Claude Code installé (`claude -p "test"` doit répondre dans un terminal) | `CLAUDE_MODE=cli`, `CLAUDE_CLI_PATH` si `claude` n'est pas dans le PATH |

Récupérer le GID du workspace Asana :

```powershell
curl.exe -H "Authorization: Bearer TON_TOKEN" https://app.asana.com/api/1.0/workspaces
```

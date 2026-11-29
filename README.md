# 🎮 CheevosRoms

**CheevosRoms** is a **Python** application that makes it easier to download ROMs compatible with **RetroAchievements** 🏆.

Browse a catalog of 8,400+ games, search by name or hash, build a cart and batch-download — plus the classic console "Want to Play" mode. Available both as a **web app** and as **console scripts**.

## 🌐 Web catalog

![Game catalog](docs/screenshots/catalogo.jpg)

Grid with cover art, achievement count and versions per game; quick filters by console (and access to the rest from "+N more"); cart persisted in your browser (`localStorage`, never on the server).

![Hash search](docs/screenshots/busqueda-por-hash.jpg)

Paste a hash and it tells you if it's valid, if it's recognized by RetroAchievements, and if the download link responds — before you add it to the cart.

![Download cart](docs/screenshots/carrito.jpg)

"Download all" opens the link for every game in the cart.

There's also **Verify ROM**, which hashes a file of yours directly in the browser (never uploaded) and tells you whether RetroAchievements recognizes it, and **Connect RA**, which pulls your RetroAchievements "Want to Play" list into the catalog.

## 🚀 Main Features

✅ **Browsable catalog**: 8,400+ games, filterable by console
✅ **Direct hash search**: paste the hash and it tells you if it's valid and downloadable
✅ **Cart with batch download**: build a list and download it all at once
✅ **Verify ROM**: hashes your file in the browser, without uploading it (cartridge consoles)
✅ **RetroAchievements account**: connect it and bring your "Want to Play" list to the web
✅ **Wishlist (console)**: download games from your personal "Want to Play" list
✅ **Multi-platform support**: SNES, NES, PSP, PS1, PS2, Genesis, Arcade and 50+ consoles total
✅ **Web version** available at [CheevosRoms](https://cheevosroms.vercel.app/)
✅ **Console interface** with multiple operation modes


## 📋 Table of Contents

- [Versions](#-versions)
- [How to Use](#-how-to-use)
- [Requirements](#-requirements)
- [Configuration](#️-configuration)
- [FAQ](#-faq)
- [Contributing](#-contributing)

## 🌐 Versions

### Web Version
- **URL**: [CheevosRoms](https://cheevosroms.vercel.app/)
- **Description**: Browsable catalog with cart and batch download, plus direct hash search (see screenshots above)

### Console Version
- **Unified mode**: `python console/main.py` - Lets you choose between direct search or wishlist
- **Direct Hash mode**: `python console/Console_mode.py` - Direct hash search
- **Wishlist mode**: `python console/want_to_play.py` - Download from your "Want to Play" list

## 🎯 How to Use

### Web Version
1. **Go to the website**: [CheevosRoms](https://cheevosroms.vercel.app/)
2. **Log in to archive.org**: before downloading, sign in at <https://archive.org/>
3. **Search**: by name (browse the catalog filtering by console) or by pasting a hash directly
4. **Add to cart** whatever you want, or download one at a time with the "Download" button
5. **Download everything**: from the cart, one click opens the link for each selected game

### Console Version

#### Option 1: Unified Mode (Recommended)
```bash
python console/main.py
```
Lets you choose between direct hash search or wishlist.

#### Option 2: Specific Modes
```bash
# Direct hash search
python console/Console_mode.py

# Wishlist
python console/want_to_play.py
```

> 💡 These commands work the same whether you run them from the repo root (as above) or from inside `console/` running `python main.py`: every file path (`.env`, `game_hashes.json`, `Data/...`) is resolved relative to the project root (see `config.py`), never to the folder you launched the script from. That said, the **`.env` file itself always lives at the root** — not inside `console/`.

#### Switching modes without restarting

You don't have to pick a mode and stay there: both hash search and the wishlist have an exit path to switch to the other mode without closing the app.

- **Hash search**: at the hash prompt, type `M` to switch modes or `S` to exit.
- **Wishlist**: in the console/game menu, the last two numbered options are always "Switch mode" and "Exit" — and after downloading a game, the menu comes back instead of closing the app.

#### Usage Example
```bash
$ python console/main.py

┌────────────────┐
│ 🎮 CheevosRoms │
└────────────────┘

Select operation mode:
  1. Direct hash search
  2. Wishlist (Want to Play)

  → [1/2] (1): 1

┌───────────────────────────┐
│ 🎮 CheevosRoms            │
│ Direct hash search        │
└───────────────────────────┘

🔎 Hash to search (M: switch mode, S: exit): ABC123DEF456

┌─────────────────────────────────────────────┐
│ Super Mario World (SNES)                     │
│ https://archive.org/download/...             │
│                                               │
│ ✅ Download verified   ✅ RA recognized       │
└─────────────────────────────────────────────┘

🔎 Hash to search (M: switch mode, S: exit): S
👋 Exiting...
```
## 📌 Requirements

🔹 **Python 3.7+** 🐍
🔹 **Dependencies**:

```bash
pip install -r requirements.txt
```
## 📁 Project Structure

```
RetroArchivement-Download-games/
├── 📁 src/                    # Refactored source code
│   ├── 📁 core/               # Core components
│   ├── 📁 strategies/         # Search strategies
│   ├── 📁 factories/          # URL generators
│   ├── 📁 commands/           # Download commands
│   ├── 📁 utils/              # Utilities
│   └── 📄 app.py              # Main application
├── 📁 Data/                   # Main JSON data
├── 📁 api/                    # Flask backend (Vercel)
├── 📁 web/                    # Next.js/TS frontend (Vercel)
├── 📁 scripts/                # Maintenance scripts (sync_*.py, check_sources_health.py)
├── 📁 console/                 # Console version entry points
│   ├── 📄 main.py              # Unified entry point
│   ├── 📄 Console_mode.py      # Direct hash mode
│   └── 📄 want_to_play.py      # Wishlist mode
├── 📄 config.py               # Centralized configuration
├── 📄 game_hashes.json        # Wishlist file
├── 📄 .env                    # Environment variables
├── 📄 ejemplo.env             # Example configuration
└── 📄 requirements.txt        # Dependencies
```

## ⚙️ Configuration

### Main data file
Make sure `Data/TamperMonkeyRetroachievements.json` exists with the game hashes.

### Wishlist
To use "Want to Play" mode:
1. **Games file**: `game_hashes.json` with your wanted games — generated automatically with `python scripts/sync_want_to_play.py` (see below), or built by hand.
2. **Environment variables**: set up `.env` with your RetroAchievements API Key

#### Generate game_hashes.json automatically

```bash
python scripts/sync_want_to_play.py
```

Pulls your real "Want to Play" list from the RetroAchievements API, cross-references each hash against `Data/TamperMonkeyRetroachievements.json` to keep only the ones that can actually be downloaded, and overwrites `game_hashes.json`. Requires `API_KEY` and `RETROACHIEVEMENTS_USERNAME` in `.env`.

### RetroAchievements API Configuration (for "Want to Play" mode)

"Want to Play" mode may require RetroAchievements credentials to generate the wishlist.

#### 🔑 **How to get your API Key:**

1. **Visit the settings page**: [RetroAchievements Web API Settings](https://retroachievements.org/controlpanel.php)
2. **Log in** to your RetroAchievements account
3. **Go to the "Web API Key" section**
4. **Copy your API Key** (shown as an alphanumeric string)

#### ⚙️ **Setting up credentials:**

```bash
# 1. Copy the example file (run this from the repo root)
cp ejemplo.env .env

# 2. Edit .env with your credentials
API_KEY=your_retroachievements_api_key_here
RETROACHIEVEMENTS_USERNAME=your_retroachievements_username
```

> `.env` always lives at the **repo root** (next to `ejemplo.env` and `config.py`), never inside `console/` or `scripts/` — no matter which folder you run the scripts from afterward, they all look for `.env` there.

#### 📋 **.env file example:**

```bash
# RetroAchievements credentials
API_KEY=AbCdEf123456789
RETROACHIEVEMENTS_USERNAME=MyRetroAchievementsUsername
```

> **💡 Note**: the API Key is **optional** for direct hash search. It's only needed to generate and manage your personal "Want to Play" list.

### Web backend environment variable (production)

The web catalog (`/`) lets you connect your RA account to pull your "Want to Play" list straight from the browser (no need to touch `.env` or the console). That API Key never reaches the browser: it's kept in a session cookie signed by the server (`flask.session`). For that signature to be real in production, `FLASK_SECRET_KEY` has to be set as an environment variable in Vercel (Project Settings → Environment Variables) — without it, the backend falls back to a public development value (safe for local testing, not for production).

### Advanced customization
Edit `config.py` to customize:
- File paths
- Region preferences
- Base download URLs
- Validation parameters

## ❓ FAQ

### **Where do I find a game's hash?**

On the game's page on RetroAchievements, go to the **"Supported Game Files"** section. You'll find the compatible hashes there.

### **Do I need an API Key to use the app?**

- **Hash search**: ❌ No API Key needed

- **"Want to Play" list**: ✅ Yes, you need an API Key to generate/manage the list

### **Where do I get my RetroAchievements API Key?**

1. Go to: [retroachievements.org/controlpanel.php](https://retroachievements.org/controlpanel.php)

2. Log in to your account

3. In the "Web API Key" section, copy your key

### **Which consoles are supported?**

SNES, NES, PlayStation (1, 2, Portable), Genesis/Mega Drive, Sega CD, Arcade, and more.

### **Do files download automatically?**

No, the app opens the download URL in your browser. From there you can download the file.

## 🙏 Acknowledgments

This project is based on the **RetroAchievements** JSON file available on [archive.org](https://archive.org/download/retroachievements_collection_v5).

## ⚖️ Legal Notice

- This project does not host, modify, or redistribute ROMs. It only facilitates access to public links on archive.org.
- Games, trademarks, and content belong to their respective owners. Their use is subject to applicable copyright laws.
- The author/developer is not responsible for misuse of the tool or any copyright infringement by users.
- Users are responsible for verifying they have the rights to download and use each file (e.g., backups of games they legally own).
- RetroAchievements is a third-party platform with no official relationship to this project.

See also the **[FAQ and Legal Notice](/faq)** page for more details (in the deployed version, you'll find it in the footer as "FAQ y Aviso legal").

## 📄 License

This project is licensed under the [MIT License](LICENSE).

## 🤝 Contributing

This project is **open source** and any contribution is welcome.
See [CONTRIBUTING.md](CONTRIBUTING.md) for the branching workflow, commit
message format, and the checks to run before opening a PR.

---

Enjoy downloading your favorite RetroAchievements ROMs! 🎮✨

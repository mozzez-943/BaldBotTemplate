# BaldBotTemplate

Template of NeuvilletteBot — a Discord bot built with `discord.py` featuring offline Sunnah.com Hadith lookup/search, per-server channel restrictions, mini-games, GIF/quote archives, and user tracking.

## Quick Start

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment**
   Create a `.env` file in the project root:
   ```env
   DISCORD_TOKEN=your_discord_bot_token_here
   ```

3. **Set up the Hadith database (optional, for Hadith commands)**
   - Download `HadithTable.sql.gz` from `https://sunnah.com/HadithTable.sql.gz` and place it in the project root.
   - Run the importer to build `hadiths.db`:
     ```bash
     python import_hadiths.py
     ```

4. **Run the bot**
   ```bash
   python bot.py
   ```

## Commands

Prefix: `neuvy <command>` (plus `/` slash commands where noted).

### Hadith
- `neuvy hadith <collection> <number>` / `/hadith` — Look up a hadith (e.g. `neuvy hadith bukhari 1`).
- `neuvy hadith_random [collection]` / `/hadith_random` — Random Sahih-prioritized hadith.
- `neuvy hadith_search <keywords>` / `/hadith_search` — Interactive keyword search with paginated preview.

### Hadith Channel Restrictions (Admin: Manage Channels)
- `neuvy blacklist [#channel]` / `/blacklist` — Block hadith commands in a channel.
- `neuvy unblacklist [#channel]` / `/unblacklist` — Unblock a channel or clear restrictions.
- `neuvy whitelist [#channel]` / `/whitelist` — Only allow hadith commands in whitelisted channels.
- `neuvy unwhitelist [#channel]` / `/unwhitelist` — Remove from whitelist or clear restrictions.
- `neuvy channels` / `/channels` — View current channel mode and list.

### Games, Fun & Archives
- `neuvy start_imposter @user <normal_word> <imposter_word>` — Start an Imposter word game.
- `neuvy oratrice` — Oratrice verdict.
- `neuvy quote` / `@Bot` — Random response.
- `neuvy save_gif <name> <url>` / `neuvy gif <name>` — Save and send GIFs.
- `neuvy trump` / `neuvy trump_add <YYYY-MM-DD> <quote>` — Quote archive.
- `neuvy track @user` / `neuvy untrack @user` — User surveillance.
- `neuvy help` / `/help` — Show the command guide.

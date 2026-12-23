# Name: Moeez Omair
# Student ID: [Insert Student ID]

import discord
from discord.ext import commands
from dotenv import load_dotenv
import random
import json
import os
import hadith_utils

# --- Environment Setup ---
load_dotenv()
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")

# --- Persistent Storage Setup ---
TRACKER_FILE = "trackers.json"
GIF_FILE = "gifs.json"
INSULTS_FILE = "insults.json"
TRUMP_FILE = "trump_quotes.json"
ALLOWED_CHANNELS_FILE = "allowed_channels.json"

def load_json_dict(filename: str) -> dict:
    """
    Loads a JSON file into a dictionary.
    
    Args:
        filename (str): The name of the file to load.
        
    Returns:
        dict: The loaded dictionary, or an empty dict if the file does not exist.
    """
    if os.path.exists(filename):
        with open(filename, "r") as file:
            return json.load(file)
    return {}

def load_json_list(filename: str, default: list) -> list:
    """
    Loads a JSON file into a list.
    
    Args:
        filename (str): The name of the file to load.
        default (list): A fallback list to return if the file does not exist.
        
    Returns:
        list: The loaded list, or the default list if missing.
    """
    if os.path.exists(filename):
        with open(filename, "r") as file:
            return json.load(file)
    return default

def save_json(filename: str, data):
    """
    Saves data (dict or list) to a JSON file.
    
    Args:
        filename (str): The destination file name.
        data: The data structure to serialize.
    """
    with open(filename, "w") as file:
        json.dump(data, file, indent=4)

# Initialize data into memory
user_trackers = load_json_dict(TRACKER_FILE)
gif_library = load_json_dict(GIF_FILE)
INSULTS = load_json_list(INSULTS_FILE, ["a silly goose"])
TRUMP_QUOTES = load_json_list(TRUMP_FILE, ["Archive empty."])
allowed_channels = load_json_dict(ALLOWED_CHANNELS_FILE)


def is_channel_allowed(guild: discord.Guild | None, channel_id: int) -> bool:
    """Checks guild channel rules: supports 'whitelist' (reverse blacklist) and 'blacklist'."""
    if not guild:
        return True
    rule = allowed_channels.get(str(guild.id))
    if not rule:
        return True
    # Support legacy list format as whitelist
    if isinstance(rule, list):
        return not rule or channel_id in rule
    mode = rule.get("mode", "whitelist")
    channels = rule.get("channels", [])
    if not channels:
        return True
    if mode == "blacklist":
        return channel_id not in channels
    return channel_id in channels

DEV_MODE = True

# In-memory storage for system automations
automations = {
    "apple": 123456789012345678,  
    "specific_user_trigger": {"author_id": 987654321098765432, "ping_id": 123456789012345678}
}

# --- Discord Views ---
class ImposterGameView(discord.ui.View):
    """
    UI View for the Imposter game. Distributes secret words via ephemeral buttons.
    """
    def __init__(self, normal_word: str, imposter_word: str, imposter: discord.Member):
        super().__init__(timeout=None)
        self.players = []
        self.normal_word = normal_word
        self.imposter_word = imposter_word
        self.imposter = imposter

    @discord.ui.button(label="Reveal My Word", style=discord.ButtonStyle.primary)
    async def reveal_word(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Buttons CAN be ephemeral, so this stays perfectly hidden
        if interaction.user in self.players:
            await interaction.response.send_message("You already looked at your word!", ephemeral=True)
            return

        self.players.append(interaction.user)
        word = self.imposter_word if interaction.user == self.imposter else self.normal_word
        await interaction.response.send_message(f"Your secret word is: **{word}**", ephemeral=True)

# --- Bot Setup ---
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="neuvy ", intents=intents, help_command=None)

# --- Events ---
@bot.event
async def on_ready():
    """Fires when the bot successfully connects to Discord."""
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} slash command(s).")
    except Exception as e:
        print(f"Failed to sync slash commands: {e}")
    print(f"{bot.user} is online and listening for 'neuvy ' and '/'!")
    print(f"📍 Mode: {'DEV' if DEV_MODE else 'PRODUCTION'}")

@bot.event
async def on_message(message: discord.Message):
    """Listens to all messages for automation triggers, mentions, and text commands."""
    if message.author == bot.user:
        return
    # --- Feature: Specific User Role Ping ---
    # Monitors for the exact user ID provided
    if message.author.id == 446408785804656640:
        # Searches the server's role list for the exact string "free games" (case-sensitive)
        free_games_role = discord.utils.get(message.guild.roles, name="free games")
        
        if free_games_role:
            # Uses the .mention attribute to correctly ping the role
            await message.channel.send(f"{free_games_role.mention} has spoken.")
    
    # Feature: Mentions or 'neuvy quote'
    if bot.user.mentioned_in(message) or message.content.lower().startswith("neuvy quote"):
        if DEV_MODE:
            insult = random.choice(INSULTS)
            await message.channel.send(f"**{message.author.display_name}** is {insult} 🤡")
        else:
            await message.channel.send("The Groq AI interface is currently dormant.")

    # Feature: Keyword Automations
    for keyword, ping_id in automations.items():
        if isinstance(ping_id, int) and keyword.lower() in message.content.lower():
            await message.channel.send(f"<@{ping_id}>, the keyword '{keyword}' was mentioned!")
            break 

    # Feature: Dynamic User Tracking
    author_id_str = str(message.author.id)
    
    if author_id_str in user_trackers:
        ping_id = user_trackers[author_id_str]
        await message.channel.send(f"<@{ping_id}>, {message.author.display_name} just sent a message!")

    # REQUIRED: Allows standard text commands to process
    await bot.process_commands(message)

# --- Text Commands ---

@bot.command(name="track")
async def track_user(ctx, target: discord.Member, ping_target: discord.Member = None):
    """Sets up an automation to ping someone whenever a specific user speaks."""
    ping_id = str(ping_target.id) if ping_target else str(ctx.author.id)
    target_id = str(target.id)
    
    user_trackers[target_id] = ping_id
    save_json(TRACKER_FILE, user_trackers)
    
    await ctx.send(f"Opened investigation on **{target.display_name}**. I will take the liberty of pinging <@{ping_id}> when they speak.")

@bot.command(name="untrack")
async def untrack_user(ctx, target: discord.Member):
    """Removes a tracking automation for a specific user."""
    target_id = str(target.id)
    
    if target_id in user_trackers:
        del user_trackers[target_id]
        save_json(TRACKER_FILE, user_trackers)
        await ctx.send(f"Halted all investigations on **{target.display_name}**.")
    else:
        await ctx.send(f"{target.display_name} is... innocent. They are not under surveillance.")

def build_help_embed() -> discord.Embed:
    """Builds a categorized, formatted help embed for all bot commands."""
    embed = discord.Embed(
        title="⚖️ Neuvy Command Guide",
        description="Prefix: `neuvy <command>` or use `/` slash commands where available.",
        color=0x3498DB,
    )
    embed.add_field(
        name="📖 Hadith (Prefix & Slash)",
        value=(
            "• `neuvy hadith <collection> <number>` | `/hadith` — Look up a hadith (e.g. `bukhari 1`).\n"
            "• `neuvy hadith_random [collection]` | `/hadith_random` — Random hadith.\n"
            "• `neuvy hadith_search <keywords>` | `/hadith_search` — Interactive keyword search."
        ),
        inline=False,
    )
    embed.add_field(
        name="🎭 Games & Fun",
        value=(
            "• `neuvy start_imposter @user <normal_word> <imposter_word>` — Start an Imposter word game.\n"
            "• `neuvy oratrice` (alias: `oratice`) — Let the Oratrice deliver a verdict.\n"
            "• `neuvy quote` / `@NeuvilletteBot` — Get a random response."
        ),
        inline=False,
    )
    embed.add_field(
        name="🎞️ GIFs & Archives",
        value=(
            "• `neuvy save_gif <name> <url>` — Save a GIF to your library.\n"
            "• `neuvy gif <name>` — Send a saved GIF.\n"
            "• `neuvy trump` — Pull a quote from the Trump archive.\n"
            "• `neuvy trump_add <YYYY-MM-DD> <quote>` — Add a quote to the archive."
        ),
        inline=False,
    )
    embed.add_field(
        name="👁️ Tracking & Channel Restrictions",
        value=(
            "• `neuvy track @user` — Put a user under surveillance.\n"
            "• `neuvy untrack @user` — Remove a user from surveillance.\n"
            "• `neuvy blacklist [#channel]` | `/blacklist` — Block bot in a channel (Admin).\n"
            "• `neuvy unblacklist [#channel]` | `/unblacklist` — Unblock a channel or reset (Admin).\n"
            "• `neuvy whitelist [#channel]` | `/whitelist` — Only allow bot in specific channels (Admin).\n"
            "• `neuvy unwhitelist [#channel]` | `/unwhitelist` — Remove from whitelist or reset (Admin).\n"
            "• `neuvy channels` | `/channels` — View current channel mode & list."
        ),
        inline=False,
    )
    embed.set_footer(text="Use /help for an ephemeral copy in any channel.")
    return embed


@bot.command(name="help")
async def custom_help(ctx):
    """Sends the formatted help embed to the user's DMs (or channel if DMs are closed)."""
    embed = build_help_embed()
    try:
        await ctx.author.send(embed=embed)
        await ctx.send("There will be justice... and guidance...", delete_after=5.0)
    except discord.Forbidden:
        await ctx.send(embed=embed)


@bot.tree.command(name="help", description="Show the Neuvy command guide.")
async def slash_help(interaction: discord.Interaction):
    await interaction.response.send_message(embed=build_help_embed(), ephemeral=True)


@bot.tree.command(name="hadith", description="Look up a specific hadith by collection and number.")
@discord.app_commands.describe(collection="e.g. bukhari, muslim, tirmidhi", hadith_number="Hadith number")
async def slash_hadith(interaction: discord.Interaction, collection: str, hadith_number: str):
    if not is_channel_allowed(interaction.guild, interaction.channel_id):
        await interaction.response.send_message("Hadith commands are restricted in this channel.", ephemeral=True)
        return
    row = hadith_utils.get_hadith(collection, hadith_number)
    if not row:
        await interaction.response.send_message(
            f"No hadith found for `{collection}` #{hadith_number}.", ephemeral=True
        )
        return
    await interaction.response.send_message(embed=hadith_utils.build_hadith_embed(row))


@bot.tree.command(name="hadith_random", description="Get a random hadith, optionally from a specific collection.")
@discord.app_commands.describe(collection="Optional collection name (e.g. bukhari, muslim)")
async def slash_hadith_random(interaction: discord.Interaction, collection: str = None):
    if not is_channel_allowed(interaction.guild, interaction.channel_id):
        await interaction.response.send_message("Hadith commands are restricted in this channel.", ephemeral=True)
        return
    row = hadith_utils.get_random_hadith(collection)
    if not row:
        await interaction.response.send_message(
            f"No hadiths found for collection `{collection}`.", ephemeral=True
        )
        return
    await interaction.response.send_message(embed=hadith_utils.build_hadith_embed(row))


@bot.tree.command(name="hadith_search", description="Search hadiths by keywords with an interactive preview list.")
@discord.app_commands.describe(query="Keywords to search for")
async def slash_hadith_search(interaction: discord.Interaction, query: str):
    if not is_channel_allowed(interaction.guild, interaction.channel_id):
        await interaction.response.send_message("Hadith commands are restricted in this channel.", ephemeral=True)
        return
    results = hadith_utils.search_hadiths(query, limit=25)
    if not results:
        await interaction.response.send_message(f"No hadiths matched `{query}`.", ephemeral=True)
        return
    embed = hadith_utils.build_search_preview_embed(query, results, page=0)
    view = hadith_utils.HadithSearchView(query, results)
    await interaction.response.send_message(embed=embed, view=view)

@bot.command(name="start_imposter")
async def start_imposter(ctx, imposter_user: discord.Member, normal_word: str, imposter_word: str):
    """Initializes the Imposter game with designated words and players."""
    view = ImposterGameView(normal_word, imposter_word, imposter_user)
    await ctx.send("The game has started! Click the button to get your word secretly.", view=view)

@bot.command(name="save_gif")
async def save_gif(ctx, name: str, url: str):
    """Saves a GIF URL to the user's personal dictionary and writes it to disk."""
    user_id = str(ctx.author.id) 
    
    if user_id not in gif_library:
        gif_library[user_id] = {}
        
    gif_library[user_id][name.lower()] = url
    save_json(GIF_FILE, gif_library)
    
    await ctx.send(f"Noted down \"GIF\" as '{name}'. When needed, use `neuvy gif {name}` to allow me to send it...")

@bot.command(name="gif")
async def send_gif(ctx, name: str):
    """Retrieves and sends a saved GIF from the user's JSON library."""
    user_id = str(ctx.author.id)
    gif_name = name.lower()
    
    if user_id in gif_library and gif_name in gif_library[user_id]:
        gif_url = gif_library[user_id][gif_name]
        await ctx.send(gif_url)
    else:
        await ctx.send(f"Apologies. It appears you do not have this \"GIF\" saved under '{name}'.")

@bot.command(name="oratrice", aliases=["oratice"])
async def send_oratrice_gif(ctx):
    """Sends the specific Neuvillette 'Oratrice Mecanique d'Analyse Cardinale' GIF."""
    gif_url = "https://tenor.com/view/neuvilette-genshin-oratrice-mechanique-d'analyse-cardinale-gif-7617281520667938391"
    await ctx.send(gif_url)

@bot.command(name="trump")
async def trump_quote(ctx):
    """Selects a random quote from the JSON archive and sends it in a formatted embed."""
    if not TRUMP_QUOTES:
        await ctx.send("The archives appear to be empty.")
        return

    quote = random.choice(TRUMP_QUOTES)
    
    embed = discord.Embed(
        description=f"**{quote}**",
        color=0xFF0000 
    )
    embed.set_author(
        name="Donald J. Trump",
        icon_url="https://upload.wikimedia.org/wikipedia/commons/thumb/5/56/Donald_Trump_official_portrait.jpg/150px-Donald_Trump_official_portrait.jpg"
    )
    embed.set_footer(text="Hurm...")
    
    await ctx.send(embed=embed)

@bot.command(name="trump_add")
async def trump_add(ctx, date: str, *, quote: str):
    """
    Appends a new quote to the trump_quotes.json file.
    
    Args:
        ctx: Command context.
        date (str): The date string, expected in YYYY-MM-DD format.
        quote (str): The rest of the string representing the quote. The '*' captures all remaining text.
    """
    formatted_quote = f"{date}: \"{quote}\""
    TRUMP_QUOTES.append(formatted_quote)
    save_json(TRUMP_FILE, TRUMP_QUOTES)
    
    await ctx.send(f"The Oratrice has recorded a new transcript:\n> {formatted_quote}")

@bot.command(name="hadith")
async def hadith_lookup(ctx, collection: str, hadith_number: str):
    """Fetches a specific hadith by collection and number (e.g., !hadith bukhari 1)."""
    row = hadith_utils.get_hadith(collection, hadith_number)
    if not row:
        await ctx.send(f"No hadith found for `{collection}` #{hadith_number}.")
        return
    await ctx.send(embed=hadith_utils.build_hadith_embed(row))

@bot.command(name="hadith_random")
async def hadith_random(ctx, collection: str = None):
    """Fetches a random hadith, optionally filtered by collection."""
    row = hadith_utils.get_random_hadith(collection)
    if not row:
        await ctx.send(f"No hadiths found for collection `{collection}`.")
        return
    await ctx.send(embed=hadith_utils.build_hadith_embed(row))

@bot.command(name="hadith_search")
async def hadith_search(ctx, *, query: str):
    """Searches hadiths by keywords and displays an interactive preview list."""
    results = hadith_utils.search_hadiths(query, limit=25)
    if not results:
        await ctx.send(f"No hadiths matched `{query}`.")
        return
    embed = hadith_utils.build_search_preview_embed(query, results, page=0)
    view = hadith_utils.HadithSearchView(query, results)
    await ctx.send(embed=embed, view=view)

@bot.check
async def global_channel_check(ctx):
    """Restricts hadith prefix commands to allowed channels if configured for the guild."""
    if ctx.command and ctx.command.name in ("hadith", "hadith_random", "hadith_search"):
        return is_channel_allowed(ctx.guild, ctx.channel.id)
    return True


@bot.event
async def on_command_error(ctx, error):
    """Handles command errors cleanly without noisy tracebacks."""
    if isinstance(error, commands.CommandNotFound):
        await ctx.send("Unknown command. Use `neuvy help` or `/help` to see available commands.", delete_after=5.0)
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Missing argument: `{error.param.name}`. Use `neuvy help` for usage.", delete_after=6.0)
        return
    if isinstance(error, commands.BadArgument):
        await ctx.send("Invalid argument provided. Use `neuvy help` for usage.", delete_after=6.0)
        return
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("You don't have permission to use that command.", delete_after=5.0)
        return
    if isinstance(error, commands.CheckFailure):
        await ctx.send("Hadith commands are restricted in this channel.", delete_after=5.0)
        return
    raise error


def _update_channel_rule(guild_id: int, mode: str, channel_id: int, add: bool) -> str:
    gid = str(guild_id)
    rule = allowed_channels.get(gid)
    if not isinstance(rule, dict) or rule.get("mode") != mode:
        rule = {"mode": mode, "channels": []}
    cols = rule["channels"]
    if add:
        if channel_id not in cols:
            cols.append(channel_id)
        allowed_channels[gid] = rule
        save_json(ALLOWED_CHANNELS_FILE, allowed_channels)
        return "added"
    if channel_id in cols:
        cols.remove(channel_id)
        if not cols:
            allowed_channels.pop(gid, None)
        else:
            allowed_channels[gid] = rule
        save_json(ALLOWED_CHANNELS_FILE, allowed_channels)
        return "removed"
    return "missing"


@bot.command(name="blacklist")
@commands.has_permissions(manage_channels=True)
async def blacklist_channel(ctx, channel: discord.TextChannel = None):
    """Blocks the bot in a channel (defaults to current channel)."""
    if not ctx.guild:
        return
    target = channel or ctx.channel
    _update_channel_rule(ctx.guild.id, "blacklist", target.id, add=True)
    await ctx.send(f"Blacklisted {target.mention}. Bot will ignore commands there.")


@bot.command(name="unblacklist")
@commands.has_permissions(manage_channels=True)
async def unblacklist_channel(ctx, channel: discord.TextChannel = None):
    """Unblocks a channel, or clears the blacklist if no channel is given."""
    if not ctx.guild:
        return
    if channel:
        res = _update_channel_rule(ctx.guild.id, "blacklist", channel.id, add=False)
        msg = f"Removed {channel.mention} from blacklist." if res == "removed" else f"{channel.mention} was not blacklisted."
        await ctx.send(msg)
    else:
        allowed_channels.pop(str(ctx.guild.id), None)
        save_json(ALLOWED_CHANNELS_FILE, allowed_channels)
        await ctx.send("Cleared channel restrictions; bot is now allowed in all channels.")


@bot.command(name="whitelist")
@commands.has_permissions(manage_channels=True)
async def whitelist_channel(ctx, channel: discord.TextChannel = None):
    """Reverse blacklist: only allows the bot in whitelisted channels."""
    if not ctx.guild:
        return
    target = channel or ctx.channel
    _update_channel_rule(ctx.guild.id, "whitelist", target.id, add=True)
    await ctx.send(f"Whitelisted {target.mention}. Bot will only respond in whitelisted channels.")


@bot.command(name="unwhitelist")
@commands.has_permissions(manage_channels=True)
async def unwhitelist_channel(ctx, channel: discord.TextChannel = None):
    """Removes a channel from the whitelist, or clears it if no channel is given."""
    if not ctx.guild:
        return
    if channel:
        res = _update_channel_rule(ctx.guild.id, "whitelist", channel.id, add=False)
        msg = f"Removed {channel.mention} from whitelist." if res == "removed" else f"{channel.mention} was not whitelisted."
        await ctx.send(msg)
    else:
        allowed_channels.pop(str(ctx.guild.id), None)
        save_json(ALLOWED_CHANNELS_FILE, allowed_channels)
        await ctx.send("Cleared channel restrictions; bot is now allowed in all channels.")


@bot.command(name="channels")
async def list_channels(ctx):
    """Lists current channel mode (blacklist/whitelist) and channels."""
    if not ctx.guild:
        return
    rule = allowed_channels.get(str(ctx.guild.id))
    if not rule:
        await ctx.send("No channel restrictions set — all channels are allowed.")
        return
    mode = "whitelist" if isinstance(rule, list) else rule.get("mode", "whitelist")
    cols = rule if isinstance(rule, list) else rule.get("channels", [])
    if not cols:
        await ctx.send("No channel restrictions set — all channels are allowed.")
    else:
        mentions = ", ".join(f"<#{cid}>" for cid in cols)
        await ctx.send(f"Mode: **{mode}** | Channels: {mentions}")


@bot.tree.command(name="blacklist", description="Block the bot in a channel (Admin).")
@discord.app_commands.checks.has_permissions(manage_channels=True)
async def slash_blacklist(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not interaction.guild:
        await interaction.response.send_message("Server only.", ephemeral=True)
        return
    target = channel or interaction.channel
    _update_channel_rule(interaction.guild.id, "blacklist", target.id, add=True)
    await interaction.response.send_message(f"Blacklisted {target.mention}.", ephemeral=True)


@bot.tree.command(name="unblacklist", description="Unblock a channel or clear blacklist (Admin).")
@discord.app_commands.checks.has_permissions(manage_channels=True)
async def slash_unblacklist(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not interaction.guild:
        await interaction.response.send_message("Server only.", ephemeral=True)
        return
    if channel:
        res = _update_channel_rule(interaction.guild.id, "blacklist", channel.id, add=False)
        msg = f"Removed {channel.mention} from blacklist." if res == "removed" else f"{channel.mention} was not blacklisted."
    else:
        allowed_channels.pop(str(interaction.guild.id), None)
        save_json(ALLOWED_CHANNELS_FILE, allowed_channels)
        msg = "Cleared channel restrictions; all channels are now allowed."
    await interaction.response.send_message(msg, ephemeral=True)


@bot.tree.command(name="whitelist", description="Reverse blacklist: only allow bot in whitelisted channels (Admin).")
@discord.app_commands.checks.has_permissions(manage_channels=True)
async def slash_whitelist(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not interaction.guild:
        await interaction.response.send_message("Server only.", ephemeral=True)
        return
    target = channel or interaction.channel
    _update_channel_rule(interaction.guild.id, "whitelist", target.id, add=True)
    await interaction.response.send_message(f"Whitelisted {target.mention}.", ephemeral=True)


@bot.tree.command(name="unwhitelist", description="Remove a channel from whitelist or clear it (Admin).")
@discord.app_commands.checks.has_permissions(manage_channels=True)
async def slash_unwhitelist(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not interaction.guild:
        await interaction.response.send_message("Server only.", ephemeral=True)
        return
    if channel:
        res = _update_channel_rule(interaction.guild.id, "whitelist", channel.id, add=False)
        msg = f"Removed {channel.mention} from whitelist." if res == "removed" else f"{channel.mention} was not whitelisted."
    else:
        allowed_channels.pop(str(interaction.guild.id), None)
        save_json(ALLOWED_CHANNELS_FILE, allowed_channels)
        msg = "Cleared channel restrictions; all channels are now allowed."
    await interaction.response.send_message(msg, ephemeral=True)


@bot.tree.command(name="channels", description="Show current channel mode (blacklist/whitelist) and channels.")
async def slash_channels(interaction: discord.Interaction):
    if not interaction.guild:
        await interaction.response.send_message("Server only.", ephemeral=True)
        return
    rule = allowed_channels.get(str(interaction.guild.id))
    if not rule:
        await interaction.response.send_message("No channel restrictions set — all channels are allowed.", ephemeral=True)
        return
    mode = "whitelist" if isinstance(rule, list) else rule.get("mode", "whitelist")
    cols = rule if isinstance(rule, list) else rule.get("channels", [])
    if not cols:
        await interaction.response.send_message("No channel restrictions set — all channels are allowed.", ephemeral=True)
    else:
        mentions = ", ".join(f"<#{cid}>" for cid in cols)
        await interaction.response.send_message(f"Mode: **{mode}** | Channels: {mentions}", ephemeral=True)


if DISCORD_TOKEN:
    bot.run(DISCORD_TOKEN)
else:
    print("Error: DISCORD_TOKEN not found in .env file...")
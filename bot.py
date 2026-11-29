import discord
from discord.ext import commands
import json
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# Mini server web per soddisfare i requisiti di Render
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

def run_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

# Avvia il server in background
threading.Thread(target=run_server, daemon=True).start()

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Punti Eurovision standard per la top 10
ESC_POINTS = [12, 10, 8, 7, 6, 5, 4, 3, 2, 1]

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {}

def save_json(filename, data):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

@bot.event
async def on_ready():
    print(f"Bot online as {bot.user}!")

# 1. COMANDO PER VEDERE LE CATEGORIE E I CODICI (!codes)
@bot.command(name="codes")
async def codes(ctx, category: str = None):
    data = load_json("data.json")
    if not category:
        cats = ", ".join(data.keys())
        await ctx.send(f"📋 **Available categories:** `{cats}`\nUse `!codes category_name` to see the participants.")
        return

    category = category.lower()
    if category not in data:
        await ctx.send("❌ Category not found! Use `!codes` to see the exact names.")
        return

    songs = data[category] # Lista con stringhe tipo "AT - Austria"
    text = f"🎶 **Participants for `{category}` ({len(songs)} total):**\n"
    for i, song in enumerate(songs, start=1):
        text += f"**{i}.** {song}\n"
        if len(text) > 1900:
            text += "\n*(...and many more!)*"
            break
    
    await ctx.send(text)

# 2. COMANDO PER INVIARE LA CLASSIFICA COMPLETA (!submit)
@bot.command(name="submit")
async def submit(ctx, category: str, *codes_list: str):
    data = load_json("data.json")
    category = category.lower()
    
    if category not in data:
        await ctx.send("❌ Category not found! Use `!codes` to see available ones.")
        return

    songs = data[category]
    total_songs = len(songs)
    
    # Mappa le prime 2 lettere all'indice della lista
    code_to_index = {song[:2].lower(): idx for idx, song in enumerate(songs)}
    clean_codes = [c.lower() for c in codes_list]
    
    # CONTROLLO OBBLIGATORIO: l'utente deve inserire TUTTI i paesi della categoria
    if len(clean_codes) != total_songs:
        await ctx.send(f"⚠️ You must include **all {total_songs} countries** in your ranking! You entered {len(clean_codes)} codes. Use `!codes {category}` to see the complete list.")
        return
        
    if len(set(clean_codes)) != len(clean_codes):
        await ctx.send("⚠️ You cannot vote for the same country multiple times!")
        return
    
    invalid_codes = [c for c in clean_codes if c not in code_to_index]
    if invalid_codes:
        await ctx.send(f"⚠️ Invalid code(s): `{', '.join(invalid_codes)}`. Use `!codes {category}` to check valid codes.")
        return

    # Converte i codici in numeri interni ordinati
    numbers = [code_to_index[c] + 1 for c in clean_codes]

    # Salva i voti
    votes = load_json("votes.json")
    if category not in votes:
        votes[category] = {}
    
    user_id = str(ctx.author.id)
    votes[category][user_id] = numbers
    save_json("votes.json", votes)

    # Conferma visiva all'utente (mostra i punti solo per la top 10)
    summary = f"✅ **Complete ranking saved for {ctx.author.display_name} in `{category}`:**\n"
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if points > 0:
            summary += f"`{points} pts` - {songs[num - 1]}\n"
        else:
            summary += f"`0 pts` - {songs[num - 1]}\n"
        
        # Evita di superare il limite di caratteri di Discord nel messaggio di conferma
        if len(summary) > 1900:
            summary += "\n*(...list truncated in display, but fully saved!)*"
            break
    
    await ctx.send(summary)

# 3. COMANDO PER VEDERE LA CLASSIFICA GLOBALE (!global)
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, category: str):
    data = load_json("data.json")
    votes = load_json("votes.json")
    category = category.lower()

    if category not in data:
        await ctx.send("❌ Category not found!")
        return
    if category not in votes or not votes[category]:
        await ctx.send(f"📭 No one has voted for `{category}` yet.")
        return

    songs = data[category]
    scores = {song: 0 for song in songs}

    # Calcola i punti assegnando ESC_POINTS solo alle prime 10 posizioni di ogni utente
    for user_votes in votes[category].values():
        for pos, num in enumerate(user_votes):
            if pos < len(ESC_POINTS):
                voted_song = songs[num - 1]
                scores[voted_song] += ESC_POINTS[pos]

    # Ordina dal punteggio più alto al più basso
    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    result = f"🏆 **Global Leaderboard - `{category}`** ({len(votes[category])} voters):\n"
    for pos, (song, points) in enumerate(sorted_ranking, start=1):
        result += f"**{pos}.** {song} — **{points} pts**\n"
        if len(result) > 1900:
            result += "\n*(...ranking truncated due to length)*"
            break

    await ctx.send(result)

# INSERISCI QUI IL TUO TOKEN
bot.run(os.getenv("DISCORD_TOKEN"))

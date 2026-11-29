import discord
from discord.ext import commands
import json
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pymongo import MongoClient

# Mini server web per soddisfare i requisiti di Render (mantiene il bot attivo)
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

# Connessione a MongoDB Atlas tramite variabile d'ambiente
MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)
db = client["globalvision_db"]
votes_collection = db["votes"]

# Punti Globalvision standard per la top 10
ESC_POINTS = [12, 10, 8, 7, 6, 5, 4, 3, 2, 1]

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {}

@bot.event
async def on_ready():
    print(f"Bot online as {bot.user}!")

# Funzione di supporto per recuperare i voti da MongoDB
def get_votes_for_category(category):
    doc = votes_collection.find_one({"category": category})
    if doc and "votes" in doc:
        return doc["votes"]
    return {}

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

    songs = data[category]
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
    
    code_to_index = {song[:2].lower(): idx for idx, song in enumerate(songs)}
    clean_codes = [c.lower() for c in codes_list]
    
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

    numbers = [code_to_index[c] + 1 for c in clean_codes]
    user_id = str(ctx.author.id)

    # Salvataggio persistente su MongoDB
    votes_collection.update_one(
        {"category": category},
        {"$set": {f"votes.{user_id}": numbers}},
        upsert=True
    )

    summary = f"✅ **Complete ranking saved for {ctx.author.display_name} in `{category}`:**\n"
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        summary += f"`{points} pts` - {songs[num - 1]}\n"
        if len(summary) > 1900:
            summary += "\n*(...list truncated in display, but fully saved!)*"
            break
    
    await ctx.send(summary)

# 3. COMANDO PER VEDERE LA CLASSIFICA GLOBALE (!global / !top)
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, category: str):
    data = load_json("data.json")
    category = category.lower()

    if category not in data:
        await ctx.send("❌ Category not found!")
        return

    category_votes = get_votes_for_category(category)
    if not category_votes:
        await ctx.send(f"📭 No one has voted for `{category}` yet.")
        return

    songs = data[category]
    scores = {song: 0 for song in songs}

    for user_votes in category_votes.values():
        for pos, num in enumerate(user_votes):
            if pos < len(ESC_POINTS):
                voted_song = songs[num - 1]
                scores[voted_song] += ESC_POINTS[pos]

    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    result = f"🏆 **Global Leaderboard - `{category}`** ({len(category_votes)} voters):\n"
    for pos, (song, points) in enumerate(sorted_ranking, start=1):
        result += f"**{pos}.** {song} — **{points} pts**\n"
        if len(result) > 1900:
            result += "\n*(...ranking truncated due to length)*"
            break

    await ctx.send(result)

# 4. COMANDO: LISTA DEI VINCITORI DI OGNI EDIZIONE (!winners)
@bot.command(name="winners")
async def winners(ctx):
    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No categories available.")
        return

    text = "👑 **Globalvision Winners by Edition:**\n"
    found_winner = False

    for category, songs in data.items():
        category_votes = get_votes_for_category(category)
        if category_votes:
            scores = {song: 0 for song in songs}
            for user_votes in category_votes.values():
                for pos, num in enumerate(user_votes):
                    if pos < len(ESC_POINTS):
                        scores[songs[num - 1]] += ESC_POINTS[pos]
            
            sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            if sorted_ranking:
                winner_song, winner_pts = sorted_ranking[0]
                text += f"• **{category.upper()}**: {winner_song} (**{winner_pts} pts**)\n"
                found_winner = True
        else:
            text += f"• **{category.upper()}**: *No votes yet*\n"

    if not found_winner:
        text = "📭 No votes have been cast in any category yet."

    await ctx.send(text)

# 5. COMANDO: MOSTRA LA PROPRIA CLASSIFICA PERSONALE (!view)
@bot.command(name="view")
async def view_edition(ctx, category: str):
    data = load_json("data.json")
    category = category.lower()

    if category not in data:
        await ctx.send("❌ Category not found! Use `!codes` to see available ones.")
        return

    category_votes = get_votes_for_category(category)
    user_id = str(ctx.author.id)

    if not category_votes or user_id not in category_votes:
        await ctx.send(f"📭 You haven't submitted a ranking for `{category}` yet! Use `!submit` to create one.")
        return

    songs = data[category]
    user_numbers = category_votes[user_id]

    summary = f"📋 **Your current ranking for `{category}`:**\n"
    for pos, num in enumerate(user_numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        summary += f"`{points} pts` - {songs[num - 1]}\n"
        
        if len(summary) > 1900:
            summary += "\n*(...list truncated)*"
            break

    await ctx.send(summary)

# 6. COMANDO: DETTAGLI DI UNA CANZONE SPECIFICA (!entry)
@bot.command(name="entry")
async def entry_details(ctx, category: str, country_code: str):
    data = load_json("data.json")
    category = category.lower()
    country_code = country_code.lower()

    if category not in data:
        await ctx.send("❌ Category not found!")
        return

    songs = data[category]
    
    target_song = None
    for song in songs:
        if song[:2].lower() == country_code:
            target_song = song
            break

    if not target_song:
        await ctx.send(f"❌ Country code `{country_code.upper()}` not found in `{category}`. Use `!codes {category}` to check valid codes.")
        return

    category_votes = get_votes_for_category(category)
    if not category_votes:
        await ctx.send(f"📭 No votes have been cast for `{category}` yet, so no statistics are available for `{target_song}`.")
        return

    total_points = 0
    all_positions = []

    for user_votes in category_votes.values():
        for pos, num in enumerate(user_votes):
            voted_song = songs[num - 1]
            if voted_song == target_song:
                all_positions.append(pos + 1)
                if pos < len(ESC_POINTS):
                    total_points += ESC_POINTS[pos]

    if not all_positions:
        await ctx.send(f"ℹ️ `{target_song}` has not received any ranking data yet.")
        return

    avg_position = sum(all_positions) / len(all_positions)

    response = (
        f"📊 **Statistics for `{target_song}` in `{category}`:**\n"
        f"• **Total Globalvision Points:** {total_points} pts\n"
        f"• **Average Position:** {avg_position:.2f}° place\n"
        f"• **Times Ranked:** {len(all_positions)} users"
    )

    await ctx.send(response)

# Avvio del bot con il token dalle variabili d'ambiente
bot.run(os.getenv("DISCORD_TOKEN"))

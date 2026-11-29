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

# Funzione per estrarre la lista delle canzoni gestendo la struttura a serate
def get_songs_for_edition_stage(data, edition, stage):
    edition = edition.lower()
    stage = stage.lower()
    if edition not in data:
        return None
    
    ed_data = data[edition]
    if isinstance(ed_data, dict):
        if stage in ed_data:
            return ed_data[stage]
        return None
    elif isinstance(ed_data, list) and stage == "final":
        return ed_data
    return None

def get_votes_for_key(key):
    doc = votes_collection.find_one({"category": key})
    if doc and "votes" in doc:
        return doc["votes"]
    return {}

# 1. COMANDO PER VEDERE I CODICI (!codes)
@bot.command(name="codes")
async def codes(ctx, edition: str = None, stage: str = None):
    data = load_json("data.json")
    if not edition:
        cats = ", ".join(data.keys())
        await ctx.send(f"📋 **Available editions:** `{cats}`\nUse `!codes edition_name` (es. `!codes gsc4`) o specifica la serata (es. `!codes gsc4 sf1`).")
        return

    edition = edition.lower()
    if edition not in data:
        await ctx.send("❌ Edition not found!")
        return

    ed_data = data[edition]
    
    if stage:
        stage = stage.lower()
        if isinstance(ed_data, dict):
            if stage not in ed_data:
                stages = ", ".join(ed_data.keys())
                await ctx.send(f"❌ Stage not found! Available stages for `{edition}`: `{stages}`.")
                return
            songs = ed_data[stage]
            key_name = f"{edition}_{stage}"
        else:
            songs = ed_data
            key_name = edition
    else:
        # Se digiti solo !codes gsc4, unisce tutte le serate senza doppioni (inclusi NQ)
        if isinstance(ed_data, dict):
            unique_songs = []
            seen = set()
            for s_list in ed_data.values():
                for song in s_list:
                    if song not in seen:
                        seen.add(song)
                        unique_songs.append(song)
            songs = unique_songs
            key_name = f"{edition} (All Participants)"
        else:
            songs = ed_data
            key_name = edition

    text = f"🎶 **Participants for `{key_name}` ({len(songs)} total):**\n"
    for i, song in enumerate(songs, start=1):
        text += f"**{i}.** {song}\n"
        if len(text) > 1900:
            text += "\n*(...and many more!)*"
            break
    
    await ctx.send(text)

# 2. COMANDO PER INVIARE LA CLASSIFICA (!submit)
@bot.command(name="submit")
async def submit(ctx, edition: str, stage: str, *codes_list: str):
    data = load_json("data.json")
    edition = edition.lower()
    stage = stage.lower()
    
    songs = get_songs_for_edition_stage(data, edition, stage)
    if not songs:
        await ctx.send(f"❌ Edition or stage not found! Check `!codes {edition}`.")
        return

    total_songs = len(songs)
    code_to_index = {song[:2].lower(): idx for idx, song in enumerate(songs)}
    clean_codes = [c.lower() for c in codes_list]
    
    if len(clean_codes) != total_songs:
        await ctx.send(f"⚠️ You must include **all {total_songs} countries** for `{edition} {stage}`! You entered {len(clean_codes)}.")
        return
        
    if len(set(clean_codes)) != len(clean_codes):
        await ctx.send("⚠️ You cannot vote for the same country multiple times!")
        return
    
    invalid_codes = [c for c in clean_codes if c not in code_to_index]
    if invalid_codes:
        await ctx.send(f"⚠️ Invalid code(s): `{', '.join(invalid_codes)}`.")
        return

    numbers = [code_to_index[c] + 1 for c in clean_codes]
    user_id = str(ctx.author.id)
    db_key = f"{edition}_{stage}"

    votes_collection.update_one(
        {"category": db_key},
        {"$set": {f"votes.{user_id}": numbers}},
        upsert=True
    )

    summary = f"✅ **Ranking saved for {ctx.author.display_name} in `{db_key}`:**\n"
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        summary += f"`{points} pts` - {songs[num - 1]}\n"
        if len(summary) > 1900:
            summary += "\n*(...truncated)*"
            break
    
    await ctx.send(summary)

# 3. COMANDO PER LA CLASSIFICA GLOBALE (!global / !top)
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, edition: str, stage: str = "final"):
    data = load_json("data.json")
    edition = edition.lower()
    stage = stage.lower()

    songs = get_songs_for_edition_stage(data, edition, stage)
    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    db_key = f"{edition}_{stage}"
    category_votes = get_votes_for_key(db_key)
    if not category_votes:
        await ctx.send(f"📭 No one has voted for `{db_key}` yet.")
        return

    scores = {song: 0 for song in songs}
    for user_votes in category_votes.values():
        for pos, num in enumerate(user_votes):
            if pos < len(ESC_POINTS):
                voted_song = songs[num - 1]
                scores[voted_song] += ESC_POINTS[pos]

    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    result = f"🏆 **Global Leaderboard - `{db_key}`** ({len(category_votes)} voters):\n"
    for pos, (song, points) in enumerate(sorted_ranking, start=1):
        result += f"**{pos}.** {song} — **{points} pts**\n"
        if len(result) > 1900:
            result += "\n*(...truncated)*"
            break

    await ctx.send(result)

# 4. COMANDO LISTA VINCITORI (!winners)
@bot.command(name="winners")
async def winners(ctx):
    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    text = "👑 **Globalvision Winners by Edition & Stage:**\n"
    found_winner = False

    for edition, ed_data in data.items():
        if isinstance(ed_data, dict):
            for stage, songs in ed_data.items():
                db_key = f"{edition}_{stage}"
                category_votes = get_votes_for_key(db_key)
                if category_votes:
                    scores = {song: 0 for song in songs}
                    for user_votes in category_votes.values():
                        for pos, num in enumerate(user_votes):
                            if pos < len(ESC_POINTS):
                                scores[songs[num - 1]] += ESC_POINTS[pos]
                    
                    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
                    if sorted_ranking:
                        winner_song, winner_pts = sorted_ranking[0]
                        text += f"• **{db_key.upper()}**: {winner_song} (**{winner_pts} pts**)\n"
                        found_winner = True
                else:
                    text += f"• **{edition.upper()} {stage.upper()}**: *No votes yet*\n"
        else:
            songs = ed_data
            category_votes = get_votes_for_key(edition)
            if category_votes:
                scores = {song: 0 for song in songs}
                for user_votes in category_votes.values():
                    for pos, num in enumerate(user_votes):
                        if pos < len(ESC_POINTS):
                            scores[songs[num - 1]] += ESC_POINTS[pos]
                
                sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
                if sorted_ranking:
                    winner_song, winner_pts = sorted_ranking[0]
                    text += f"• **{edition.upper()}**: {winner_song} (**{winner_pts} pts**)\n"
                    found_winner = True
            else:
                text += f"• **{edition.upper()}**: *No votes yet*\n"

    if not found_winner:
        text = "📭 No votes have been cast in any category yet."

    await ctx.send(text)

# 5. COMANDO CLASSIFICA PERSONALE (!view)
@bot.command(name="view")
async def view_edition(ctx, edition: str, stage: str = "final"):
    data = load_json("data.json")
    edition = edition.lower()
    stage = stage.lower()

    songs = get_songs_for_edition_stage(data, edition, stage)
    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    db_key = f"{edition}_{stage}"
    category_votes = get_votes_for_key(db_key)
    user_id = str(ctx.author.id)

    if not category_votes or user_id not in category_votes:
        await ctx.send(f"📭 You haven't submitted a ranking for `{db_key}` yet!")
        return

    user_numbers = category_votes[user_id]
    summary = f"📋 **Your ranking for `{db_key}`:**\n"
    for pos, num in enumerate(user_numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        summary += f"`{points} pts` - {songs[num - 1]}\n"
        if len(summary) > 1900:
            summary += "\n*(...truncated)*"
            break

    await ctx.send(summary)

# 6. COMANDO DETTAGLI CANZONE (!entry)
@bot.command(name="entry")
async def entry_details(ctx, edition: str, stage: str, country_code: str):
    data = load_json("data.json")
    edition = edition.lower()
    stage = stage.lower()
    country_code = country_code.lower()

    songs = get_songs_for_edition_stage(data, edition, stage)
    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return
    
    target_song = None
    for song in songs:
        if song[:2].lower() == country_code:
            target_song = song
            break

    if not target_song:
        await ctx.send(f"❌ Country code `{country_code.upper()}` not found.")
        return

    db_key = f"{edition}_{stage}"
    category_votes = get_votes_for_key(db_key)
    if not category_votes:
        await ctx.send(f"📭 No votes cast for `{db_key}` yet.")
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
        f"📊 **Statistics for `{target_song}` in `{db_key}`:**\n"
        f"• **Total Points:** {total_points} pts\n"
        f"• **Average Position:** {avg_position:.2f}° place\n"
        f"• **Times Ranked:** {len(all_positions)} users"
    )

    await ctx.send(response)

# Avvio del bot
bot.run(os.getenv("DISCORD_TOKEN"))

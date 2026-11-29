import discord
from discord.ext import commands
import json
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# Mini web server to satisfy Render requirements
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

def run_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

# Start the server in the background
threading.Thread(target=run_server, daemon=True).start()

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Standard Eurovision points for the top 10 positions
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

# 1. COMMAND TO VIEW CATEGORIES AND SONGS (!codes)
@bot.command(name="codes")
async def codes(ctx, category: str = None):
    data = load_json("data.json")
    if not category:
        cats = ", ".join(data.keys())
        await ctx.send(f"📋 **Available categories:** `{cats}`\nUse `!codes category_name` to see the song numbers.")
        return

    if category not in data:
        await ctx.send("❌ Category not found! Use `!codes` to see the exact names.")
        return

    songs = data[category]
    text = f"🎶 **Participants for `{category}`:**\n"
    for i, song in enumerate(songs, start=1):
        text += f"**{i}.** {song}\n"
    
    await ctx.send(text)

# 2. COMMAND TO SUBMIT YOUR RANKING (!submit)
@bot.command(name="submit")
async def submit(ctx, category: str, *numbers: int):
    data = load_json("data.json")
    if category not in data:
        await ctx.send("❌ Category not found! Use `!codes` to see available ones.")
        return

    songs = data[category]
    
    # Check that numbers are valid and not duplicated
    if len(numbers) == 0 or len(numbers) > 10:
        await ctx.send("⚠️ You must enter between 1 and 10 numbers in order of preference (from 1st to 10th place).")
        return
    if len(set(numbers)) != len(numbers):
        await ctx.send("⚠️ You cannot vote for the same song multiple times!")
        return
    if any(n < 1 or n > len(songs) for n in numbers):
        await ctx.send(f"⚠️ Please enter only valid numbers between 1 and {len(songs)}.")
        return

    # Save votes
    votes = load_json("votes.json")
    if category not in votes:
        votes[category] = {}
    
    user_id = str(ctx.author.id)
    votes[category][user_id] = list(numbers)
    save_json("votes.json", votes)

    # Visual confirmation to the user
    summary = f"✅ **Ranking saved for {ctx.author.display_name} in `{category}`:**\n"
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos]
        summary += f"`{points} pts` - {songs[num - 1]}\n"
    
    await ctx.send(summary)

# 3. COMMAND TO VIEW THE GLOBAL RANKING (!global)
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, category: str):
    data = load_json("data.json")
    votes = load_json("votes.json")

    if category not in data:
        await ctx.send("❌ Category not found!")
        return
    if category not in votes or not votes[category]:
        await ctx.send(f"📭 No one has voted for `{category}` yet.")
        return

    songs = data[category]
    scores = {song: 0 for song in songs}

    # Calculate total points
    for user_votes in votes[category].values():
        for pos, num in enumerate(user_votes):
            voted_song = songs[num - 1]
            scores[voted_song] += ESC_POINTS[pos]

    # Sort from highest to lowest score
    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    result = f"🏆 **Global Leaderboard - `{category}`** ({len(votes[category场])} voters):\n" if "votes" in locals() else f"🏆 **Global Leaderboard - `{category}`** ({len(votes[category])} voters):\n"
    # (Simplified clean version of the result string below)
    
    result = f"🏆 **Global Leaderboard - `{category}`** ({len(votes[category])} voters):\n"
    for pos, (song, points) in enumerate(sorted_ranking, start=1):
        result += f"**{pos}.** {song} — **{points} pts**\n"

    await ctx.send(result)

# INSERT YOUR TOKEN HERE
bot.run(os.getenv("DISCORD_TOKEN"))

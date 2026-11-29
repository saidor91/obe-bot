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

# Punti standard Eurovision per le prime 10 posizioni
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
    print(f"Bot online come {bot.user}!")

# 1. COMANDO PER VEDERE LE CATEGORIE E LE CANZONI (!codes)
@bot.command(name="codes")
async def codes(ctx, categoria: str = None):
    data = load_json("data.json")
    if not categoria:
        cats = ", ".join(data.keys())
        await ctx.send(f"📋 **Categorie disponibili:** `{cats}`\nUsa `!codes nome_categoria` per vedere i numeri delle canzoni.")
        return

    if categoria not in data:
        await ctx.send("❌ Categoria non trovata! Usa `!codes` per vedere i nomi esatti.")
        return

    canzoni = data[categoria]
    testo = f"🎶 **Partecipanti per `{categoria}`:**\n"
    for i, canzone in enumerate(canzoni, start=1):
        testo += f"**{i}.** {canzone}\n"
    
    await ctx.send(testo)

# 2. COMANDO PER INVIARE LA PROPRIA CLASSIFICA (!submit)
@bot.command(name="submit")
async def submit(ctx, categoria: str, *numeri: int):
    data = load_json("data.json")
    if categoria not in data:
        await ctx.send("❌ Categoria non trovata! Usa `!codes` per vedere quelle disponibili.")
        return

    canzoni = data[categoria]
    
    # Controllo che i numeri siano validi e non duplicati
    if len(numeri) == 0 or len(numeri) > 10:
        await ctx.send("⚠️ Devi inserire da 1 a 10 numeri in ordine di preferenza (dal 1° al 10° posto).")
        return
    if len(set(numeri)) != len(numeri):
        await ctx.send("⚠️ Non puoi votare la stessa canzone più volte!")
        return
    if any(n < 1 or n > len(canzoni) for n in numeri):
        await ctx.send(f"⚠️ Inserisci solo numeri validi tra 1 e {len(canzoni)}.")
        return

    # Salvataggio dei voti
    votes = load_json("votes.json")
    if categoria not in votes:
        votes[categoria] = {}
    
    user_id = str(ctx.author.id)
    votes[categoria][user_id] = list(numeri)
    save_json("votes.json", votes)

    # Conferma visiva all'utente
    riepilogo = f"✅ **Classifica salvata per {ctx.author.display_name} in `{categoria}`:**\n"
    for pos, num in enumerate(numeri):
        punti = ESC_POINTS[pos]
        riepilogo += f"`{punti} pt` - {canzoni[num - 1]}\n"
    
    await ctx.send(riepilogo)

# 3. COMANDO PER VEDERE LA CLASSIFICA GENERALE (!global)
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, categoria: str):
    data = load_json("data.json")
    votes = load_json("votes.json")

    if categoria not in data:
        await ctx.send("❌ Categoria non trovata!")
        return
    if categoria not in votes or not votes[categoria]:
        await ctx.send(f"📭 Nessuno ha ancora votato per `{categoria}`.")
        return

    canzoni = data[categoria]
    punteggi = {canzone: 0 for canzone in canzoni}

    # Calcolo totale dei punti
    for user_votes in votes[categoria].values():
        for pos, num in enumerate(user_votes):
            canzone_votata = canzoni[num - 1]
            punteggi[canzone_votata] += ESC_POINTS[pos]

    # Ordina dal punteggio più alto al più basso
    classifica_ordinata = sorted(punteggi.items(), key=lambda x: x[1], reverse=True)

    risultato = f"🏆 **Classifica Globale - `{categoria}`** ({len(votes[categoria])} votanti):\n"
    for pos, (canzone, punti) in enumerate(classifica_ordinata, start=1):
        risultato += f"**{pos}.** {canzone} — **{punti} pt**\n"

    await ctx.send(risultato)

# INSERISCI QUI IL TUO TOKEN
bot.run(os.getenv("DISCORD_TOKEN"))
